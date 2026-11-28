"""Dữ liệu demo. Toàn bộ là dữ liệu giả."""
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.modules.identity import User
from app.modules.risk import PhoneBlacklist
from app.modules.wallet import Contact, Friend, Transaction
from app.shared.db import Base, engine
from app.shared.security import hash_password

DEMO_PASSWORD = "Demo@1234"  # chỉ dùng cho tài khoản demo giả
KEEP_ON_RESET = {"llm_usage"}  # bộ đếm chi phí LLM: nút "Đặt lại dữ liệu demo" không được xóa


def reset_schema() -> None:
    tables = [t for t in Base.metadata.sorted_tables if t.name not in KEEP_ON_RESET]
    Base.metadata.drop_all(engine, tables=tables)
    Base.metadata.create_all(engine)


def seed(db: Session) -> None:
    now = datetime.now(timezone.utc)
    pw = hash_password(DEMO_PASSWORD)

    def mk(username, phone, name, role, days_old, balance=0, device=""):
        u = User(username=username, phone=phone, name=name, role=role, password_hash=pw,
                 balance=balance, device_id=device, created_at=now - timedelta(days=days_old))
        db.add(u)
        return u

    user = mk("user_demo", "0901000001", "Nguyễn Văn An", "user", 400, 5_000_000, "dev-user")
    friend = mk("friend_demo", "0901000002", "Trần Thị Bình", "user", 380, 2_000_000, "dev-friend")
    mk("scammer_demo", "0987000111", "Lê Minh Tuấn", "user", 3, 50_000_000, "dev-scam")
    mk("scammer_demo_2", "0987000222", "Phạm Quốc Huy", "user", 5, 20_000_000, "dev-scam")  # đồng bọn
    mk("staff_demo_1", "0900000101", "Nhân viên 1", "staff", 700)
    mk("staff_demo_2", "0900000102", "Nhân viên 2", "staff", 700)
    db.flush()

    db.add(Contact(user_id=user.id, contact_phone=friend.phone))
    db.add(Friend(user_a=user.id, user_b=friend.id))
    db.add(Transaction(sender_id=friend.id, receiver_id=user.id, amount=200_000, note="Tra tien com hom qua",
                       created_at=now - timedelta(days=10), is_first_time=False, stranger_score=0))
    db.add(PhoneBlacklist(phone="0987000999", source="noi_bo", reason="Nhiều người dùng báo cáo chuyển nhầm"))
    db.commit()
