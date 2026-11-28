"""Luồng đầu cuối: mô phỏng -> cảnh báo -> chat (ảnh) -> ca -> nhân viên kết luận -> thông báo."""
import json
from pathlib import Path

from tests.conftest import login

SAMPLES = Path(__file__).resolve().parents[2] / "docs" / "samples"


def parse_sse(text: str):
    events = []
    for block in text.strip().split("\n\n"):
        ev = {}
        for line in block.splitlines():
            if line.startswith("event: "):
                ev["event"] = line[7:]
            elif line.startswith("data: "):
                ev["data"] = json.loads(line[6:])
        if ev:
            events.append(ev)
    return events


def simulate(client, h):
    r = client.post("/demo/simulate", headers=h)
    assert r.status_code == 200 and r.json()["alert"] is True
    return r.json()["txn_id"]


def test_full_flow_dangerous(client):
    user = login(client, "user_demo")
    txn_id = simulate(client, user)

    # chat với ảnh mẫu
    img = (SAMPLES / "mau_wrong.png").read_bytes()
    r = client.post("/assistant/chat", headers=user, data={"message": "Có người nhắn bảo chuyển nhầm", "txn_id": txn_id, "consent": "true"},
                    files={"image": ("a.png", img, "image/png")})
    assert r.status_code == 200
    ev = parse_sse(r.text)
    risk = next(e for e in ev if e["event"] == "risk")["data"]
    assert risk["level"] in ("medium", "high") and risk["contributions"]
    assert any(e["event"] == "token" for e in ev) and ev[-1]["event"] == "done"
    assert risk["image"]["cnn_label"] in ("wrong", "threat", "fake_receipt", "normal")

    # gửi ca (tạo thủ công hoặc đã tự tạo)
    c = client.post("/cases", headers=user, json={"txn_id": txn_id})
    assert c.status_code == 201
    case_id = c.json()["id"]

    staff = login(client, "staff_demo_1")
    lst = client.get("/staff/cases", headers=staff).json()
    assert any(x["id"] == case_id for x in lst["cases"])
    d = client.get(f"/staff/cases/{case_id}", headers=staff).json()
    assert d["explanation"]["contributions"] and d["phone"]["carrier"]["simulated"] is True
    assert any(e["type"] == "image" for e in d["evidence"])
    g = client.get(f"/staff/cases/{case_id}/graph", headers=staff).json()
    assert len(g["nodes"]) >= 2 and g["suggested_group"]  # thiết bị chung với tài khoản lừa đảo demo

    # nhân viên kết luận nguy hiểm
    r = client.post(f"/staff/cases/{case_id}/decision", headers=staff, json={"decision": "dangerous"})
    assert r.status_code == 200
    polled = client.get("/events/poll", headers=user).json()
    assert any(n["type"] == "decision_dangerous" for n in polled)
    assert client.get("/cases/mine", headers=user).json()[0]["decision"] == "dangerous"
    # tài khoản người chuyển bị gắn cờ
    assert d["sender"]["phone"]
    exp = client.get(f"/staff/cases/{case_id}/export?format=csv", headers=staff)
    assert exp.status_code == 200 and "txn_id" in exp.text
    d2 = client.get(f"/staff/cases/{case_id}", headers=staff).json()
    assert {a["action"] for a in d2["actions"]} >= {"open", "decision_dangerous", "export"}  # audit log
    # người dùng không xem được cổng nhân viên
    assert client.get("/staff/cases", headers=user).status_code == 403


def test_decision_low_shows_banner(client):
    user = login(client, "user_demo")
    txn_id = simulate(client, user)
    case_id = client.post("/cases", headers=user, json={"txn_id": txn_id}).json()["id"]
    staff = login(client, "staff_demo_2")
    client.post(f"/staff/cases/{case_id}/decision", headers=staff, json={"decision": "low"})
    assert client.get("/cases/mine", headers=user).json()[0]["banner"] == "Độ nguy hiểm thấp"
    assert any(n["type"] == "decision_low" for n in client.get("/events/poll", headers=user).json())
    # kết luận lần hai bị chặn
    assert client.post(f"/staff/cases/{case_id}/decision", headers=staff, json={"decision": "dangerous"}).status_code == 409


def test_image_requires_consent_and_validates(client):
    user = login(client, "user_demo")
    txn_id = simulate(client, user)
    img = (SAMPLES / "mau_wrong.png").read_bytes()
    r = client.post("/assistant/chat", headers=user, data={"message": "x", "txn_id": txn_id}, files={"image": ("a.png", img, "image/png")})
    assert r.status_code == 400
    r = client.post("/assistant/chat", headers=user, data={"message": "x", "txn_id": txn_id, "consent": "true"},
                    files={"image": ("a.png", b"not an image", "image/png")})
    assert r.status_code == 415
    r = client.post("/assistant/chat", headers=user, data={"message": "x", "txn_id": txn_id, "consent": "true"},
                    files={"image": ("a.gif", img, "image/gif")})
    assert r.status_code == 415
    big = b"\x89PNG" + b"0" * (6 * 1024 * 1024)
    r = client.post("/assistant/chat", headers=user, data={"message": "x", "txn_id": txn_id, "consent": "true"},
                    files={"image": ("a.png", big, "image/png")})
    assert r.status_code == 413


def test_user_cannot_access_other_users_transaction(client):
    friend = login(client, "friend_demo")
    user = login(client, "user_demo")
    txn_id = simulate(client, user)
    r = client.post("/assistant/chat", headers=friend, data={"message": "x", "txn_id": txn_id})
    assert r.status_code == 404
    assert client.post("/cases", headers=friend, json={"txn_id": txn_id}).status_code == 404


def test_blacklisted_sender_auto_case_high(client, db):
    from sqlalchemy import select

    from app.modules.risk.models import PhoneBlacklist
    from app.modules.identity.models import User

    scam = db.execute(select(User).where(User.username == "scammer_demo")).scalar_one()
    db.add(PhoneBlacklist(phone=scam.phone, source="test", reason="t"))
    db.commit()
    s = login(client, "scammer_demo")
    client.post("/wallet/transfer", headers=s, json={"to_phone": "0901000001", "amount": 1000, "note": "tien"})
    user = login(client, "user_demo")
    txn_id = client.get("/transactions/incoming", headers=user).json()[0]["id"]
    r = client.post("/assistant/chat", headers=user, data={"message": "ok", "txn_id": txn_id})
    risk = next(e for e in parse_sse(r.text) if e["event"] == "risk")["data"]
    assert risk["level"] == "high" and risk["case_id"] and risk["auto_case"]


def test_staff_phone_lookup_validation(client):
    staff = login(client, "staff_demo_1")
    assert client.get("/staff/phone/0987000111", headers=staff).json()["carrier"]["agency_flag"] is True
    assert client.get("/staff/phone/abc", headers=staff).status_code == 422


def test_reset_restores_demo(client, monkeypatch, tmp_path):
    monkeypatch.setenv("DEMO_ENABLE_RESET", "1")
    from app.shared import config
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path / "uploads")
    user = login(client, "user_demo")
    simulate(client, user)
    assert client.post("/demo/reset", headers=user).status_code == 200
    user = login(client, "user_demo")
    assert client.get("/wallet/me", headers=user).json()["balance"] == 5_000_000
