"""Đẩy sự kiện thời gian thực: server chỉ gửi khi có thao tác; hub chuyển sự kiện an toàn từ thread khác."""
import asyncio
import threading

import pytest

from app.modules import notifications
from app.modules.notifications import live
from tests.conftest import login


@pytest.fixture()
def pushes(monkeypatch):
    got: list[tuple] = []
    monkeypatch.setattr(notifications, "push", lambda uid, ev, data=None: got.append(("user", uid, ev)))
    monkeypatch.setattr(notifications, "push_role", lambda role, ev, data=None: got.append(("role", role, ev)))
    monkeypatch.setattr(notifications, "broadcast", lambda ev, data=None: got.append(("all", None, ev)))
    monkeypatch.setattr(live, "push", lambda uid, ev, data=None: got.append(("user", uid, ev)))
    return got


def _events(got):
    return [g[2] for g in got]


def test_simulate_pushes_incoming_to_receiver(client, pushes):
    user = login(client, "user_demo")
    me = client.get("/wallet/me", headers=user).json()
    client.post("/demo/simulate", headers=user)
    assert "txn_incoming" in _events(pushes) and "wallet_changed" in _events(pushes)


def test_case_flow_pushes_queue_and_case_events(client, pushes):
    user = login(client, "user_demo")
    txn = client.post("/demo/simulate", headers=user).json()["txn_id"]
    pushes.clear()
    cid = client.post("/cases", headers=user, json={"txn_id": txn}).json()["id"]
    assert ("role", "staff", "queue_changed") in pushes and "case_changed" in _events(pushes)
    staff = login(client, "staff_demo_1")
    pushes.clear()
    client.post(f"/staff/cases/{cid}/decision", headers=staff, json={"decision": "low"})
    assert {"notification", "case_changed", "queue_changed"} <= set(_events(pushes))


def test_reads_do_not_push_or_write(client, db, pushes):
    from sqlalchemy import func, select

    from app.modules.cases.models import StaffShift

    staff = login(client, "staff_demo_1")
    before = db.execute(select(func.count()).select_from(StaffShift)).scalar()
    pushes.clear()
    for _ in range(3):
        client.get("/staff/cases", headers=staff)
        client.get("/transactions/incoming", headers=login(client, "user_demo"))
    db.expire_all()
    assert pushes == [] and db.execute(select(func.count()).select_from(StaffShift)).scalar() == before


def test_reset_broadcasts(client, pushes, monkeypatch, tmp_path):
    from app.shared import config
    monkeypatch.setenv("DEMO_ENABLE_RESET", "1")
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path / "uploads")
    client.post("/demo/reset", headers=login(client, "user_demo"))
    assert ("all", None, "reset") in pushes


def test_staff_login_assigns_pending_cases(client, db):
    from app.modules.cases.models import Case

    user = login(client, "user_demo")
    txn = client.post("/demo/simulate", headers=user).json()["txn_id"]
    cid = client.post("/cases", headers=user, json={"txn_id": txn}).json()["id"]
    c = db.get(Case, cid)
    c.assigned_staff = None
    db.commit()
    login(client, "staff_demo_2")
    db.expire_all()
    assert db.get(Case, cid).assigned_staff is not None


def test_live_hub_delivers_from_other_thread():
    async def run():
        live.bind_loop(asyncio.get_running_loop())
        q = live.subscribe(42, "user")
        try:
            threading.Thread(target=live.push, args=(42, "txn_incoming", {"txn_id": 1})).start()
            ev, data = await asyncio.wait_for(q.get(), 2)
            assert ev == "txn_incoming" and data["txn_id"] == 1
            live.push(7, "x", {})  # người khác: không nhận
            await asyncio.sleep(0.05)
            assert q.empty()
        finally:
            live.unsubscribe(42, "user", q)

    asyncio.run(run())
