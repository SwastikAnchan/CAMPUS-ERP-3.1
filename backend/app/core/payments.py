from datetime import date
from decimal import Decimal
from uuid import uuid4

from fastapi import HTTPException

from app.core.audit import audit
from app.models.all_models import FeePayment
from app.utils.enums import FeeStatus


def fee_heads(fee):
    return fee.fee_heads or {"Tuition and academic fees": str(fee.total_fee)}


def collect_payment(db, fee, amount: Decimal, reference: str, mode: str, actor_id: int):
    reference = reference.strip().upper()
    paid = db.query(FeePayment).filter_by(payment_reference=reference).first()
    if paid:
        if paid.fee_id != fee.id or paid.amount != amount or paid.mode != mode:
            raise HTTPException(409, "This payment reference has already been used.")
        return paid
    balance = fee.total_fee - fee.amount_paid - amount
    if amount <= 0 or balance < 0:
        raise HTTPException(422, "Payment must be positive and cannot exceed the outstanding balance.")
    payment = FeePayment(fee_id=fee.id, receipt_number=f"NMAM-{uuid4().hex.upper()}",
                         payment_reference=reference, amount=amount, mode=mode, balance=balance,
                         fee_heads=fee_heads(fee), paid_on=date.today(), recorded_by=actor_id)
    fee.amount_paid += amount
    fee.payment_date = payment.paid_on
    fee.receipt_number = payment.receipt_number
    fee.payment_status = FeeStatus.PAID if balance == 0 else FeeStatus.PARTIAL
    db.add(payment)
    db.flush()
    audit(db, actor_id, "FEE_PAYMENT", "payment", payment.id, amount=str(amount),
          payment_reference=reference, fee_id=fee.id)
    return payment
