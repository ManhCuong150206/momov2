"""Đặc trưng giao dịch dùng chung cho các mô hình, và handler chấm điểm bất thường khi có giao dịch mới."""
import json
import logging
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.identity import User
from app.modules.risk import ml_models
from app.modules.wallet import Transaction
from app.shared import events
from app.shared.db import aware

log = logging.getLogger("risk")


@dataclass
class TxnFeatures:
    sender: User
    conditions: dict
    amount: int
    sender_age_days: int
    txn_freq_24h: float


def transaction_features(db: Session, txn: Transaction, *, outgoing: bool = False) -> TxnFeatures:
    sender = db.get(User, txn.receiver_id if outgoing else txn.sender_id)
    freq = db.execute(
        select(func.count()).select_from(Transaction).where(
            Transaction.sender_id == sender.id, Transaction.created_at <= txn.created_at,
            Transaction.created_at >= txn.created_at - timedelta(hours=24),
        )
    ).scalar() or 1
    age = (aware(txn.created_at) - aware(sender.created_at)).days
    conditions = {} if outgoing else json.loads(txn.stranger_conditions or "{}")
    return TxnFeatures(sender, conditions, txn.amount, age, float(freq))


@events.subscribe(events.TRANSACTION_CREATED)
def score_anomaly(db: Session, txn: Transaction) -> None:
    """Isolation Forest cho giao dịch vừa tạo. Thiếu mô hình thì bỏ qua, không chặn chuyển tiền."""
    if not ml_models.models_available():
        return
    if txn.created_at is None:
        db.flush()
        db.refresh(txn)
    f = transaction_features(db, txn)
    txn.anomaly_score = round(ml_models.anomaly_score(f.conditions, f.amount, f.sender_age_days, f.txn_freq_24h), 4)
