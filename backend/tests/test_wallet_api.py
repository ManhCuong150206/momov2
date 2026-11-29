from tests.conftest import login
from sqlalchemy import event, select

from app.modules.identity import User
from app.modules.wallet import Transaction
from app.modules.wallet.api import history, incoming
from app.shared.db import engine


def test_wallet_reads_counterparties_in_single_query(db):
    owner = db.scalar(select(User).where(User.username == "user_demo"))
    for number in range(12):
        sender = User(username=f"query_{number}", phone=f"09123456{number:02d}",
                      name=f"Người gửi {number}", role="user", password_hash="unused")
        db.add(sender)
        db.flush()
        db.add(Transaction(sender_id=sender.id, receiver_id=owner.id, amount=1000))
    db.commit()
    db.expunge_all()
    owner = db.scalar(select(User).where(User.username == "user_demo"))
    queries = []

    def count_selects(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().startswith("SELECT"):
            queries.append(statement)

    event.listen(engine, "before_cursor_execute", count_selects)
    try:
        for read in (history, incoming):
            queries.clear()
            rows = read(owner, db)
            assert len(rows) == 13
            assert len(queries) == 1
    finally:
        event.remove(engine, "before_cursor_execute", count_selects)


def test_transfer_uses_amount_and_updates_both_wallets(client):
    sender = login(client, "user_demo")
    receiver = login(client, "friend_demo")
    sender_before = client.get("/wallet/me", headers=sender).json()["balance"]
    receiver_before = client.get("/wallet/me", headers=receiver).json()["balance"]

    response = client.post("/wallet/transfer", headers=sender, json={
        "to_phone": "0901000002", "amount": 1_250_000, "note": "50000",
    })
    assert response.status_code == 200
    transfer = response.json()
    assert transfer["balance"] == sender_before - 1_250_000

    for headers, expected_balance, direction in (
        (sender, sender_before - 1_250_000, "out"),
        (receiver, receiver_before + 1_250_000, "in"),
    ):
        assert client.get("/wallet/me", headers=headers).json()["balance"] == expected_balance
        entry = client.get("/wallet/transactions", headers=headers).json()[0]
        assert (entry["id"], entry["amount"], entry["note"], entry["direction"]) == (
            transfer["id"], 1_250_000, "50000", direction,
        )
        filtered = client.get("/wallet/transactions", headers=headers, params={"direction":direction}).json()
        assert filtered[0] == entry and all(row["direction"] == direction for row in filtered)


def test_stale_balance_cannot_allow_a_second_debit(client, db):
    import pytest
    from sqlalchemy import select

    from app.modules.identity import User
    from app.modules.wallet import service

    sender = db.scalar(select(User).where(User.username == "user_demo"))
    receiver = db.scalar(select(User).where(User.username == "friend_demo"))
    amount = 3_000_000
    assert sender.balance == 5_000_000
    headers = login(client, "user_demo")

    response = client.post("/wallet/transfer", headers=headers, json={
        "to_phone": receiver.phone, "amount": amount,
    })
    assert response.status_code == 200
    assert sender.balance == 5_000_000

    with pytest.raises(service.TransferRejected, match="Số dư không đủ"):
        service.create_transaction(db, sender, receiver, amount)
    db.rollback()
    assert client.get("/wallet/me", headers=headers).json()["balance"] == 2_000_000
    history = client.get("/wallet/transactions", headers=headers).json()
    assert [t["id"] for t in history if t["direction"] == "out"] == [response.json()["id"]]


def test_login_wrong_password(client):
    r = client.post("/auth/login", json={"username": "user_demo", "password": "sai"})
    assert r.status_code == 401


def test_requires_auth(client):
    assert client.get("/wallet/me").status_code == 401


def test_staff_cannot_use_wallet(client):
    h = login(client, "staff_demo_1")
    assert client.get("/wallet/me", headers=h).status_code == 403


def test_stranger_transfer_triggers_alert(client):
    scam = login(client, "scammer_demo")
    r = client.post("/wallet/transfer", headers=scam, json={"to_phone": "0901000001", "amount": 1_000_000, "note": "chuyen nham"})
    assert r.status_code == 200
    user = login(client, "user_demo")
    inc = client.get("/transactions/incoming", headers=user).json()
    top = inc[0]
    assert top["stranger_alert"] is True and top["stranger_score"] == 5
    assert top["counterparty_phone"] == "098*****11"  # đã che
    assert client.get("/wallet/me", headers=user).json()["balance"] == 6_000_000


def test_friend_transfer_no_alert(client):
    friend = login(client, "friend_demo")
    client.post("/wallet/transfer", headers=friend, json={"to_phone": "0901000001", "amount": 50_000, "note": "tien cho"})
    user = login(client, "user_demo")
    assert client.get("/transactions/incoming", headers=user).json()[0]["stranger_alert"] is False


def test_insufficient_balance(client):
    friend = login(client, "friend_demo")
    r = client.post("/wallet/transfer", headers=friend, json={"to_phone": "0901000001", "amount": 999_000_000})
    assert r.status_code == 400


def test_cannot_transfer_to_self_or_negative(client):
    user = login(client, "user_demo")
    assert client.post("/wallet/transfer", headers=user, json={"to_phone": "0901000001", "amount": 1000}).status_code == 400
    assert client.post("/wallet/transfer", headers=user, json={"to_phone": "0901000002", "amount": -5}).status_code == 422


def test_flagged_account_cannot_transfer(client, db):
    from sqlalchemy import select

    from app.modules.identity.models import User

    u = db.execute(select(User).where(User.username == "scammer_demo")).scalar_one()
    u.flagged = True
    db.commit()
    scam = login(client, "scammer_demo")
    r = client.post("/wallet/transfer", headers=scam, json={"to_phone": "0901000001", "amount": 1000})
    assert r.status_code == 403
    # vẫn nhận được tiền
    friend = login(client, "friend_demo")
    assert client.post("/wallet/transfer", headers=friend, json={"to_phone": "0987000111", "amount": 1000}).status_code == 200
