from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_role
from app.db.database import get_db
from app.models.all_models import Message, User
from app.schemas.erp_schemas import MessageCreateRequest, MessageResponse
from app.utils.enums import GrievanceStatus, UserRole

from app.api.list_route import CollectionRoute

router = APIRouter(route_class=CollectionRoute)


def serialize_message(message: Message, db: Session) -> MessageResponse:
    sender = db.get(User, message.sender_id)
    profile = (sender.student_profile or sender.faculty_profile) if sender else None
    sender_name = profile.full_name if profile else (sender.username if sender else "Campus administration")
    return MessageResponse(
        id=message.id, sender_id=message.sender_id, sender_name=sender_name, receiver_id=message.receiver_id,
        subject=message.subject, content=message.content, is_read=message.is_read,
        is_grievance=message.is_grievance, grievance_status=message.grievance_status, created_at=message.created_at,
    )


def permitted_recipients(db: Session, user: User):
    query = db.query(User).filter(User.is_active.is_(True), User.id != user.id)
    if user.role == UserRole.STUDENT:
        query = query.filter(User.role.in_([UserRole.ADMIN, UserRole.FACULTY]))
    elif user.role == UserRole.FACULTY:
        previous_senders = db.query(Message.sender_id).filter_by(receiver_id=user.id)
        query = query.filter((User.role != UserRole.STUDENT) | User.id.in_(previous_senders.statement))
    return query


@router.get("/recipients")
def get_message_recipients(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    recipients = []
    for user in permitted_recipients(db, current_user).order_by(User.role, User.username):
        profile = user.faculty_profile or user.student_profile
        name = profile.full_name if profile else user.username
        recipients.append({"username": user.username, "label": f"{name} · {user.role.value.title()}",
                           "role": user.role.value})
    return recipients


@router.get("", response_model=list[MessageResponse])
def get_messages(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    messages = db.query(Message).filter(
        (Message.sender_id == current_user.id) | (Message.receiver_id == current_user.id),
    ).order_by(Message.created_at.desc()).limit(250)
    return [serialize_message(message, db) for message in messages]


@router.patch("/{message_id}/read")
def mark_read(message_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    message = db.query(Message).filter_by(id=message_id, receiver_id=current_user.id).first()
    if not message:
        raise HTTPException(status_code=404, detail="Message not found.")
    message.is_read = True
    db.commit()
    return {"message": "Marked as read."}


class GrievanceUpdate(BaseModel):
    status: GrievanceStatus


@router.patch("/{message_id}/grievance")
def update_grievance(message_id: int, request: GrievanceUpdate,
                     current_user: User = Depends(require_role([UserRole.ADMIN])), db: Session = Depends(get_db)):
    message = db.query(Message).filter_by(id=message_id, receiver_id=current_user.id, is_grievance=True).first()
    if not message:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    message.grievance_status = request.status
    db.commit()
    return {"message": "Grievance status updated."}


@router.post("", response_model=MessageResponse)
def send_message(req: MessageCreateRequest, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    recipient = permitted_recipients(db, current_user).filter(User.username == req.receiver_username).first()
    if not recipient:
        raise HTTPException(status_code=422, detail="Select an available recipient.")
    if req.is_grievance and recipient.role != UserRole.ADMIN:
        raise HTTPException(status_code=422, detail="Formal grievances require an administrator as recipient.")
    message = Message(
        sender_id=current_user.id, receiver_id=recipient.id, subject=req.subject, content=req.content,
        is_grievance=req.is_grievance, grievance_status=GrievanceStatus.OPEN if req.is_grievance else None,
        created_at=datetime.utcnow(),
    )
    db.add(message)
    db.commit()
    return serialize_message(message, db)
