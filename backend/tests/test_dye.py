from datetime import datetime, timedelta, timezone

import pytest

from app.modules.demo import dye
from tests.conftest import login


def command(action, **kwargs):
    return dye.Command(action=action, version=0, **kwargs)


@pytest.mark.parametrize("score,phase", [(49,"paid"), (50,"active"), (85,"active"), (86,"blocked")])
def test_dye_thresholds(monkeypatch, score, phase):
    monkeypatch.setattr(dye, "assess", lambda c, balance: (score, []))
    s = dye.apply(dye.initial(), command("start"), datetime.now(timezone.utc))
    assert s["phase"] == phase
    assert s["escrow"] == (3_000_000 if phase == "active" else 0)
    assert s["balance"] == (5_000_000 if phase == "blocked" else 2_000_000)


def test_mixed_transfers_and_timeout_settle_exactly(db, monkeypatch):
    from app.modules.identity import User
    from sqlalchemy import select
    owner_id = db.scalar(select(User.id).where(User.username=="user_demo"))
    now = datetime.now(timezone.utc)
    monkeypatch.setattr(dye, "assess", lambda c, balance: (60, []))
    s = dye.apply(dye.initial(), command("start"), now)
    dye.apply(s, command("split"), now)
    assert s["wallets"]["G"] == {"clean": 200000, "shadow": 600000}
    dye.apply(s, command("move",source="G",target="C",amount=111111),now)
    assert sum(w["shadow"] for w in s["wallets"].values()) == s["escrow"]
    assert sum(w["clean"] for w in s["wallets"].values()) == 1000000
    dye.save(db, owner_id, 0, s)
    done = dye.current(db, owner_id, now + timedelta(hours=24))
    assert done["phase"] == "review" and done["escrow"] == 3000000
    done = dye.apply(done, command("verify"), now + timedelta(hours=25))
    assert done["phase"] == "released" and done["escrow"] == 0
    assert sum(w["clean"] for w in done["wallets"].values()) == 4000000


def test_api_recovery_isolated_and_not_replayable(client):
    a, b = login(client,"user_demo"), login(client,"friend_demo")
    path = "/demo/dye"
    normal = client.get("/wallet/me",headers=a).json()
    def post(action, version, **kw):
        return client.post(path,headers=a,json=dict(action=action,version=version,**kw))
    assert post("start",0).json()["phase"] == "active"
    assert post("split",1).status_code == 403
    first, second = login(client,"staff_demo_1"), login(client,"staff_demo_2")
    queue = path + "/staff"
    case = queue + "/" + str(client.get(queue, headers=first).json()[0]["id"])
    assert client.get(queue, headers=second).json() == []
    assert client.get(case, headers=second).status_code == 404
    assert client.get(case, headers=a).status_code == 403
    def staff_post(action, version, headers=first, **kw):
        return client.post(case, headers=headers,json=dict(action=action,version=version,**kw))
    assert staff_post("split",1,headers=second).status_code == 404
    assert staff_post("split",1,headers=b).status_code == 403
    assert staff_post("recover",1).status_code == 409
    assert staff_post("split",1).status_code == 200
    assert staff_post("split",1).status_code == 409
    result = staff_post("exit",2,source="C",amount=100000,gateway="Cửa hàng").json()
    assert result["phase"] == "recovered" and result["balance"] == 5000000
    assert result["locked"] == list("BCDEFG")
    assert sum(w["clean"] for w in result["wallets"].values()) == 1000000
    public = client.get(path,headers=a).json()
    assert set(public) == {"phase","version","balance","amount","expires","transfer_note","refunded"}
    assert public["refunded"] == 3000000
    assert post("recover",3).status_code == 403
    assert client.get(path+"/received",headers=a).json() == []
    assert client.get(path+"/received",headers=b).json() == [{"receipt":1,"amount":3000000,"status":"reversed"}]
    assert post("reset",3).status_code == 200
    assert client.get(case,headers=first).json() == result
    assert client.get(path,headers=b).json()["phase"] == "ready"
    assert client.get("/wallet/me",headers=a).json() == normal


@pytest.mark.parametrize("flags,score", [
    ({"sharing": False}, 35),
    ({"accessibility": True}, 65),
    ({"unknown_call": False, "sharing": False, "new_receiver": True}, 15),
    ({"pasted": True, "amount": 3_500_000}, 65),
    ({"pasted": True, "amount": 3_500_001}, 85),
    ({"shared_device": True, "new_receiver": True}, 100),
])
def test_context_rules(flags, score):
    assert dye.assess(command("start", **flags), 5_000_000)[0] == score


def test_pressure_report_holds_and_refunds_only_marked_branch(client):
    headers = login(client, "user_demo")
    def act(action, version, **kw):
        return client.post("/demo/dye", headers=headers, json=dict(action=action, version=version, **kw))
    act("start", 0)
    staff = login(client,"staff_demo_1")
    case = "/demo/dye/staff/1"
    start = client.get(case,headers=staff).json()
    def investigate(action, version, **kw):
        return client.post(case, headers=staff,json=dict(action=action,version=version,**kw))
    assert investigate("move", 1, source="B", target="C", amount=400000).status_code == 200
    assert act("report", 2).json()["phase"] == "review"
    assert investigate("exit", 3, source="C").status_code == 409
    result = investigate("recover", 3).json()
    assert result["balance"] == 5000000
    assert result["settlement"]["amount"] == 3000000
    assert result["locked"] == ["B", "C"]
    assert all(edge["taint_id"] == start["taint_id"] for edge in result["settlement"]["edges"])


def test_parallel_dye_dossiers_keep_independent_versions(client):
    user, staff = login(client,"user_demo"), login(client,"staff_demo_1")
    path = "/demo/dye"
    for action, version in [("start", 0), ("reset", 1), ("start", 2)]:
        assert client.post(path, headers=user, json={"action":action,"version":version}).status_code == 200
    assert [r["id"] for r in client.get(path+"/staff", headers=staff).json()] == [2, 1]
    assert client.post(path+"/sent/1/report", headers=user, json={"action":"report","version":1}).status_code == 200
    done = client.post(path+"/staff/1", headers=staff, json={"action":"recover","version":2})
    assert done.json()["phase"] == "recovered"
    assert client.get(path, headers=user).json()["phase"] == "active"


def test_chat_case_blocks_linked_return_and_reaches_radar(client):
    user, staff = login(client,"user_demo"), login(client,"staff_demo_1")
    txn_id = client.get("/transactions/incoming", headers=user).json()[0]["id"]
    case = client.post("/cases", headers=user, json={"txn_id":txn_id}).json()
    draft = {"to_phone":"0901000002","amount":150000,"return_txn_id":txn_id}
    assert client.post("/wallet/transfer/preview", headers=user, json=draft).status_code == 200
    path = "/demo/dye"
    protected = {"action":"start","version":0,"txn_id":txn_id,"amount":150000}
    assert client.post(path, headers=user, json=protected).json()["phase"] == "active"
    case_id = client.get(path+"/staff", headers=staff).json()[0]["id"]
    radar = f"{path}/staff/{case_id}"
    assert client.get(radar, headers=staff).json()["linked_case_id"] == case["id"]
    decision = client.post(f"/staff/cases/{case['id']}/decision", headers=staff, json={"decision":"dangerous"})
    assert decision.status_code == 200, decision.text
    assert client.post("/wallet/transfer", headers=user, json=draft).status_code == 409
    assert client.post(path, headers=user, json={"action":"reset","version":1}).status_code == 200
    assert client.post(path, headers=user, json={**protected,"version":2}).status_code == 409
    assert client.post(path+f"/sent/{case_id}/report", headers=user, json={"action":"report","version":1}).status_code == 200
    assert client.post(radar, headers=staff, json={"action":"verify","version":2}).status_code == 409
    assert client.post(radar, headers=staff, json={"action":"recover","version":2}).json()["settlement"]["amount"] == 150000


def test_outgoing_review_flags_counterparty_only(client):
    user = login(client, "user_demo")
    staff = login(client, "staff_demo_1")
    txn_id = client.post("/wallet/transfer", headers=user,
                         json={"to_phone":"0901000002","amount":100000}).json()["id"]
    assert client.get("/assistant/history", headers=user, params={"txn_id":txn_id}).status_code == 200
    case = client.post("/cases", headers=user, json={"txn_id":txn_id}).json()
    decision = client.post(f"/staff/cases/{case['id']}/decision", headers=staff, json={"decision":"dangerous"})
    assert decision.status_code == 200
    wallet = client.get("/wallet/me", headers=user).json()
    assert not wallet["flagged"]
    assert wallet["balance"] == 4900000


def test_legacy_run_can_be_reviewed_only_by_assignee(client, db):
    from sqlalchemy import select
    from app.modules.identity import User
    user_id = db.scalar(select(User.id).where(User.username == "user_demo"))
    state = dye.apply(dye.initial(), command("start"), datetime.now(timezone.utc))
    db.add(dye.Run(user_id=user_id, version=1, state=state))
    db.commit()
    dye.migrate_dye_runs(db)
    dye.migrate_dye_runs(db)
    queue = "/demo/dye/staff"
    rows = client.get(queue, headers=login(client, "staff_demo_1")).json()
    assert len(rows) == 1
    assert client.get(queue, headers=login(client, "staff_demo_2")).json() == []
    assert client.get("/demo/dye/received", headers=login(client, "friend_demo")).json() == []
    view = client.get("/demo/dye", headers=login(client, "user_demo")).json()
    assert "wallets" not in view and view["amount"] == 3000000
