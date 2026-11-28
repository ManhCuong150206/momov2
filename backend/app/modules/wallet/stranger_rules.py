"""Rule engine "người lạ": chấm 5 điều kiện (0 hoặc 1) cho giao dịch đến."""
from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.modules.identity import User
from app.modules.notifications import Message
from app.modules.wallet.models import Contact, Friend, Transaction
from app.shared import config

CONDITION_KEYS = ("first_time", "not_friend", "not_in_contacts", "new_account", "no_prior_contact")


@dataclass
class StrangerResult:
    conditions: dict[str, int] = field(default_factory=dict)
    score: int = 0
    is_stranger: bool = False


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def evaluate(
    db: Session,
    sender: User,
    receiver: User,
    now: datetime | None = None,
    exclude_txn_id: int | None = None,
) -> StrangerResult:
    """Đánh giá người gửi từ góc nhìn người nhận.

    exclude_txn_id: bỏ qua giao dịch hiện tại khi tìm lịch sử trước đó.
    """
    cfg = config.get_config()["stranger"]
    now = now or datetime.now(timezone.utc)

    def prior_txns(*conds):
        q = select(Transaction.id).where(*conds)
        if exclude_txn_id is not None:
            q = q.where(Transaction.id != exclude_txn_id)
        return db.execute(q.limit(1)).first() is not None

    # 1. Lần đầu người gửi chuyển cho người nhận
    first_time = not prior_txns(Transaction.sender_id == sender.id, Transaction.receiver_id == receiver.id)

    # 2. Chưa kết bạn
    is_friend = db.execute(
        select(Friend.id).where(
            or_(
                and_(Friend.user_a == sender.id, Friend.user_b == receiver.id),
                and_(Friend.user_a == receiver.id, Friend.user_b == sender.id),
            )
        )
    ).first() is not None

    # 3. Không có trong danh bạ của người nhận
    in_contacts = db.execute(
        select(Contact.id).where(Contact.user_id == receiver.id, Contact.contact_phone == sender.phone)
    ).first() is not None

    # 4. Tài khoản người gửi mới tạo
    age_days = (now - _aware(sender.created_at)).days
    new_account = age_days < cfg["new_account_days"]

    # 5. Chưa từng liên hệ (chat hoặc giao dịch trước, hai chiều)
    had_message = db.execute(
        select(Message.id).where(
            or_(
                and_(Message.from_id == sender.id, Message.to_id == receiver.id),
                and_(Message.from_id == receiver.id, Message.to_id == sender.id),
            )
        ).limit(1)
    ).first() is not None
    had_txn = prior_txns(
        or_(
            and_(Transaction.sender_id == sender.id, Transaction.receiver_id == receiver.id),
            and_(Transaction.sender_id == receiver.id, Transaction.receiver_id == sender.id),
        )
    )
    no_prior_contact = not (had_message or had_txn)

    conditions = {
        "first_time": int(first_time),
        "not_friend": int(not is_friend),
        "not_in_contacts": int(not in_contacts),
        "new_account": int(new_account),
        "no_prior_contact": int(no_prior_contact),
    }
    score = sum(conditions.values())
    return StrangerResult(conditions, score, score >= cfg["threshold"])
