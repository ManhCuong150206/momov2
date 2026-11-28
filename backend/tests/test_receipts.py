import pytest

from tests.conftest import login


def test_receipt_matches_only_an_incoming_transaction_for_this_wallet(client):
    user = login(client, "user_demo")
    sender = login(client, "friend_demo")
    txn = client.get("/transactions/incoming", headers=user).json()[0]
    payload = {"txn_id": txn["id"], "amount": txn["amount"]}

    matched = client.post("/wallet/receipts/check", headers=user, json=payload)
    assert matched.status_code == 200
    assert matched.json() == {
        "status": "matched",
        "transaction": {key: txn[key] for key in ("id", "amount", "counterparty_name", "counterparty_phone", "created_at")},
    }
    assert matched.json()["transaction"]["created_at"].endswith("+00:00")
    assert matched.json()["transaction"]["counterparty_phone"] == "090*****02"

    mismatch = client.post("/wallet/receipts/check", headers=user, json={**payload, "amount": txn["amount"] + 1})
    assert mismatch.json()["status"] == "amount_mismatch"
    assert mismatch.json()["transaction"]["amount"] == txn["amount"]

    other = client.post("/wallet/receipts/check", headers=sender, json=payload)
    missing = client.post("/wallet/receipts/check", headers=user, json={**payload, "txn_id": txn["id"] + 1000})
    assert other.json() == missing.json() == {"status": "not_found", "transaction": None}
    assert client.get("/transactions/incoming", headers=user).json() == [txn]
    assert client.post("/wallet/receipts/check", json=payload).status_code == 401
    staff = login(client, "staff_demo_1")
    assert client.post("/wallet/receipts/check", headers=staff, json=payload).status_code == 403


@pytest.mark.parametrize("field,value", [("txn_id", 0), ("txn_id", "1"), ("txn_id", True), ("amount", 1.25), ("amount", 0)])
def test_receipt_fields_must_be_positive_integers(client, field, value):
    user = login(client, "user_demo")
    payload = {"txn_id": 1, "amount": 200_000, field: value}
    assert client.post("/wallet/receipts/check", headers=user, json=payload).status_code == 422
