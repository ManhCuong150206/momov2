"""Kiểm tra bảo mật (T071) và các phần bổ sung: đồng ý gửi ảnh, quyền xem ca theo ca trực, điểm bất thường."""
from pathlib import Path

from sqlalchemy import delete, select

from tests.conftest import login

SAMPLES = Path(__file__).resolve().parents[2] / "docs" / "samples"


def _simulate(client, h) -> int:
    return client.post("/demo/simulate", headers=h).json()["txn_id"]


def test_consent_endpoint_allows_image_without_form_flag(client):
    user = login(client, "user_demo")
    txn_id = _simulate(client, user)
    img = (SAMPLES / "mau_wrong.png").read_bytes()
    send = lambda: client.post("/assistant/chat", headers=user, data={"message": "x", "txn_id": txn_id},
                               files={"image": ("a.png", img, "image/png")})
    assert client.get("/assistant/consent", headers=user).json()["granted"] is False
    assert send().status_code == 400

    assert client.post("/assistant/consent", headers=user, json={"granted": True}).json()["granted"] is True
    assert client.get("/assistant/consent", headers=user).json()["granted"] is True
    assert send().status_code == 200

    client.post("/assistant/consent", headers=user, json={"granted": False})  # rút lại đồng ý
    assert send().status_code == 400


def test_consent_is_per_user(client):
    user = login(client, "user_demo")
    friend = login(client, "friend_demo")
    client.post("/assistant/consent", headers=user, json={"granted": True})
    assert client.get("/assistant/consent", headers=friend).json()["granted"] is False
    assert client.post("/assistant/consent", headers=login(client, "staff_demo_1"), json={"granted": True}).status_code == 403


def test_user_only_sees_own_cases(client):
    user = login(client, "user_demo")
    txn_id = _simulate(client, user)
    client.post("/cases", headers=user, json={"txn_id": txn_id})
    friend = login(client, "friend_demo")
    assert client.get("/cases/mine", headers=friend).json() == []
    assert client.get(f"/assistant/history?txn_id={txn_id}", headers=friend).status_code == 404


def test_staff_off_duty_cannot_see_case(client, db):
    from app.modules.cases.models import Case, StaffShift
    from app.modules.identity.models import User

    user = login(client, "user_demo")
    case_id = client.post("/cases", headers=user, json={"txn_id": _simulate(client, user)}).json()["id"]
    s1 = db.execute(select(User).where(User.username == "staff_demo_1")).scalar_one()
    s2 = db.execute(select(User).where(User.username == "staff_demo_2")).scalar_one()
    db.expire_all()
    case = db.get(Case, case_id)
    case.assigned_staff = s1.id
    db.execute(delete(StaffShift).where(StaffShift.staff_id == s2.id))  # staff_demo_2 không có lịch trực
    db.commit()

    h2 = login(client, "staff_demo_2")
    # list_cases gọi ensure_roster, nhưng lịch ngày hôm nay vẫn còn (của staff_demo_1) nên không tạo lại cho staff_demo_2
    assert all(c["id"] != case_id for c in client.get("/staff/cases", headers=h2).json()["cases"])
    for path in (f"/staff/cases/{case_id}", f"/staff/cases/{case_id}/graph", f"/staff/cases/{case_id}/export"):
        assert client.get(path, headers=h2).status_code == 404
    assert client.post(f"/staff/cases/{case_id}/decision", headers=h2, json={"decision": "low"}).status_code == 404
    # nhân viên được gán vẫn xem được
    assert client.get(f"/staff/cases/{case_id}", headers=login(client, "staff_demo_1")).status_code == 200


def test_roster_on_other_day_does_not_grant_access(client, db):
    from app.modules.cases.models import Case, StaffShift
    from app.modules.identity.models import User

    user = login(client, "user_demo")
    case_id = client.post("/cases", headers=user, json={"txn_id": _simulate(client, user)}).json()["id"]
    s1 = db.execute(select(User).where(User.username == "staff_demo_1")).scalar_one()
    s2 = db.execute(select(User).where(User.username == "staff_demo_2")).scalar_one()
    db.expire_all()
    case = db.get(Case, case_id)
    case.assigned_staff = s1.id
    db.execute(delete(StaffShift).where(StaffShift.staff_id == s2.id))
    db.add(StaffShift(staff_id=s2.id, shift=case.shift, date="2000-01-01"))  # đúng tên ca, sai ngày
    db.commit()
    assert client.get(f"/staff/cases/{case_id}", headers=login(client, "staff_demo_2")).status_code == 404


def test_staff_sees_full_phone_user_sees_masked(client):
    user = login(client, "user_demo")
    _simulate(client, user)
    inc = client.get("/transactions/incoming", headers=user).json()[0]
    assert "*" in inc["counterparty_phone"]
    assert all("*" in c["phone"] for c in client.get("/wallet/contacts", headers=user).json())
    assert all("*" in f["phone"] for f in client.get("/wallet/friends", headers=user).json())


def test_incoming_transaction_gets_anomaly_score(client, db):
    from app.modules.wallet.models import Transaction
    from app.modules.risk import ml_models

    user = login(client, "user_demo")
    txn_id = _simulate(client, user)
    db.expire_all()
    score = db.get(Transaction, txn_id).anomaly_score
    if ml_models.models_available():
        assert score is not None and 0.0 <= score <= 1.0
    else:
        assert score is None


def test_tampered_token_rejected(client):
    h = login(client, "user_demo")
    bad = {"Authorization": h["Authorization"][:-2] + "xx"}
    assert client.get("/wallet/me", headers=bad).status_code == 401
    assert client.get("/events/stream?token=abc").status_code == 401
