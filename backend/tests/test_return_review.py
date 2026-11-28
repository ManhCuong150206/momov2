from tests.conftest import login


def test_return_case_notice_is_scoped_to_wallet_and_transaction(client):
    user = login(client, "user_demo")
    other = login(client, "friend_demo")
    txn = client.post("/demo/simulate", headers=user).json()["txn_id"]
    case_id = client.post("/cases", headers=user, json={"txn_id": txn}).json()["id"]
    path = f"/cases/return-context/{txn}"
    notice = client.get(path, headers=user).json()["case"]
    assert notice == {"id": case_id, "status": "new", "decision": None}
    assert client.get(path, headers=other).json() == {"case": None}
    assert client.get("/cases/return-context/999999", headers=user).json() == {"case": None}
    assert client.get(path).status_code == 401


def test_linked_returns_share_one_limit_even_when_requests_overlap(client):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    user = login(client, "user_demo")
    original = client.get("/transactions/incoming", headers=user).json()[0]
    draft = {"to_phone": "0901000002", "amount": 125_000, "return_txn_id": original["id"]}
    balance = client.get("/wallet/me", headers=user).json()["balance"]
    barrier = Barrier(2)

    def confirm(_):
        barrier.wait(timeout=10)
        return client.post("/wallet/transfer", headers=user, json=draft).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(confirm, range(2))) == [200, 409]
    check = client.post("/wallet/transfer/preview", headers=user, json=draft).json()["return_check"]
    assert (check["returned_amount"], check["remaining_amount"]) == (125_000, 75_000)
    assert client.get("/wallet/me", headers=user).json()["balance"] == balance - 125_000
    assert client.post("/wallet/transfer", headers=user, json={**draft, "amount": 75_000}).status_code == 200
    assert client.post("/wallet/transfer", headers=user, json={**draft, "amount": 1}).status_code == 409
    assert client.get("/wallet/me", headers=user).json()["balance"] == balance - original["amount"]


def test_return_to_different_wallet_is_blocked_and_report_keeps_evidence(client):
    user = login(client, "user_demo")
    scammer = login(client, "scammer_demo")
    txn = client.post("/wallet/transfer", headers=scammer, json={
        "to_phone": "0901000001", "amount": 3_000_000, "note": "Chuyển nhầm",
    }).json()
    txn_id = txn["id"]
    draft = {"to_phone": "0987000222", "amount": 3_000_000, "return_txn_id": txn_id}
    before = client.get("/wallet/me", headers=user).json()["balance"]
    history_before = client.get("/wallet/transactions", headers=user).json()

    preview = client.post("/wallet/transfer/preview", headers=user, json=draft)
    assert preview.status_code == 200
    view = preview.json()
    assert view["return_check"]["recipient_mismatch"] is True
    assert view["return_check"]["original_amount"] == 3_000_000
    assert view["recipient_phone"] == "098*****22"
    assert client.post("/wallet/transfer", headers=user, json=draft).status_code == 409
    assert client.get("/wallet/me", headers=user).json()["balance"] == before
    assert client.get("/wallet/transactions", headers=user).json() == history_before

    payload = {"txn_id": txn_id, "return_attempt": {"to_phone": draft["to_phone"], "amount": draft["amount"]}}
    first = client.post("/cases", headers=user, json=payload)
    assert first.status_code == 201
    case_id = first.json()["id"]
    assert client.post("/cases", headers=user, json=payload).json()["id"] == case_id
    assert client.post("/cases", headers=user, json={"txn_id": txn_id}).json()["id"] == case_id
    staff = login(client, "staff_demo_1")
    evidence = client.get(f"/staff/cases/{case_id}", headers=staff).json()["evidence"]
    checks = [e["content"] for e in evidence if e["type"] == "return_mismatch"]
    assert len(checks) == 1 and "098*****11" in checks[0] and "098*****22" in checks[0]


def test_only_recipient_can_review_transaction_and_same_sender_is_not_mismatch(client):
    user = login(client, "user_demo")
    friend = login(client, "friend_demo")
    txn_id = client.get("/transactions/incoming", headers=user).json()[0]["id"]
    draft = {"to_phone": "0901000002", "amount": 200_000, "return_txn_id": txn_id}
    view = client.post("/wallet/transfer/preview", headers=user, json=draft).json()
    assert view["return_check"]["recipient_mismatch"] is False
    report = {"txn_id": txn_id, "return_attempt": {"to_phone": draft["to_phone"], "amount": draft["amount"]}}
    assert client.post("/cases", headers=user, json=report).status_code == 400

    other_draft = {**draft, "to_phone": "0987000222"}
    for route in ("/wallet/transfer/preview", "/wallet/transfer"):
        assert client.post(route, headers=friend, json=other_draft).status_code == 404
    assert client.post("/cases", headers=friend, json=report).status_code == 404
    assert client.post("/wallet/transfer", headers=user, json=draft).status_code == 200


def test_demo_reset_is_disabled_by_default_for_user_and_staff(client, monkeypatch, tmp_path):
    from app.shared import config

    monkeypatch.delenv("DEMO_ENABLE_RESET", raising=False)
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path)
    evidence = tmp_path / "test-evidence.png"
    evidence.write_bytes(b"demo")
    user = login(client, "user_demo")
    staff = login(client, "staff_demo_1")
    txn = client.post("/demo/simulate", headers=user).json()["txn_id"]

    for headers in (user, staff):
        assert client.get("/demo/capabilities", headers=headers).json() == {"reset_enabled": False}
        assert client.post("/demo/reset", headers=headers).status_code == 403
    assert evidence.exists()
    assert client.get("/transactions/incoming", headers=user).json()[0]["id"] == txn
