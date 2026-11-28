from datetime import datetime, timedelta

from app.modules.cases.models import Case, CaseAction
from app.modules.cases.user_api import _progress
from tests.conftest import login


def test_progress_uses_first_review_and_ignores_internal_actions():
    created = datetime(2026, 11, 28, 5)
    case = Case(status="done", decision="low", created_at=created)
    actions = [
        CaseAction(id=i, action=action, created_at=created + timedelta(minutes=i))
        for i, action in enumerate(["export", "message", "open", "decision_low", "message"], 1)
    ]
    assert _progress(case, actions) == [
        {"stage": "received", "at": "2026-11-28T05:00:00+00:00"},
        {"stage": "in_progress", "at": "2026-11-28T05:02:00+00:00"},
        {"stage": "done", "at": "2026-11-28T05:04:00+00:00"},
    ]


def test_progress_does_not_invent_a_review_when_decision_is_direct():
    created = datetime(2026, 11, 28, 5)
    case = Case(status="done", decision="dangerous", created_at=created)
    actions = [
        CaseAction(id=1, action="decision_dangerous", created_at=created + timedelta(minutes=1)),
        CaseAction(id=2, action="message", created_at=created + timedelta(minutes=2)),
    ]
    assert [step["stage"] for step in _progress(case, actions)] == ["received", "done"]
    assert _progress(case, [])[-1] == {"stage": "done", "at": None}


def test_case_progress_is_owner_only_and_omits_staff_notes(client):
    user = login(client, "user_demo")
    friend = login(client, "friend_demo")
    staff = login(client, "staff_demo_1")
    txn_id = client.get("/transactions/incoming", headers=user).json()[0]["id"]
    case_id = client.post("/cases", headers=user, json={"txn_id": txn_id}).json()["id"]

    def case():
        return client.get("/cases/mine", headers=user).json()[0]

    assert [step["stage"] for step in case()["progress"]] == ["received"]
    assert client.get("/cases/mine", headers=friend).json() == []
    assert client.get(f"/staff/cases/{case_id}", headers=staff).status_code == 200
    assert [step["stage"] for step in case()["progress"]] == ["received", "in_progress"]
    assert client.post(f"/staff/cases/{case_id}/decision", headers=staff, json={"decision": "low"}).status_code == 200
    result = case()
    assert result["banner"] == "Độ nguy hiểm thấp"
    assert [step["stage"] for step in result["progress"]] == ["received", "in_progress", "done"]
    assert all(set(step) == {"stage", "at"} and step["at"].endswith("+00:00") for step in result["progress"])
