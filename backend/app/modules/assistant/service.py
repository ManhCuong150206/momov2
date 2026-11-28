"""Dựng đầu vào chấm điểm từ giao dịch + hội thoại, và gửi ca cho nhân viên kèm bằng chứng từ hội thoại."""
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules import cases, risk
from app.modules.assistant.models import ChatLog
from app.modules.identity import User
from app.modules.wallet import Transaction


def chat_evidence(db: Session, user_id: int, txn_id: int) -> list[ChatLog]:
    return list(db.execute(
        select(ChatLog).where(ChatLog.user_id == user_id, ChatLog.txn_id == txn_id, ChatLog.role == "user").order_by(ChatLog.id)
    ).scalars())


def build_input(db: Session, txn: Transaction, user_id: int | None = None) -> tuple[risk.CaseInput, dict]:
    user_id = txn.receiver_id if user_id is None else user_id
    f = risk.transaction_features(db, txn, outgoing=txn.sender_id == user_id)
    lookup = risk.lookup_phone(db, f.sender.phone)
    msgs, ocr, labels = [], [], []
    for log in chat_evidence(db, user_id, txn.id):
        if log.content.strip():
            msgs.append(log.content)
        meta = json.loads(log.meta_json or "{}")
        if meta.get("ocr_text"):
            ocr.append(meta["ocr_text"])
        if meta.get("cnn_label"):
            labels.append(meta["cnn_label"])
    ci = risk.CaseInput(
        transaction_id=txn.id, sender_phone=f.sender.phone, amount=txn.amount, note=txn.note,
        stranger_conditions=f.conditions, user_messages=msgs, ocr_texts=ocr, image_labels=labels,
        sender_age_days=f.sender_age_days, txn_freq_24h=f.txn_freq_24h,
        phone_risk=lookup["risk"], phone_blacklisted=lookup["blacklisted"],
    )
    return ci, lookup


def evidence_from_chat(db: Session, user_id: int, txn_id: int) -> list[cases.Evidence]:
    out = []
    for log in chat_evidence(db, user_id, txn_id):
        meta = json.loads(log.meta_json or "{}")
        if meta.get("path"):
            out.append(cases.Evidence("image", meta["path"], meta.get("ocr_text", ""), meta.get("cnn_label", "")))
        if log.content.strip():
            out.append(cases.Evidence("text", log.content))
    return out


def escalate(db: Session, user: User, txn: Transaction, result: risk.RiskResult, *,
             return_check: cases.Evidence | None = None) -> cases.Case:
    """Tạo hoặc cập nhật ca cho nhân viên, bằng chứng lấy từ hội thoại của giao dịch."""
    evidence = evidence_from_chat(db, user.id, txn.id)
    if return_check:
        evidence.append(return_check)
    return cases.upsert_case(db, user, txn, result, evidence)
