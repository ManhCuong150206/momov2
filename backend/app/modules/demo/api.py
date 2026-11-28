import os
import secrets
import shutil
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules import notifications, wallet
from app.modules.demo import seed as seed_mod
from app.modules.demo.dye import router as dye_router
from app.modules.identity import User, current_user
from app.shared import config, rate_limit
from app.shared.db import SessionLocal, get_db
from app.shared.security import hash_password

router = APIRouter(prefix="/demo", tags=["demo"])
router.include_router(dye_router)

SCAM_NOTES = [
    "Chuyển nhầm, gửi lại giúp mình vào ví 0987000222.",
    "Anh ơi em chuyển nhầm. Gửi lại giúp em vào ví 0987000222, nếu không em báo công an.",
]


def _reset_enabled() -> bool:
    return os.environ.get("DEMO_ENABLE_RESET") == "1"


@router.get("/capabilities")
def capabilities(user: User = Depends(current_user)):
    return {"reset_enabled": _reset_enabled()}


@router.post("/simulate")
def simulate(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Tạo giao dịch "chuyển nhầm" từ một tài khoản mới tạo, dùng thiết bị chung với nhóm đồng bọn demo."""
    if user.role != "user":
        return {"error": "Chỉ tài khoản người dùng mới nhận giao dịch mô phỏng"}
    # Mỗi lần bấm tạo thêm một tài khoản: giới hạn để URL công khai không bị làm đầy cơ sở dữ liệu
    wait = rate_limit.hit([(f"sim:u:{user.id}", 10), ("sim:global", 60)])
    if wait:
        raise HTTPException(429, f"Bạn mô phỏng quá nhiều lần. Vui lòng thử lại sau {int(wait) + 1} giây.",
                            headers={"Retry-After": str(int(wait) + 1)})
    n = db.execute(select(func.count()).select_from(User).where(User.username.like("scam_sim_%"))).scalar() + 1
    ring = db.execute(select(User).where(User.username == "scammer_demo")).scalar_one_or_none()
    sender = User(
        username=f"scam_sim_{n}", phone=f"0987{700000 + n:06d}", name=f"Tài khoản lạ {n}", role="user",
        password_hash=hash_password(secrets.token_hex(8)), balance=30_000_000,
        device_id=ring.device_id if ring else "dev-scam",
        created_at=datetime.now(timezone.utc) - timedelta(days=2),
    )
    db.add(sender)
    db.flush()
    txn, r = wallet.create_transaction(db, sender, user, 3_000_000, SCAM_NOTES[n % len(SCAM_NOTES)])
    return {"txn_id": txn.id, "stranger_score": r.score, "alert": r.is_stranger}


@router.post("/reset")
def reset(user: User = Depends(current_user)):
    """Đưa dữ liệu demo về trạng thái ban đầu. Ảnh tải lên cũng bị xóa. Mọi tab đang mở được báo để tải lại."""
    if not _reset_enabled():
        raise HTTPException(403, "Bản demo này đã tắt chức năng đặt lại dữ liệu.")
    seed_mod.reset_schema()
    with SessionLocal() as db:
        seed_mod.seed(db)
    if config.UPLOAD_DIR.exists():
        shutil.rmtree(config.UPLOAD_DIR, ignore_errors=True)
    notifications.broadcast("reset", {})
    return {"ok": True}
