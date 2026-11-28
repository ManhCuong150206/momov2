"""Nghiệp vụ ví: tạo giao dịch (chấm "người lạ", cập nhật số dư, phát sự kiện, đẩy thông báo thời gian thực)."""
import json

from sqlalchemy import func, select, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.modules import notifications
from app.modules.identity import User
from app.modules.wallet import stranger_rules
from app.modules.wallet.models import BlockedReturn, LinkedReturn, Transaction
from app.shared import config, events
from app.shared.security import mask_phone


def find_recipient(db: Session, phone: str) -> User | None:
    return db.scalar(select(User).where(User.phone == phone.strip(), User.role == "user"))


def compare_return(db: Session, user: User, txn_id: int, recipient: User) -> dict | None:
    original = db.get(Transaction, txn_id)
    if original is None or original.receiver_id != user.id:
        return None
    sender = db.get(User, original.sender_id)
    returned = db.scalar(select(func.coalesce(func.sum(Transaction.amount), 0))
                         .join(LinkedReturn, Transaction.id == LinkedReturn.transfer_id)
                         .where(LinkedReturn.original_id == txn_id))
    return {
        "sender_name": sender.name,
        "sender_phone": mask_phone(sender.phone),
        "original_amount": original.amount,
        "returned_amount": returned,
        "remaining_amount": original.amount - returned,
        "recipient_mismatch": original.sender_id != recipient.id,
    }


class TransferRejected(Exception):
    def __init__(self, reason: str, *, flagged: bool = False):
        super().__init__(reason)
        self.flagged = flagged


class ReturnLimitExceeded(Exception):
    pass


def block_return(db: Session, txn_id: int) -> None:
    db.execute(insert(BlockedReturn).values(original_id=txn_id).on_conflict_do_nothing())


def return_is_blocked(db: Session, txn_id: int) -> bool:
    return db.get(BlockedReturn, txn_id) is not None


def create_transaction(db: Session, sender: User, receiver: User, amount: int, note: str = "",
                       *, return_txn_id: int | None = None) -> tuple[Transaction, stranger_rules.StrangerResult]:
    """Trừ tiền, cộng tiền và ghi lịch sử trong cùng một giao dịch DB."""
    debit = db.execute(
        update(User)
        .where(User.id == sender.id, User.balance >= amount, User.flagged.is_(False))
        .values(balance=User.balance - amount),
        execution_options={"synchronize_session": False},
    )
    if debit.rowcount != 1:
        db.refresh(sender, attribute_names=["flagged"])
        if sender.flagged:
            raise TransferRejected("Tài khoản đang bị hạn chế chuyển khoản. Vui lòng liên hệ nhân viên hỗ trợ.", flagged=True)
        raise TransferRejected("Số dư không đủ")
    if return_txn_id is not None:
        if return_is_blocked(db, return_txn_id):
            db.rollback()
            raise ReturnLimitExceeded("Nhân viên đã chặn chuyển trả cho giao dịch này.")
        # The debit holds the sender's write lock until the return link is committed.
        check = compare_return(db, sender, return_txn_id, receiver)
        if not check or check["recipient_mismatch"] or amount > check["remaining_amount"]:
            db.rollback()
            raise ReturnLimitExceeded("Khoản hoàn vượt phần còn lại hoặc thông tin đã thay đổi. Hãy kiểm tra lại.")
    db.execute(
        update(User).where(User.id == receiver.id).values(balance=User.balance + amount),
        execution_options={"synchronize_session": False},
    )
    db.refresh(sender, attribute_names=["balance"])
    db.expire(receiver, ["balance"])

    txn = Transaction(sender_id=sender.id, receiver_id=receiver.id, amount=amount, note=note)
    db.add(txn)
    db.flush()  # lấy id để loại giao dịch này khỏi lịch sử khi chấm
    if return_txn_id is not None:
        db.add(LinkedReturn(transfer_id=txn.id, original_id=return_txn_id))
    result = stranger_rules.evaluate(db, sender, receiver, exclude_txn_id=txn.id)
    txn.is_first_time = bool(result.conditions["first_time"])
    txn.stranger_score = result.score
    txn.stranger_conditions = json.dumps(result.conditions)
    events.publish(events.TRANSACTION_CREATED, db=db, txn=txn)  # vd. risk chấm điểm bất thường
    db.commit()
    alert = result.score >= config.get_config()["stranger"]["threshold"]
    notifications.push(receiver.id, "txn_incoming", {"txn_id": txn.id, "stranger_alert": alert})
    notifications.push(sender.id, "wallet_changed", {"txn_id": txn.id})
    return txn, result
