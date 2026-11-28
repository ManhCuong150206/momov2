import jwt
from fastapi import Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.shared.db import get_db
from app.modules.identity.models import User
from app.shared.security import decode_token

bearer = HTTPBearer(auto_error=False)


def _user_from_token(token: str, db: Session) -> User:
    try:
        payload = decode_token(token)
    except jwt.PyJWTError:
        raise HTTPException(401, "Phiên đăng nhập không hợp lệ hoặc đã hết hạn")
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(401, "Tài khoản không tồn tại")
    return user


def current_user(
    cred: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if cred is None:
        raise HTTPException(401, "Chưa đăng nhập")
    return _user_from_token(cred.credentials, db)


def current_user_sse(
    cred: HTTPAuthorizationCredentials | None = Depends(bearer),
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> User:
    """EventSource của trình duyệt không gửi được header, nên cho phép token ở query (chỉ dùng cho SSE)."""
    raw = cred.credentials if cred else token
    if not raw:
        raise HTTPException(401, "Chưa đăng nhập")
    return _user_from_token(raw, db)


def require_role(role: str):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role != role:
            raise HTTPException(403, "Không có quyền truy cập")
        return user

    return dep
