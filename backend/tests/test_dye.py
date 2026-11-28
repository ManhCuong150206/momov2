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
    assert post("split",1).status_code == 200
    assert post("split",1).status_code == 409
    result = post("exit",2,source="C",amount=100000,gateway="Cửa hàng").json()
    assert result["phase"] == "recovered" and result["balance"] == 5000000
    assert result["locked"] == list("BCDEFG")
    assert sum(w["clean"] for w in result["wallets"].values()) == 1000000
    assert post("recover",3).status_code == 409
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
    start = act("start", 0).json()
    assert act("move", 1, source="B", target="C", amount=400000).status_code == 200
    assert act("report", 2).json()["phase"] == "review"
    assert act("exit", 3, source="C").status_code == 409
    result = act("recover", 3).json()
    assert result["balance"] == 5000000
    assert result["settlement"]["amount"] == 3000000
    assert result["locked"] == ["B", "C"]
    assert all(edge["taint_id"] == start["taint_id"] for edge in result["settlement"]["edges"])
