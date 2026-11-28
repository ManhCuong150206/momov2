"""Tạo/cập nhật ca, bằng chứng, gán ca trực, nhật ký và đẩy sự kiện cho người dùng và nhân viên."""
import json
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules import notifications
from app.modules.cases import shift_assign
from app.modules.cases.models import Case, CaseAction, CaseEvidence
from app.modules.identity import User
from app.modules.risk import RiskResult, result_dict
from app.modules.wallet import Transaction
from app.shared import events


@dataclass
class Evidence:
    type: str  # text | image | return_mismatch
    content_or_path: str
    ocr_text: str = ""
    cnn_label: str = ""


def open_case_for(db: Session, user_id: int, txn_id: int) -> Case | None:
    return db.execute(select(Case).where(Case.user_id == user_id, Case.txn_id == txn_id)).scalar_one_or_none()


def changed(case: Case) -> None:
    """Báo cho người dùng (màn trợ lý) và mọi nhân viên (hàng đợi) rằng ca đã đổi."""
    data = {"case_id": case.id, "status": case.status, "decision": case.decision}
    notifications.push(case.user_id, "case_changed", data)
    notifications.push_role("staff", "queue_changed", data)


def upsert_case(db: Session, user: User, txn: Transaction, result: RiskResult, evidence: list[Evidence]) -> Case:
    case = open_case_for(db, user.id, txn.id)
    if case is None:
        case = Case(user_id=user.id, txn_id=txn.id)
        db.add(case)
        shift_assign.assign(db, case)
    case.risk_score = result.score
    case.risk_level = result.level
    case.explanation_json = json.dumps(result_dict(result), ensure_ascii=False)
    db.flush()
    # Đồng bộ hội thoại, giữ lại các lần đối chiếu người nhận đã báo trước đó.
    existing_checks = set()
    for ev in db.execute(select(CaseEvidence).where(CaseEvidence.case_id == case.id)).scalars():
        if ev.type == "return_mismatch":
            existing_checks.add(ev.content_or_path)
        else:
            db.delete(ev)
    for e in evidence:
        if e.type == "return_mismatch":
            if e.content_or_path in existing_checks:
                continue
            existing_checks.add(e.content_or_path)
        db.add(CaseEvidence(case_id=case.id, type=e.type, content_or_path=e.content_or_path, ocr_text=e.ocr_text, cnn_label=e.cnn_label))
    db.commit()
    changed(case)
    return case


def log_action(db: Session, case_id: int, staff_id: int, action: str, note: str = "") -> None:
    db.add(CaseAction(case_id=case_id, staff_id=staff_id, action=action, note=note[:2000]))
    db.commit()


@events.subscribe(events.USER_LOGGED_IN)
def assign_pending_on_staff_login(db: Session, user: User) -> None:
    """Ca tạo lúc không có nhân viên trực được gán khi có nhân viên đăng nhập (thay cho việc quét mỗi lần tải hàng đợi)."""
    if user.role != "staff":
        return
    shift_assign.ensure_roster(db, shift_assign.shift_of()[1])
    pending = list(db.execute(select(Case).where(Case.assigned_staff.is_(None), Case.status != "done")).scalars())
    for c in pending:
        shift_assign.assign(db, c)
    db.commit()
    if pending:
        notifications.push_role("staff", "queue_changed", {})
