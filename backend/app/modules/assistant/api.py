import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules import cases, risk, wallet
from app.modules.assistant import knowledge, llm_budget, llm_client, service
from app.modules.assistant.models import ChatLog, Consent
from app.modules.identity import User, require_role
from app.modules.wallet import Transaction
from app.shared import config, rate_limit
from app.shared.db import SessionLocal, get_db
from app.shared.security import mask_phone

router = APIRouter(prefix="/assistant", tags=["assistant"])
user_only = require_role("user")
ALLOWED_FORMATS = {"PNG": ".png", "JPEG": ".jpg"}


def sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _txn_for(db: Session, user: User, txn_id: int | None) -> Transaction:
    if txn_id is None:
        txn = db.execute(
            select(Transaction).where(Transaction.receiver_id == user.id).order_by(Transaction.id.desc()).limit(1)
        ).scalar_one_or_none()
    else:
        txn = db.get(Transaction, txn_id)
    if txn is None or txn.receiver_id != user.id:  # chỉ giao dịch đến của chính người dùng
        raise HTTPException(404, "Không tìm thấy giao dịch")
    return txn


async def _save_image(user: User, image: UploadFile) -> str:
    cfg = config.get_config()["app"]
    data = await image.read(cfg["upload_max_bytes"] + 1)
    if len(data) > cfg["upload_max_bytes"]:
        raise HTTPException(413, "Ảnh quá lớn (tối đa 5 MB)")
    if image.content_type not in cfg["upload_allowed_types"]:
        raise HTTPException(415, "Chỉ nhận ảnh PNG hoặc JPEG")
    import io

    try:
        probe = Image.open(io.BytesIO(data))
        fmt = probe.format
        probe.verify()
    except (UnidentifiedImageError, OSError):
        raise HTTPException(415, "Tệp không phải ảnh hợp lệ")
    if fmt not in ALLOWED_FORMATS:
        raise HTTPException(415, "Chỉ nhận ảnh PNG hoặc JPEG")
    folder = config.UPLOAD_DIR / str(user.id)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{uuid.uuid4().hex}{ALLOWED_FORMATS[fmt]}"  # tên do hệ thống tạo, không dùng tên người dùng gửi
    path.write_bytes(data)
    return str(path)


def _analyze_image(path: str) -> dict:
    out = {"path": path, "ocr_text": "", "ocr_confidence": 0.0, "ocr_engine": "none", "cnn_label": "", "cnn_confidence": 0.0}
    res = risk.ocr.read_image(path)
    out.update(ocr_text=res["text"], ocr_confidence=res["confidence"], ocr_engine=res["engine"])
    if res["confidence"] < risk.ocr.MIN_CONFIDENCE or not res["text"]:
        llm_text = llm_client.read_image_text(path)  # dự phòng khi OCR kém
        if llm_text:
            out.update(ocr_text=llm_text, ocr_engine="llm")
    try:
        label, conf = risk.ml_models.cnn_predict(path)
        out.update(cnn_label=label, cnn_confidence=conf)
    except Exception:  # noqa: BLE001  (thiếu mô hình CNN không được làm hỏng luồng chat)
        pass
    return out


def _has_image_consent(db: Session, user_id: int) -> bool:
    last = db.execute(
        select(Consent).where(Consent.user_id == user_id, Consent.scope == "image").order_by(Consent.id.desc()).limit(1)
    ).scalar_one_or_none()
    return bool(last and last.granted)


class ConsentIn(BaseModel):
    granted: bool = True


@router.post("/consent")
def give_consent(body: ConsentIn, user: User = Depends(user_only), db: Session = Depends(get_db)):
    """Ghi nhận (hoặc rút lại) đồng ý cho hệ thống xử lý ảnh chụp màn hình. Lưu cả lịch sử để kiểm tra."""
    db.add(Consent(user_id=user.id, scope="image", granted=body.granted))
    db.commit()
    return {"scope": "image", "granted": body.granted}


@router.get("/consent")
def get_consent(user: User = Depends(user_only), db: Session = Depends(get_db)):
    return {"scope": "image", "granted": _has_image_consent(db, user.id)}


@router.post("/chat")
async def chat(
    message: str = Form(default="", max_length=4000),
    txn_id: int | None = Form(default=None),
    consent: bool = Form(default=False),
    image: UploadFile | None = File(default=None),
    user: User = Depends(user_only),
    db: Session = Depends(get_db),
):
    txn = _txn_for(db, user, txn_id)
    wait = rate_limit.check(user.id)
    if wait:
        raise HTTPException(429, f"Bạn gửi quá nhanh. Vui lòng thử lại sau {int(wait) + 1} giây.",
                            headers={"Retry-After": str(int(wait) + 1)})
    meta: dict = {}
    if image is not None and image.filename:
        if not (consent or _has_image_consent(db, user.id)):
            raise HTTPException(400, "Cần đồng ý trước khi gửi ảnh để hệ thống xử lý")
        if consent and not _has_image_consent(db, user.id):
            db.add(Consent(user_id=user.id, scope="image", granted=True))  # lưu lại đồng ý gửi kèm form
        path = await _save_image(user, image)
        meta = _analyze_image(path)
    if not message.strip() and not meta:
        raise HTTPException(400, "Vui lòng nhập tin nhắn hoặc chọn ảnh")

    db.add(ChatLog(user_id=user.id, txn_id=txn.id, role="user", content=message,
                   meta_json=json.dumps(meta, ensure_ascii=False)))
    db.commit()

    ci, lookup = service.build_input(db, txn)
    result = risk.score(ci)
    case = cases.open_case_for(db, user.id, txn.id)
    if result.level == "high" or case is not None:
        case = service.escalate(db, user, txn, result)  # ca Cao tự tạo; ca đã có thì cập nhật
    rd = risk.result_dict(result)
    history = [{"role": l.role, "content": l.content} for l in db.execute(
        select(ChatLog).where(ChatLog.user_id == user.id, ChatLog.txn_id == txn.id).order_by(ChatLog.id)
    ).scalars()][:-1]
    ctx = {"conditions": ci.stranger_conditions, "amount": ci.amount, "note": ci.note, "image_labels": ci.image_labels}
    user_text = " ".join([message, *ci.ocr_texts])
    user_id, txn_pk = user.id, txn.id
    case_id = case.id if case else None
    image_info = {k: meta.get(k) for k in ("ocr_text", "ocr_confidence", "ocr_engine", "cnn_label", "cnn_confidence")} if meta else None
    # Truy xuất kiến thức SAU khi đã có điểm: tài liệu chỉ phục vụ lời giải thích, không đổi điểm
    snippets = knowledge.search(" ".join([user_text, ci.note]), k=3, stranger=sum(ci.stranger_conditions.values()) >= 3)
    sources = knowledge.sources_view(snippets)

    def gen():
        yield sse("risk", {**rd, "case_id": case_id, "auto_case": bool(case_id and result.level == "high"), "image": image_info,
                           "sources": sources})
        parts = []
        for piece in llm_client.stream_reply(rd, ctx, history, user_text, snippets):
            parts.append(piece)
            yield sse("token", piece)
        with SessionLocal() as s:
            s.add(ChatLog(user_id=user_id, txn_id=txn_pk, case_id=case_id, role="assistant", content="".join(parts)))
            s.commit()
        yield sse("done", {})

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/history")
def history(txn_id: int, user: User = Depends(user_only), db: Session = Depends(get_db)):
    _txn_for(db, user, txn_id)
    rows = db.execute(select(ChatLog).where(ChatLog.user_id == user.id, ChatLog.txn_id == txn_id).order_by(ChatLog.id)).scalars()
    return [{"role": r.role, "content": r.content, "created_at": r.created_at.isoformat()} for r in rows]


# Người dùng bấm "Gửi cho nhân viên kiểm tra": trợ lý chấm lại và chuyển ca kèm bằng chứng hội thoại
escalation_router = APIRouter(tags=["cases"])


class ReturnAttemptIn(BaseModel):
    to_phone: str = Field(min_length=1, max_length=20)
    amount: int = Field(gt=0, le=1_000_000_000)


class CaseIn(BaseModel):
    txn_id: int
    return_attempt: ReturnAttemptIn | None = None


@escalation_router.post("/cases", status_code=201)
def create_case(body: CaseIn, user: User = Depends(user_only), db: Session = Depends(get_db)):
    """Chỉ cho giao dịch đến của chính người dùng."""
    txn = db.get(Transaction, body.txn_id)
    if txn is None or txn.receiver_id != user.id:
        raise HTTPException(404, "Không tìm thấy giao dịch")
    evidence = None
    if attempt := body.return_attempt:
        recipient = wallet.find_recipient(db, attempt.to_phone)
        if recipient is None:
            raise HTTPException(404, "Không tìm thấy người nhận")
        check = wallet.compare_return(db, user, txn.id, recipient)
        if recipient.id == user.id or not check["recipient_mismatch"]:
            raise HTTPException(400, "Không có chênh lệch người nhận cần báo trong lần kiểm tra này")
        amount = f"{attempt.amount:,}".replace(",", ".")
        evidence = cases.Evidence(
            "return_mismatch",
            f"Khoản tiền đến từ {check['sender_name']} ({check['sender_phone']}). "
            f"Người dùng dự định chuyển {amount}đ cho {recipient.name} ({mask_phone(recipient.phone)}). "
            "Hệ thống không cho xác nhận chuyển trả theo giao dịch này.",
        )
    ci, _ = service.build_input(db, txn)
    case = service.escalate(db, user, txn, risk.score(ci), return_check=evidence)
    return {"id": case.id, "status": case.status, "risk_level": case.risk_level, "shift": case.shift}


@escalation_router.get("/staff/llm-usage")
def llm_usage(staff: User = Depends(require_role("staff"))):
    """Mức dùng LLM hôm nay so với ngân sách ngày (theo dõi chi phí Bedrock)."""
    return llm_budget.usage()
