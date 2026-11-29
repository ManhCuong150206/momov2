import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import case, or_, select
from sqlalchemy.orm import Session

from app.modules.identity import User, require_role
from app.modules.wallet import service
from app.modules.wallet.models import Contact, Friend, Transaction
from app.shared import config
from app.shared.db import aware, get_db
from app.shared.security import mask_phone

router = APIRouter(tags=["wallet"])
user_only = require_role("user")


class TransferIn(BaseModel):
    to_phone: str = Field(min_length=1, max_length=20)
    amount: int = Field(gt=0, le=1_000_000_000)
    note: str = Field(default="", max_length=500)
    return_txn_id: int | None = Field(default=None, gt=0)


class PhoneIn(BaseModel):
    phone: str


class ReceiptCheckIn(BaseModel):
    txn_id: int = Field(strict=True, gt=0, le=9_007_199_254_740_991)
    amount: int = Field(strict=True, gt=0, le=1_000_000_000)


def _txn_view(t: Transaction, me: User, other_name: str, other_phone: str) -> dict:
    return {
        "id": t.id,
        "direction": "out" if t.sender_id == me.id else "in",
        "counterparty_name": other_name,
        "counterparty_phone": mask_phone(other_phone),
        "amount": t.amount,
        "note": t.note,
        "created_at": aware(t.created_at).isoformat(),
    }


@router.get("/wallet/me")
def me(user: User = Depends(user_only)):
    return {
        "name": user.name,
        "phone": user.phone,
        "balance": user.balance,
        "flagged": user.flagged,
    }


def _transfer_recipient(db: Session, user: User, phone: str) -> User:
    if user.flagged:
        raise HTTPException(403, "Tài khoản đang bị hạn chế chuyển khoản. Vui lòng liên hệ nhân viên hỗ trợ.")
    receiver = service.find_recipient(db, phone)
    if receiver is None:
        raise HTTPException(404, "Không tìm thấy người nhận")
    if receiver.id == user.id:
        raise HTTPException(400, "Không thể chuyển cho chính mình")
    return receiver


def _return_check(db: Session, user: User, body: TransferIn, receiver: User) -> dict | None:
    if body.return_txn_id is None:
        return None
    check = service.compare_return(db, user, body.return_txn_id, receiver)
    if check is None:
        raise HTTPException(404, "Không tìm thấy giao dịch đến")
    if service.return_is_blocked(db, body.return_txn_id):
        raise HTTPException(409, "Nhân viên đã chặn chuyển trả cho giao dịch này.")
    return check


@router.post("/wallet/transfer/preview")
def preview_transfer(body: TransferIn, user: User = Depends(user_only), db: Session = Depends(get_db)):
    receiver = _transfer_recipient(db, user, body.to_phone)
    check = _return_check(db, user, body, receiver)
    if not (check and (check["recipient_mismatch"] or body.amount > check["remaining_amount"])) and user.balance < body.amount:
        raise HTTPException(400, "Số dư không đủ")
    return {"recipient_name": receiver.name, "recipient_phone": mask_phone(receiver.phone), "return_check": check}


@router.post("/wallet/transfer")
def transfer(body: TransferIn, user: User = Depends(user_only), db: Session = Depends(get_db)):
    receiver = _transfer_recipient(db, user, body.to_phone)
    check = _return_check(db, user, body, receiver)
    if check and check["recipient_mismatch"]:
        raise HTTPException(409, "Người nhận khác với người đã gửi khoản tiền này. Hãy gửi cho nhân viên kiểm tra.")
    try:
        if check and body.amount > check["remaining_amount"]:
            raise HTTPException(409, "Số tiền yêu cầu vượt phần còn có thể hoàn cho giao dịch này.")
        txn, _ = service.create_transaction(db, user, receiver, body.amount, body.note, return_txn_id=body.return_txn_id)
    except service.ReturnLimitExceeded as exc:
        raise HTTPException(409, str(exc)) from exc
    except service.TransferRejected as exc:
        raise HTTPException(403 if exc.flagged else 400, str(exc)) from exc
    return {"id": txn.id, "balance": user.balance}


@router.get("/wallet/transactions")
def history(user: User = Depends(user_only), db: Session = Depends(get_db), direction: Literal["in", "out"] | None = None):
    other_id = case((Transaction.sender_id == user.id, Transaction.receiver_id), else_=Transaction.sender_id)
    conditions = {"in": Transaction.receiver_id == user.id, "out": Transaction.sender_id == user.id}
    rows = db.execute(
        select(Transaction, User.name, User.phone)
        .join(User, User.id == other_id)
        .where(conditions[direction] if direction else or_(*conditions.values()))
        .order_by(Transaction.created_at.desc(), Transaction.id.desc())
    )
    return [_txn_view(txn, user, name, phone) for txn, name, phone in rows]


@router.post("/wallet/receipts/check")
def check_receipt(body: ReceiptCheckIn, user: User = Depends(user_only), db: Session = Depends(get_db)):
    """Kiểm tra khoản ghi có của chính người nhận trong sổ ví."""
    txn = db.scalar(select(Transaction).where(Transaction.id == body.txn_id, Transaction.receiver_id == user.id))
    if txn is None:
        return {"status": "not_found", "transaction": None}
    sender = db.get(User, txn.sender_id)
    view = _txn_view(txn, user, sender.name, sender.phone)
    return {"status": "matched" if txn.amount == body.amount else "amount_mismatch",
            "transaction": {k: view[k] for k in ("id", "amount", "counterparty_name", "counterparty_phone", "created_at")}}


@router.get("/transactions/incoming")
def incoming(user: User = Depends(user_only), db: Session = Depends(get_db)):
    threshold = config.get_config()["stranger"]["threshold"]
    rows = db.execute(
        select(Transaction, User.name, User.phone)
        .join(User, User.id == Transaction.sender_id)
        .where(Transaction.receiver_id == user.id)
        .order_by(Transaction.created_at.desc(), Transaction.id.desc())
    )
    out = []
    for t, name, phone in rows:
        v = _txn_view(t, user, name, phone)
        v["stranger_score"] = t.stranger_score
        v["stranger_conditions"] = json.loads(t.stranger_conditions or "{}")
        v["stranger_alert"] = t.stranger_score >= threshold
        out.append(v)
    return out


@router.get("/wallet/contacts")
def contacts(user: User = Depends(user_only), db: Session = Depends(get_db)):
    rows = db.execute(select(Contact).where(Contact.user_id == user.id)).scalars()
    return [{"phone": mask_phone(c.contact_phone)} for c in rows]


@router.post("/wallet/contacts", status_code=201)
def add_contact(body: PhoneIn, user: User = Depends(user_only), db: Session = Depends(get_db)):
    exists = db.execute(
        select(Contact.id).where(Contact.user_id == user.id, Contact.contact_phone == body.phone)
    ).first()
    if not exists:
        db.add(Contact(user_id=user.id, contact_phone=body.phone))
        db.commit()
    return {"ok": True}


@router.get("/wallet/friends")
def friends(user: User = Depends(user_only), db: Session = Depends(get_db)):
    rows = db.execute(select(Friend).where(or_(Friend.user_a == user.id, Friend.user_b == user.id))).scalars()
    out = []
    for f in rows:
        other = db.get(User, f.user_b if f.user_a == user.id else f.user_a)
        out.append({"name": other.name, "phone": mask_phone(other.phone)})
    return out


@router.post("/wallet/friends", status_code=201)
def add_friend(body: PhoneIn, user: User = Depends(user_only), db: Session = Depends(get_db)):
    other = db.execute(select(User).where(User.phone == body.phone, User.role == "user")).scalar_one_or_none()
    if other is None or other.id == user.id:
        raise HTTPException(404, "Không tìm thấy người dùng")
    exists = db.execute(
        select(Friend.id).where(
            or_(
                (Friend.user_a == user.id) & (Friend.user_b == other.id),
                (Friend.user_a == other.id) & (Friend.user_b == user.id),
            )
        )
    ).first()
    if not exists:
        db.add(Friend(user_a=user.id, user_b=other.id))
        db.commit()
    return {"ok": True}
