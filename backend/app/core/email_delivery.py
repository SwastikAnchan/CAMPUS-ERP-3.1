import hashlib
import logging
import smtplib
import ssl
from datetime import datetime, timedelta
from email.message import EmailMessage

from app.core.config import settings
from app.db.database import SessionLocal
from app.models.all_models import Attendance, EmailLog
from app.utils.enums import AttendanceStatus

logger = logging.getLogger("uvicorn.error")
MAX_ATTEMPTS = 5


def send_email(recipient: str, subject: str, body: str):
    if settings.EMAIL_TRANSPORT == "test":
        return
    if settings.EMAIL_TRANSPORT == "console":
        logger.info("Development email to %s | %s\n%s", recipient, subject, body)
        return
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=8) as connection:
        if settings.SMTP_USE_TLS:
            connection.starttls(context=ssl.create_default_context())
        if settings.SMTP_USER:
            connection.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        connection.send_message(message)


def enqueue(db, key, recipient, subject, body, attendance_id=None):
    existing = db.query(EmailLog).filter_by(dedupe_key=key).first()
    if existing:
        return existing
    entry = EmailLog(dedupe_key=key, recipient=recipient, subject=subject, body=body,
                     attendance_id=attendance_id, next_attempt=datetime.utcnow().replace(microsecond=0))
    db.add(entry)
    return entry


def queue_attendance_email(db, record, student, subject, staff_name, slot):
    details = (
        f"Student: {student.full_name}\nSubject: {subject.subject_name} ({subject.subject_code})\n"
        f"Date: {record.date.isoformat()}\nPeriod: {record.class_number}\n"
        f"Faculty: {staff_name}\n"
    )
    if slot:
        details += f"Time: {slot.start_time} to {slot.end_time}\n"
    if record.status == AttendanceStatus.ABSENT:
        recipients = {address.strip().lower() for address in (student.email, student.guardian_email) if address}
        for recipient in recipients:
            digest = hashlib.sha256(recipient.encode()).hexdigest()[:24]
            entry = enqueue(db, f"absence:{record.id}:{digest}", recipient, "CampusERP absence notice",
                            details + "\nThe attendance register records an absence.", record.id)
            if entry.status == "CANCELLED":
                entry.status = "PENDING"
                entry.next_attempt = datetime.utcnow().replace(microsecond=0)
        return

    notices = db.query(EmailLog).filter(
        EmailLog.attendance_id == record.id, EmailLog.dedupe_key.startswith("absence:"),
    ).all()
    for notice in notices:
        if notice.status == "SENT":
            enqueue(db, notice.dedupe_key.replace("absence:", "correction:", 1), notice.recipient,
                    "CampusERP attendance correction",
                    details + f"\nThe absence was corrected to {record.status.value.lower()}.", record.id)
        elif notice.status == "PENDING":
            notice.status = "CANCELLED"


def deliver_pending():
    from app.api.routes.exams import run_scheduled
    run_scheduled(SessionLocal)
    now = datetime.utcnow()
    with SessionLocal() as db:
        due = db.query(EmailLog.id).filter(
            EmailLog.status.in_(["PENDING", "SENDING"]), EmailLog.next_attempt <= now,
        ).order_by(EmailLog.next_attempt, EmailLog.id).limit(25).all()
        candidates = [entry.id for entry in due]
    for entry_id in candidates:
        with SessionLocal() as db:
            claimed = db.query(EmailLog).filter(
                EmailLog.id == entry_id, EmailLog.next_attempt <= now,
                EmailLog.status.in_(["PENDING", "SENDING"]),
            ).update({"status": "SENDING", "next_attempt": now + timedelta(minutes=5)})
            db.commit()
            if not claimed:
                continue
            entry = db.get(EmailLog, entry_id)
            attendance = db.get(Attendance, entry.attendance_id) if entry.attendance_id else None
            if attendance and entry.dedupe_key.startswith("absence:") and attendance.status != AttendanceStatus.ABSENT:
                entry.status = "CANCELLED"
                db.commit()
                continue
            entry.attempts += 1
            try:
                send_email(entry.recipient, entry.subject, entry.body)
            except (OSError, smtplib.SMTPException, ValueError) as error:
                entry.last_error = type(error).__name__
                entry.status = "FAILED" if entry.attempts >= MAX_ATTEMPTS else "PENDING"
                entry.next_attempt = datetime.utcnow().replace(microsecond=0) + timedelta(minutes=2 ** entry.attempts)
            else:
                entry.sent_at = datetime.utcnow()
                entry.status = "SENT"
                entry.last_error = None
                if attendance:
                    db.refresh(attendance)
                if attendance and entry.dedupe_key.startswith("absence:") and attendance.status != AttendanceStatus.ABSENT:
                    enqueue(db, entry.dedupe_key.replace("absence:", "correction:", 1),
                            entry.recipient, "CampusERP attendance correction",
                            f"The absence on {attendance.date}, period {attendance.class_number}, "
                            f"was corrected to {attendance.status.value.lower()}.\n\n{entry.body}", attendance.id)
            db.commit()
