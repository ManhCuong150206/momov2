import hmac
import hashlib
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.identity import login_guard, sms
from app.modules.identity.models import PasswordReset, User
from app.shared import config, events, rate_limit
from app.shared.db import get_db
from app.shared.security import create_token, hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])
log = logging.getLogger("security")
# Băm giả để thời gian phản hồi như nhau khi tên đăng nhập không tồn tại (không lộ tài khoản nào có thật)
_DUMMY_HASH = hash_password(secrets.token_hex(8))
RESET_TTL = timedelta(minutes=10)
# Tài khoản dùng chung cho giám khảo: không cho đặt lại mật khẩu (một người đổi sẽ làm hỏng demo của người khác)
PROTECTED_USERNAMES = {"user_demo", "friend_demo", "scammer_demo", "scammer_demo_2", "staff_demo_1", "staff_demo_2"}
RESET_MAX_TRIES = 5
GENERIC_FORGOT = ("Nếu tên đăng nhập và số điện thoại khớp với một tài khoản, mã xác nhận 6 số đã được gửi qua SMS "
                  "tới số đó. Mã có hiệu lực 10 phút.")


def client_ip(request: Request) -> str:
    # Sau Caddy, uvicorn đọc X-Forwarded-For nhờ FORWARDED_ALLOW_IPS (deploy/docker-compose.https.yml)
    return request.client.host if request.client else "unknown"


def _minutes(seconds: float) -> int:
    return max(1, int(seconds // 60) + (1 if seconds % 60 else 0))


def _lock_message(seconds: float) -> str:
    return (f"Bạn đã nhập sai {login_guard.settings()['max_attempts']} lần. Đăng nhập trên thiết bị này tạm khóa "
            f"{_minutes(seconds)} phút. Vui lòng thử lại sau hoặc dùng \"Quên mật khẩu\" để đặt lại mật khẩu.")


def _locked_error(seconds: float) -> HTTPException:
    return HTTPException(429, _lock_message(seconds), headers={"Retry-After": str(int(seconds) + 1)})


class LoginIn(BaseModel):
    username: str = Field(max_length=50)
    password: str = Field(max_length=200)


@router.post("/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    wait = login_guard.locked(body.username, ip)
    if wait:  # đang khóa: từ chối cả mật khẩu đúng, để không dò tiếp được
        raise _locked_error(wait)
    user = db.execute(select(User).where(User.username == body.username)).scalar_one_or_none()
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH) and user is not None
    if not ok:
        remaining, lock = login_guard.fail(body.username, ip)
        if lock:
            raise _locked_error(lock)
        msg = "Sai tên đăng nhập hoặc mật khẩu."  # cùng một thông báo cho sai tên hoặc sai mật khẩu
        if remaining <= 3:
            msg += f" Còn {remaining} lần thử trước khi bị tạm khóa {_minutes(login_guard.settings()['lock_seconds'])} phút."
        raise HTTPException(401, msg)
    login_guard.success(body.username, ip)
    events.publish(events.USER_LOGGED_IN, db=db, user=user)
    return {
        "access_token": create_token(user.id, user.role),
        "token_type": "bearer",
        "role": user.role,
        "name": user.name,
    }


def _code_hash(user_id: int, code: str) -> str:
    return hmac.new(config.SECRET_KEY.encode(), f"{user_id}:{code}".encode(), hashlib.sha256).hexdigest()


def _is_demo(username: str) -> bool:
    return username in PROTECTED_USERNAMES or username.startswith("scam_sim_")


class ForgotIn(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    phone: str = Field(min_length=8, max_length=15)


@router.post("/forgot-password")
def forgot_password(body: ForgotIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    wait = rate_limit.hit([(f"forgot:ip:{ip}", 5), (f"forgot:u:{body.username.lower()}", 3)], window=900)
    if wait:
        raise HTTPException(429, f"Bạn yêu cầu quá nhiều lần. Vui lòng thử lại sau {_minutes(wait)} phút.",
                            headers={"Retry-After": str(int(wait) + 1)})
    if _is_demo(body.username):
        # Tài khoản dùng chung cho giám khảo: không cho đổi mật khẩu, nếu không một người có thể khóa những người còn lại
        return {"ok": True, "demo": True,
                "message": "Tài khoản dùng thử dùng chung nên không đặt lại mật khẩu được. Mật khẩu chung có trong hướng dẫn "
                           "dùng thử. Nếu bị tạm khóa do nhập sai, vui lòng chờ hết thời gian khóa."}
    user = db.execute(select(User).where(User.username == body.username)).scalar_one_or_none()
    phone = re.sub(r"\D", "", body.phone)
    if user is not None and user.phone == phone:
        db.execute(update(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.used.is_(False)).values(used=True))
        code = f"{secrets.randbelow(10**6):06d}"
        db.add(PasswordReset(user_id=user.id, code_hash=_code_hash(user.id, code),
                             expires_at=datetime.now(timezone.utc) + RESET_TTL))
        db.commit()
        sms.adapter.send(user.phone, f"ScamShield: ma dat lai mat khau cua ban la {code}, hieu luc 10 phut. "
                                     "KHONG chia se ma nay cho bat ky ai, ke ca nhan vien.")
        log.info("Yêu cầu đặt lại mật khẩu cho user_id=%s từ IP %s", user.id, ip)
    return {"ok": True, "demo": False, "message": GENERIC_FORGOT}


class ResetIn(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    code: str = Field(pattern=r"^\d{6}$")
    new_password: str = Field(min_length=8, max_length=128)


@router.post("/reset-password")
def reset_password(body: ResetIn, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    if rate_limit.hit([(f"reset:ip:{ip}", 10)], window=900):
        raise HTTPException(429, "Bạn thử quá nhiều lần. Vui lòng thử lại sau ít phút.")
    if not (re.search(r"[A-Za-z]", body.new_password) and re.search(r"\d", body.new_password)):
        raise HTTPException(422, "Mật khẩu mới cần ít nhất 8 ký tự, có cả chữ và số.")
    bad = HTTPException(400, "Mã xác nhận không đúng hoặc đã hết hạn. Vui lòng yêu cầu mã mới.")
    if _is_demo(body.username):
        raise bad
    user = db.execute(select(User).where(User.username == body.username)).scalar_one_or_none()
    if user is None:
        raise bad
    pr = db.execute(select(PasswordReset).where(PasswordReset.user_id == user.id, PasswordReset.used.is_(False))
                    .order_by(PasswordReset.id.desc()).limit(1)).scalar_one_or_none()
    now = datetime.now(timezone.utc)
    if pr is None:
        raise bad
    exp = pr.expires_at if pr.expires_at.tzinfo else pr.expires_at.replace(tzinfo=timezone.utc)  # SQLite bỏ múi giờ
    if exp < now or pr.attempts >= RESET_MAX_TRIES:
        raise bad
    if not hmac.compare_digest(pr.code_hash, _code_hash(user.id, body.code)):
        pr.attempts += 1
        if pr.attempts >= RESET_MAX_TRIES:
            pr.used = True  # sai 5 lần: hủy mã
        db.commit()
        raise bad
    if verify_password(body.new_password, user.password_hash):
        raise HTTPException(422, "Mật khẩu mới phải khác mật khẩu cũ.")
    user.password_hash = hash_password(body.new_password)
    pr.used = True
    db.commit()
    login_guard.unlock_user(user.username)
    log.info("Đặt lại mật khẩu thành công cho user_id=%s từ IP %s", user.id, ip)
    return {"ok": True, "message": "Đã đặt lại mật khẩu. Vui lòng đăng nhập bằng mật khẩu mới."}
