from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.modules.wallet.models import Contact, Friend, Transaction
from app.modules.notifications.models import Message
from app.modules.identity.models import User
from app.modules.wallet import stranger_rules


def get(db, username):
    return db.execute(select(User).where(User.username == username)).scalar_one()


def test_scammer_triggers_all_five(db):
    user, scammer = get(db, "user_demo"), get(db, "scammer_demo")
    r = stranger_rules.evaluate(db, scammer, user)
    assert r.conditions == {
        "first_time": 1, "not_friend": 1, "not_in_contacts": 1, "new_account": 1, "no_prior_contact": 1,
    }
    assert r.score == 5 and r.is_stranger


def test_friend_in_contacts_is_not_stranger(db):
    user, friend = get(db, "user_demo"), get(db, "friend_demo")
    r = stranger_rules.evaluate(db, friend, user)
    # Đã kết bạn, có trong danh bạ, tài khoản cũ, đã có giao dịch trước
    assert r.conditions == {
        "first_time": 0, "not_friend": 0, "not_in_contacts": 0, "new_account": 0, "no_prior_contact": 0,
    }
    assert r.score == 0 and not r.is_stranger


def test_threshold_boundary_two_vs_three(db):
    user, other = get(db, "user_demo"), get(db, "scammer_demo_2")
    other.created_at = datetime.now(timezone.utc) - timedelta(days=200)  # không còn mới
    db.commit()
    # first_time, not_friend, not_in_contacts, no_prior_contact = 4 điều kiện
    assert stranger_rules.evaluate(db, other, user).score == 4

    db.add(Contact(user_id=user.id, contact_phone=other.phone))  # trong danh bạ -> 3
    db.commit()
    r = stranger_rules.evaluate(db, other, user)
    assert r.score == 3 and r.is_stranger

    db.add(Friend(user_a=user.id, user_b=other.id))  # kết bạn -> 2
    db.commit()
    r = stranger_rules.evaluate(db, other, user)
    assert r.score == 2 and not r.is_stranger


def test_new_account_boundary(db):
    user, other = get(db, "user_demo"), get(db, "scammer_demo")
    other.created_at = datetime.now(timezone.utc) - timedelta(days=29)
    db.commit()
    assert stranger_rules.evaluate(db, other, user).conditions["new_account"] == 1
    other.created_at = datetime.now(timezone.utc) - timedelta(days=31)
    db.commit()
    assert stranger_rules.evaluate(db, other, user).conditions["new_account"] == 0


def test_prior_message_counts_as_contact(db):
    user, other = get(db, "user_demo"), get(db, "scammer_demo")
    db.add(Message(from_id=user.id, to_id=other.id, text="xin chào"))
    db.commit()
    assert stranger_rules.evaluate(db, other, user).conditions["no_prior_contact"] == 0


def test_exclude_current_txn(db):
    user, other = get(db, "user_demo"), get(db, "scammer_demo")
    t = Transaction(sender_id=other.id, receiver_id=user.id, amount=1000)
    db.add(t)
    db.commit()
    assert stranger_rules.evaluate(db, other, user).conditions["first_time"] == 0
    assert stranger_rules.evaluate(db, other, user, exclude_txn_id=t.id).conditions["first_time"] == 1
