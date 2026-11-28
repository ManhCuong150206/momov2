import csv
import io
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.modules import notifications, risk
from app.modules.cases import service as audit
from app.modules.cases import shift_assign
from app.modules.cases.models import Case, CaseAction, CaseEvidence
from app.modules.identity import User, require_role
from app.modules.notifications import Message
from app.modules.wallet import Transaction, block_return
from app.shared.db import get_db

router = APIRouter(prefix="/staff", tags=["staff"])
staff_only = require_role("staff")
LEVEL_ORDER = {"high": 0, "medium": 1, "low": 2}


def _aware(dt):
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _get_case(db: Session, staff: User, case_id: int) -> Case:
    case = db.get(Case, case_id)
    if case is None or not shift_assign.staff_can_see(db, staff, case):
        raise HTTPException(404, "Không tìm thấy ca")  # không lộ sự tồn tại của ca ngoài quyền
    return case


def _summary(db: Session, c: Case) -> dict:
    txn = db.get(Transaction, c.txn_id)
    sender, victim = db.get(User, txn.receiver_id if txn.sender_id == c.user_id else txn.sender_id), db.get(User, c.user_id)
    wait = int((datetime.now(timezone.utc) - _aware(c.created_at)).total_seconds() // 60)
    return {
        "id": c.id, "status": c.status, "decision": c.decision, "risk_level": c.risk_level, "risk_score": c.risk_score,
        "shift": c.shift, "shift_label": shift_assign.SHIFT_VI.get(c.shift, c.shift), "assigned_staff": c.assigned_staff,
        "created_at": c.created_at.isoformat(), "wait_minutes": wait,
        "amount": txn.amount, "sender_phone": sender.phone, "victim_name": victim.name,
    }


@router.get("/cases")
def list_cases(shift: str | None = None, status: str | None = None, staff: User = Depends(staff_only), db: Session = Depends(get_db)):
    """Chỉ đọc. Gán ca chờ được làm khi nhân viên đăng nhập (service.assign_pending_on_staff_login)."""
    q = select(Case)
    if shift:
        q = q.where(Case.shift == shift)
    if status:
        q = q.where(Case.status == status)
    rows = [c for c in db.execute(q).scalars() if shift_assign.staff_can_see(db, staff, c)]
    rows.sort(key=lambda c: (c.status == "done", LEVEL_ORDER.get(c.risk_level, 3), -c.risk_score, _aware(c.created_at)))
    return {"current_shift": shift_assign.shift_of()[0], "cases": [_summary(db, c) for c in rows]}


@router.get("/cases/{case_id}")
def case_detail(case_id: int, staff: User = Depends(staff_only), db: Session = Depends(get_db)):
    case = _get_case(db, staff, case_id)
    if case.status == "new":
        case.status = "in_progress"
        db.commit()
        audit.log_action(db, case.id, staff.id, "open", "Mở ca")
        audit.changed(case)
    txn = db.get(Transaction, case.txn_id)
    sender, victim = db.get(User, txn.receiver_id if txn.sender_id == case.user_id else txn.sender_id), db.get(User, case.user_id)
    evidence = [
        {"id": e.id, "type": e.type, "content": e.content_or_path if e.type in {"text", "return_mismatch"} else None,
         "ocr_text": e.ocr_text, "cnn_label": e.cnn_label}
        for e in db.execute(select(CaseEvidence).where(CaseEvidence.case_id == case.id)).scalars()
    ]
    actions = [
        {"staff": db.get(User, a.staff_id).name, "action": a.action, "note": a.note, "created_at": a.created_at.isoformat()}
        for a in db.execute(select(CaseAction).where(CaseAction.case_id == case.id).order_by(CaseAction.id)).scalars()
    ]
    explanation = json.loads(case.explanation_json or "{}")
    top_terms = risk.ml_models.logreg_top_terms() if risk.ml_models.models_available() else []
    return {
        **_summary(db, case),
        "transaction": {"id": txn.id, "amount": txn.amount, "note": txn.note, "created_at": txn.created_at.isoformat(),
                        "stranger_conditions": json.loads(txn.stranger_conditions or "{}"), "stranger_score": txn.stranger_score,
                        "anomaly_score": txn.anomaly_score},
        "sender": {"id": sender.id, "name": sender.name, "phone": sender.phone, "device_id": sender.device_id,
                   "flagged": sender.flagged, "created_at": sender.created_at.isoformat()},
        "victim": {"id": victim.id, "name": victim.name},
        "explanation": explanation,
        "model_top_terms": [{"term": t, "coef": round(c, 2)} for t, c in top_terms],
        "evidence": evidence,
        "phone": risk.lookup_phone(db, sender.phone),
        "actions": actions,
    }


@router.get("/cases/{case_id}/evidence/{evidence_id}/file")
def evidence_file(case_id: int, evidence_id: int, staff: User = Depends(staff_only), db: Session = Depends(get_db)):
    _get_case(db, staff, case_id)
    ev = db.get(CaseEvidence, evidence_id)
    if ev is None or ev.case_id != case_id or ev.type != "image":
        raise HTTPException(404, "Không tìm thấy bằng chứng")
    return FileResponse(ev.content_or_path)


@router.get("/phone/{phone}")
def phone(phone: str, staff: User = Depends(staff_only), db: Session = Depends(get_db)):
    if not phone.isdigit() or not 8 <= len(phone) <= 15:
        raise HTTPException(422, "Số điện thoại không hợp lệ")
    return risk.lookup_phone(db, phone)


@router.get("/cases/{case_id}/graph")
def case_graph(case_id: int, staff: User = Depends(staff_only), db: Session = Depends(get_db)):
    case = _get_case(db, staff, case_id)
    txn = db.get(Transaction, case.txn_id)
    return risk.case_graph(db, txn.receiver_id if txn.sender_id == case.user_id else txn.sender_id, case.user_id)


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(dangerous|low)$")
    message: str = Field(default="", max_length=1000)


DEFAULT_DANGEROUS_MSG = (
    "Nhân viên ScamShield đã kiểm tra: giao dịch này có dấu hiệu nguy hiểm. Vui lòng KHÔNG chuyển lại tiền cho bất kỳ tài khoản nào, "
    "giữ nguyên tin nhắn và ảnh chụp màn hình. Chúng tôi đã gắn cờ tài khoản liên quan và sẽ làm việc tiếp với phía chuyển tiền."
)


@router.post("/cases/{case_id}/decision")
def decide(case_id: int, body: DecisionIn, staff: User = Depends(staff_only), db: Session = Depends(get_db)):
    case = _get_case(db, staff, case_id)
    if case.status == "done":
        raise HTTPException(409, "Ca đã có kết luận")
    txn = db.get(Transaction, case.txn_id)
    case.decision, case.status = body.decision, "done"
    if body.decision == "dangerous":
        sender = db.get(User, txn.receiver_id if txn.sender_id == case.user_id else txn.sender_id)
        if txn.receiver_id == case.user_id:
            block_return(db, txn.id)
        sender.flagged, sender.flagged_at = True, datetime.now(timezone.utc)
        text = body.message.strip() or DEFAULT_DANGEROUS_MSG
        db.add(Message(from_id=staff.id, to_id=case.user_id, text=text))
        db.commit()
        notifications.notify(db, case.user_id, "decision_dangerous", "Nhân viên xác nhận có dấu hiệu nguy hiểm", text, case.id)
        audit.log_action(db, case.id, staff.id, "decision_dangerous", f"Gắn cờ tài khoản {sender.phone}. {body.message}")
    else:
        db.commit()
        notifications.notify(db, case.user_id, "decision_low", "Độ nguy hiểm thấp", body.message.strip(), case.id)
        audit.log_action(db, case.id, staff.id, "decision_low", body.message)
    audit.changed(case)
    return {"id": case.id, "status": case.status, "decision": case.decision}


class MessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


@router.post("/cases/{case_id}/message")
def send_message(case_id: int, body: MessageIn, staff: User = Depends(staff_only), db: Session = Depends(get_db)):
    case = _get_case(db, staff, case_id)
    db.add(Message(from_id=staff.id, to_id=case.user_id, text=body.text))
    if case.status == "new":
        case.status = "in_progress"
    db.commit()
    notifications.notify(db, case.user_id, "staff_message", "Tin nhắn từ nhân viên hỗ trợ", body.text, case.id)
    audit.log_action(db, case.id, staff.id, "message", body.text)
    audit.changed(case)
    return {"ok": True}


@router.get("/cases/{case_id}/export")
def export_case(case_id: int, format: str = "json", staff: User = Depends(staff_only), db: Session = Depends(get_db)):
    case = _get_case(db, staff, case_id)
    txn = db.get(Transaction, case.txn_id)
    sender = db.get(User, txn.receiver_id if txn.sender_id == case.user_id else txn.sender_id)
    txs = db.execute(
        select(Transaction).where(or_(Transaction.sender_id == sender.id, Transaction.receiver_id == sender.id)).order_by(Transaction.id)
    ).scalars().all()
    rows = [{"txn_id": t.id, "sender_phone": db.get(User, t.sender_id).phone, "receiver_phone": db.get(User, t.receiver_id).phone,
             "amount": t.amount, "note": t.note, "created_at": t.created_at.isoformat(), "case_id": case.id} for t in txs]
    audit.log_action(db, case.id, staff.id, "export", f"Xuất {len(rows)} giao dịch ({format})")
    if format == "csv":
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(rows[0].keys()) if rows else ["txn_id"])
        w.writeheader()
        w.writerows(rows)
        return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="case_{case.id}.csv"'})
    return {"case": _summary(db, case), "sender_phone": sender.phone, "transactions": rows}
