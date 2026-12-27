from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_student, get_current_user
from app.core.payments import fee_heads
from app.core.pdf_reports import pdf_report
from app.db.database import get_db
from app.models.all_models import Fee, FeePayment, Semester, Student, User
from app.schemas.erp_schemas import FeeResponse
from app.utils.enums import UserRole

from app.api.list_route import CollectionRoute

router = APIRouter(route_class=CollectionRoute)


@router.get("", response_model=list[FeeResponse])
def get_fee_records(student: Student = Depends(get_current_student), db: Session = Depends(get_db)):
    rows = db.query(Fee, Semester).join(Semester).filter(Fee.student_id == student.id).order_by(Fee.id.desc())
    return [FeeResponse(id=fee.id, semester_number=term.semester_number, academic_year=term.academic_year,
                        total_fee=fee.total_fee, amount_paid=fee.amount_paid, remaining_due=fee.total_fee - fee.amount_paid,
                        payment_date=fee.payment_date, payment_status=fee.payment_status, receipt_number=fee.receipt_number)
            for fee, term in rows]


def accessible_fee(db, user, fee_id):
    query = db.query(Fee, Student, Semester).join(Student, Student.id == Fee.student_id).join(Semester, Semester.id == Fee.semester_id)
    query = query.filter(Fee.id == fee_id)
    if user.role == UserRole.STUDENT:
        query = query.filter(Student.user_id == user.id)
    elif user.role != UserRole.ADMIN:
        raise HTTPException(403, "Fee receipts are available to students and administrators.")
    row = query.first()
    if not row:
        raise HTTPException(404, "Fee statement not found.")
    return row


def render_receipt(fee, student, term, payment=None):
    paid_on = payment.paid_on if payment else fee.payment_date
    amount = payment.amount if payment else fee.amount_paid
    balance = payment.balance if payment else fee.total_fee - fee.amount_paid
    receipt = payment.receipt_number if payment else fee.receipt_number
    mode = payment.mode if payment else "Legacy offline payment"
    if not receipt or not paid_on or not amount:
        raise HTTPException(409, "This statement has no payment receipt.")
    heads = payment.fee_heads if payment else fee_heads(fee)
    rows = [("Assessed - " + label, f"{Decimal(str(value)):,.2f}") for label, value in heads.items()]
    rows += [("Amount received", f"{amount:,.2f}"), ("Balance after payment", f"{balance:,.2f}")]
    return pdf_report("fee-receipt.pdf", "Fee payment receipt",
        [f"Receipt {receipt} | {paid_on}", f"{student.full_name} | USN {student.enrollment_number}",
         f"{student.branch} | Semester {term.semester_number} ({term.academic_year})", f"Mode {mode}"],
        ["Fee head or payment", "Amount (INR)"], rows, "Accounts officer signature __________________________")


@router.get("/{fee_id}/receipt")
def latest_receipt(fee_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    fee, student, term = accessible_fee(db, user, fee_id)
    payment = db.query(FeePayment).filter_by(fee_id=fee.id).order_by(FeePayment.id.desc()).first()
    return render_receipt(fee, student, term, payment)


@router.get("/{fee_id}/payments")
def payment_history(fee_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    fee, _, _ = accessible_fee(db, user, fee_id)
    return [{"id": row.id, "receipt_number": row.receipt_number, "date": row.paid_on,
             "amount": row.amount, "mode": row.mode, "balance": row.balance}
            for row in db.query(FeePayment).filter_by(fee_id=fee.id).order_by(FeePayment.id.desc())]


@router.get("/payments/{payment_id}/receipt")
def payment_receipt(payment_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    payment = db.get(FeePayment, payment_id)
    if not payment:
        raise HTTPException(404, "Payment not found.")
    fee, student, term = accessible_fee(db, user, payment.fee_id)
    return render_receipt(fee, student, term, payment)
