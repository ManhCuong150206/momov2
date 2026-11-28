"""Khóa đăng nhập sau 5 lần sai, quên mật khẩu qua SMS (giả lập), giới hạn API, ngân sách LLM."""
import re

from sqlalchemy import delete, select

from app.modules.assistant import llm_budget
from app.modules.assistant import llm_client
from app.modules.identity import login_guard
from app.modules.identity import sms
from tests.conftest import login


def _bad(client, username="user_demo", ip_headers=None):
    return client.post("/auth/login", json={"username": username, "password": "sai-mat-khau"}, headers=ip_headers or {})


def test_lock_after_5_failures_then_warning_and_forgot_hint(client):
    msgs = [_bad(client) for _ in range(4)]
    assert all(r.status_code == 401 for r in msgs)
    assert "Còn" not in msgs[0].json()["detail"]  # lần 1: chưa cảnh báo
    assert "Còn 3 lần thử" in msgs[1].json()["detail"] and "Còn 1 lần thử" in msgs[3].json()["detail"]
    r5 = _bad(client)
    assert r5.status_code == 429 and int(r5.headers["Retry-After"]) > 60
    d = r5.json()["detail"]
    assert "sai 5 lần" in d and "thử lại sau" in d and "Quên mật khẩu" in d
    # đang khóa: mật khẩu đúng cũng bị từ chối
    ok = client.post("/auth/login", json={"username": "user_demo", "password": "Demo@1234"})
    assert ok.status_code == 429


def test_lock_is_per_username_and_ip(client):
    for _ in range(5):
        _bad(client)
    assert client.post("/auth/login", json={"username": "user_demo", "password": "Demo@1234"}).status_code == 429
    # tài khoản khác cùng IP vẫn đăng nhập được (chưa tới ngưỡng theo IP)
    login(client, "staff_demo_1")
    # cùng tài khoản từ IP khác không bị khóa: kẻ xấu không khóa được giám khảo ở nơi khác
    assert login_guard.locked("user_demo", "203.0.113.9") == 0


def test_success_resets_counter(client):
    for _ in range(4):
        _bad(client)
    login(client, "user_demo")
    r = _bad(client)
    assert r.status_code == 401 and "Còn" not in r.json()["detail"]


def test_unknown_username_same_message_and_counted(client):
    a = _bad(client, "khong_ton_tai").json()["detail"]
    b = _bad(client, "user_demo").json()["detail"]
    assert a == b == "Sai tên đăng nhập hoặc mật khẩu."


def test_ip_wide_limit_blocks_spraying(client, monkeypatch):
    monkeypatch.setattr(login_guard, "settings", lambda: {"max_attempts": 5, "lock_seconds": 900, "window_seconds": 900,
                                                          "ip_max_failures": 6})
    codes = [_bad(client, f"nguoi_{i}").status_code for i in range(6)]
    assert codes[-1] == 429
    assert client.post("/auth/login", json={"username": "staff_demo_2", "password": "Demo@1234"}).status_code == 429


def test_lock_expires(monkeypatch):
    login_guard.reset()
    for i in range(5):
        login_guard.fail("a", "1.1.1.1", now=100.0 + i)
    assert login_guard.locked("a", "1.1.1.1", now=110.0) > 0
    assert login_guard.locked("a", "1.1.1.1", now=104.0 + 15 * 60 + 1) == 0


def _make_user(db, username="khach_that", phone="0912345678"):
    from app.modules.identity.models import User
    from app.shared.security import hash_password

    u = User(username=username, phone=phone, name="Khách", role="user", password_hash=hash_password("MatKhau123"))
    db.add(u)
    db.commit()
    return u


def test_forgot_and_reset_password_flow(client, db):
    _make_user(db)
    for _ in range(5):
        _bad(client, "khach_that")
    assert client.post("/auth/login", json={"username": "khach_that", "password": "MatKhau123"}).status_code == 429

    sms.outbox.clear()
    r = client.post("/auth/forgot-password", json={"username": "khach_that", "phone": "0912 345 678"})
    assert r.status_code == 200 and r.json()["demo"] is False
    code = re.search(r"\b(\d{6})\b", sms.outbox[-1]["text"]).group(1)
    assert sms.outbox[-1]["phone"] == "0912345678" and code not in r.text  # mã không lộ trong phản hồi API

    assert client.post("/auth/reset-password", json={"username": "khach_that", "code": code, "new_password": "ngan"}).status_code == 422
    assert client.post("/auth/reset-password", json={"username": "khach_that", "code": code, "new_password": "chiconchu"}).status_code == 422
    ok = client.post("/auth/reset-password", json={"username": "khach_that", "code": code, "new_password": "MatKhauMoi9"})
    assert ok.status_code == 200
    # mở khóa và đăng nhập bằng mật khẩu mới; mã đã dùng không dùng lại được
    assert client.post("/auth/login", json={"username": "khach_that", "password": "MatKhauMoi9"}).status_code == 200
    assert client.post("/auth/reset-password", json={"username": "khach_that", "code": code, "new_password": "KhacNua77"}).status_code == 400


def test_forgot_does_not_reveal_accounts(client, db):
    _make_user(db)
    sms.outbox.clear()
    wrong_phone = client.post("/auth/forgot-password", json={"username": "khach_that", "phone": "0999999999"}).json()
    no_user = client.post("/auth/forgot-password", json={"username": "khong_co", "phone": "0912345678"}).json()
    assert wrong_phone == no_user and wrong_phone["demo"] is False
    assert sms.outbox == []  # không gửi SMS khi thông tin không khớp


def test_reset_code_wrong_5_times_is_burned(client, db):
    _make_user(db)
    sms.outbox.clear()
    client.post("/auth/forgot-password", json={"username": "khach_that", "phone": "0912345678"})
    code = re.search(r"\b(\d{6})\b", sms.outbox[-1]["text"]).group(1)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        assert client.post("/auth/reset-password", json={"username": "khach_that", "code": wrong, "new_password": "MatKhauMoi9"}).status_code == 400
    assert client.post("/auth/reset-password", json={"username": "khach_that", "code": code, "new_password": "MatKhauMoi9"}).status_code == 400


def test_demo_accounts_cannot_be_reset(client):
    sms.outbox.clear()
    r = client.post("/auth/forgot-password", json={"username": "user_demo", "phone": "0901000001"}).json()
    assert r["demo"] is True and "dùng thử" in r["message"] and sms.outbox == []
    assert client.post("/auth/reset-password", json={"username": "user_demo", "code": "123456", "new_password": "MatKhauMoi9"}).status_code == 400
    login(client, "user_demo")  # mật khẩu chung không đổi


def test_forgot_rate_limited(client):
    codes = [client.post("/auth/forgot-password", json={"username": "ai_do", "phone": "0912345678"}).status_code for _ in range(4)]
    assert codes[:3] == [200, 200, 200] and codes[3] == 429


def test_simulate_rate_limited(client):
    user = login(client, "user_demo")
    codes = [client.post("/demo/simulate", headers=user).status_code for _ in range(11)]
    assert codes[:10] == [200] * 10 and codes[10] == 429


def test_api_rate_limit_per_ip(client, monkeypatch):
    from app.shared import config

    cfg = config.get_config()
    monkeypatch.setitem(cfg, "security", {**cfg.get("security", {}), "api_rate_per_ip_per_min": 5})
    codes = [client.get("/wallet/me").status_code for _ in range(6)]  # 401 vẫn được đếm
    assert codes[-1] == 429
    assert client.get("/health").status_code == 200  # health không bị giới hạn


def test_llm_budget_stops_bedrock_and_falls_back(db, monkeypatch):
    from app.modules.assistant.models import LlmUsage

    db.execute(delete(LlmUsage))
    db.commit()
    monkeypatch.setattr(llm_budget, "_cfg", lambda: {"max_calls_per_day": 2, "max_tokens_per_day": 10_000})
    monkeypatch.setenv("LLM_PROVIDER", "bedrock")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "test-model")
    calls = []

    def fake_stream(prompt):
        calls.append(1)
        llm_budget.record_tokens(1000, 200)
        yield "Mức rủi ro Cao theo hệ thống. Bạn không nên chuyển lại tiền."

    monkeypatch.setattr(llm_client, "_bedrock_stream", fake_stream)
    risk = {"level": "high", "score": 80, "contributions": [], "overrides": [], "matched_terms": []}
    outs = ["".join(llm_client.stream_reply(risk, {}, [], "x")) for _ in range(3)]
    assert len(calls) == 2  # lượt thứ 3 không gọi Bedrock
    assert outs[0].startswith("Mức rủi ro Cao theo hệ thống") and outs[2].startswith("Mức rủi ro: Cao (80/100)")
    u = llm_budget.usage()
    assert u["calls"] == 2 and u["tokens"] == 2400 and u["exhausted"] is True


def test_llm_budget_token_cap(db, monkeypatch):
    from app.modules.assistant.models import LlmUsage

    db.execute(delete(LlmUsage))
    db.commit()
    monkeypatch.setattr(llm_budget, "_cfg", lambda: {"max_calls_per_day": 100, "max_tokens_per_day": 1000})
    assert llm_budget.reserve()
    llm_budget.record_tokens(900, 200)
    assert llm_budget.reserve() is False


def test_budget_survives_demo_reset(client, db, monkeypatch, tmp_path):
    from app.shared import config
    monkeypatch.setenv("DEMO_ENABLE_RESET", "1")
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path / "uploads")
    from app.modules.assistant.models import LlmUsage

    llm_budget.reserve()
    before = llm_budget.usage()["calls"]
    client.post("/demo/reset", headers=login(client, "user_demo"))
    assert llm_budget.usage()["calls"] == before
    db.expire_all()
    assert db.execute(select(LlmUsage)).scalars().first() is not None


def test_staff_can_view_llm_usage(client):
    assert client.get("/staff/llm-usage", headers=login(client, "staff_demo_1")).json()["max_calls_per_day"] > 0
    assert client.get("/staff/llm-usage", headers=login(client, "user_demo")).status_code == 403
