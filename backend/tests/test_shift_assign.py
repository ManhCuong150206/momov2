from datetime import datetime, timezone

from sqlalchemy import select

from app.modules.cases.models import Case
from app.modules.wallet.models import Transaction
from app.modules.identity.models import User
from app.modules.cases import shift_assign

# Giờ Việt Nam = UTC+7
def utc(h_vn, day=10):
    return datetime(2025, 12, day, (h_vn - 7) % 24, 30, tzinfo=timezone.utc) if h_vn >= 7 else datetime(2025, 12, day - 1, (h_vn - 7) % 24, 30, tzinfo=timezone.utc)


def test_shift_of_boundaries():
    assert shift_assign.shift_of(utc(6))[0] == "morning"
    assert shift_assign.shift_of(utc(13))[0] == "morning"
    assert shift_assign.shift_of(utc(14))[0] == "afternoon"
    assert shift_assign.shift_of(utc(21))[0] == "afternoon"
    assert shift_assign.shift_of(utc(22))[0] == "night"
    assert shift_assign.shift_of(utc(3))[0] == "night"


def test_night_after_midnight_belongs_to_previous_day():
    _, day = shift_assign.shift_of(utc(3, day=11))
    assert day.isoformat() == "2025-12-10"


def test_assign_balances_load(db):
    user = db.execute(select(User).where(User.username == "user_demo")).scalar_one()
    txn = Transaction(sender_id=user.id, receiver_id=user.id, amount=1)
    db.add(txn)
    db.commit()
    assigned = []
    for _ in range(4):
        c = Case(user_id=user.id, txn_id=txn.id)
        shift_assign.assign(db, c, utc(9))
        db.add(c)
        db.commit()
        assigned.append(c.assigned_staff)
    assert c.shift == "morning"
    assert assigned.count(assigned[0]) == 2 and len(set(assigned)) == 2  # 2 nhân viên, chia đều 2-2


def test_no_staff_on_duty_leaves_unassigned(db):
    for s in db.execute(select(User).where(User.role == "staff")).scalars():
        db.delete(s)
    db.commit()
    user = db.execute(select(User).where(User.username == "user_demo")).scalar_one()
    c = Case(user_id=user.id, txn_id=1)
    shift_assign.assign(db, c, utc(9))
    assert c.assigned_staff is None and c.shift == "morning"
