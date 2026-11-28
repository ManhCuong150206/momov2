"""Giới hạn tần suất chatbot: theo tài khoản và toàn hệ thống."""
from app.shared import rate_limit
from tests.conftest import login


def test_per_user_window_slides(monkeypatch):
    monkeypatch.setattr(rate_limit, "_limits", lambda: (10, 60))
    rate_limit.reset()
    for i in range(10):
        assert rate_limit.check(1, now=100.0 + i) == 0
    wait = rate_limit.check(1, now=110.0)
    assert 49 <= wait <= 51  # lượt đầu (t=100) hết hạn lúc t=160
    assert rate_limit.check(2, now=110.0) == 0  # tài khoản khác không bị ảnh hưởng
    assert rate_limit.check(1, now=160.5) == 0  # cửa sổ trượt qua lượt đầu


def test_global_limit(monkeypatch):
    rate_limit.reset()
    monkeypatch.setattr(rate_limit, "_limits", lambda: (100, 5))
    for uid in range(5):
        assert rate_limit.check(uid, now=1.0) == 0
    assert rate_limit.check(99, now=2.0) > 0


def test_chat_returns_429_with_retry_after(client, monkeypatch):
    monkeypatch.setattr(rate_limit, "_limits", lambda: (2, 60))
    user = login(client, "user_demo")
    txn_id = client.post("/demo/simulate", headers=user).json()["txn_id"]
    data = {"message": "chuyển nhầm", "txn_id": txn_id}
    assert client.post("/assistant/chat", headers=user, data=data).status_code == 200
    assert client.post("/assistant/chat", headers=user, data=data).status_code == 200
    r = client.post("/assistant/chat", headers=user, data=data)
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1 and "thử lại" in r.json()["detail"]
    # tài khoản khác vẫn chat được
    friend = login(client, "friend_demo")
    own = client.get("/transactions/incoming", headers=friend).json()
    if own:
        assert client.post("/assistant/chat", headers=friend, data={"message": "x", "txn_id": own[0]["id"]}).status_code == 200
