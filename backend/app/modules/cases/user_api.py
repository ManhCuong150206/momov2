"""Phía người dùng: xem tiến độ và kết luận của các ca thuộc ví của mình."""
from collections import defaultdict

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.cases.models import Case, CaseAction
from app.modules.cases.service import open_case_for
from app.modules.identity import User, require_role
from app.shared.db import aware, get_db

router = APIRouter(tags=["cases"])
user_only = require_role("user")
BANNER = {"low": "Độ nguy hiểm thấp", "dangerous": "Nhân viên đã xác nhận có dấu hiệu nguy hiểm"}
REVIEW_ACTIONS = {"open", "message", "decision_low", "decision_dangerous"}


@router.get("/cases/return-context/{txn_id}")
def return_context(txn_id: int, user: User = Depends(user_only), db: Session = Depends(get_db)):
    case = open_case_for(db, user.id, txn_id)
    if case is None:
        return {"case": None}
    return {"case": {"id": case.id, "status": case.status, "decision": case.decision}}


def _progress(case: Case, actions: list[CaseAction]) -> list[dict]:
    steps = [{"stage": "received", "at": aware(case.created_at).isoformat()}]
    decision = next((a for a in actions if a.action == f"decision_{case.decision}"), None)
    review = next((a for a in actions if a.action in {"open", "message"} and (decision is None or a.id < decision.id)), None)
    if case.status == "in_progress" or (case.status == "done" and review):
        steps.append({"stage": "in_progress", "at": aware(review.created_at).isoformat() if review else None})
    if case.status == "done":
        steps.append({"stage": "done", "at": aware(decision.created_at).isoformat() if decision else None})
    return steps


@router.get("/cases/mine")
def my_cases(user: User = Depends(user_only), db: Session = Depends(get_db)):
    rows = db.scalars(select(Case).where(Case.user_id == user.id).order_by(Case.id.desc())).all()
    actions = defaultdict(list)
    if rows:
        action_query = (
            select(CaseAction)
            .join(Case, Case.id == CaseAction.case_id)
            .where(Case.user_id == user.id, CaseAction.action.in_(REVIEW_ACTIONS))
            .order_by(CaseAction.id)
        )
        for action in db.scalars(action_query):
            actions[action.case_id].append(action)
    return [{"id": c.id, "txn_id": c.txn_id, "status": c.status, "decision": c.decision, "risk_level": c.risk_level,
             "banner": BANNER.get(c.decision or ""), "created_at": aware(c.created_at).isoformat(),
             "progress": _progress(c, actions[c.id])} for c in rows]
