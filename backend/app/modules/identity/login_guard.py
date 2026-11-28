"""Chống dò mật khẩu: sai quá số lần cho phép thì tạm khóa đăng nhập.

Khóa theo cặp (tên đăng nhập, IP), không khóa theo tên đăng nhập toàn cục: tài khoản dùng thử dùng chung,
khóa toàn cục thì một người nhập sai 5 lần sẽ khóa luôn giám khảo ở nơi khác (tấn công từ chối dịch vụ).
Thêm giới hạn theo IP trên mọi tên đăng nhập để chặn dò hàng loạt tài khoản.
Trạng thái trong bộ nhớ (một tiến trình uvicorn); khởi động lại thì mở khóa.
"""
import logging
import threading
import time
from collections import defaultdict, deque

from app.shared import config

log = logging.getLogger("security")
_lock = threading.Lock()
_fails: dict[str, deque] = defaultdict(deque)
_locked_until: dict[str, float] = {}


def settings() -> dict:
    c = config.get_config().get("security", {})
    return {"max_attempts": int(c.get("login_max_attempts", 5)),
            "lock_seconds": int(c.get("login_lock_minutes", 15)) * 60,
            "window_seconds": int(c.get("login_window_minutes", 15)) * 60,
            "ip_max_failures": int(c.get("login_ip_max_failures", 20))}


def _keys(username: str, ip: str) -> tuple[str, str]:
    return f"u:{username.strip().lower()}|{ip}", f"ip:{ip}"


def _prune(q: deque, now: float, window: float) -> None:
    while q and now - q[0] >= window:
        q.popleft()


def locked(username: str, ip: str, now: float | None = None) -> float:
    """Số giây còn bị khóa (0 nếu không bị khóa)."""
    now = time.monotonic() if now is None else now
    with _lock:
        return max(0.0, max(_locked_until.get(k, 0.0) for k in _keys(username, ip)) - now)


def fail(username: str, ip: str, now: float | None = None) -> tuple[int, float]:
    """Ghi một lần sai. Trả (số lần còn được thử, số giây bị khóa nếu vừa bị khóa)."""
    now = time.monotonic() if now is None else now
    s = settings()
    ukey, ipkey = _keys(username, ip)
    with _lock:
        for k in (ukey, ipkey):
            _prune(_fails[k], now, s["window_seconds"])
            _fails[k].append(now)
        if len(_fails[ipkey]) >= s["ip_max_failures"]:
            _locked_until[ipkey] = now + s["lock_seconds"]
            _fails[ipkey].clear()
            log.warning("Khóa đăng nhập theo IP %s: %d lần sai trong %d phút", ip, s["ip_max_failures"], s["window_seconds"] // 60)
            return 0, float(s["lock_seconds"])
        if len(_fails[ukey]) >= s["max_attempts"]:
            _locked_until[ukey] = now + s["lock_seconds"]
            _fails[ukey].clear()
            log.warning("Khóa đăng nhập '%s' từ IP %s sau %d lần sai", username, ip, s["max_attempts"])
            return 0, float(s["lock_seconds"])
        return s["max_attempts"] - len(_fails[ukey]), 0.0


def success(username: str, ip: str) -> None:
    ukey, _ = _keys(username, ip)
    with _lock:
        _fails.pop(ukey, None)
        _locked_until.pop(ukey, None)


def unlock_user(username: str) -> None:
    """Sau khi đặt lại mật khẩu thành công: mở khóa tên đăng nhập này ở mọi IP."""
    prefix = f"u:{username.strip().lower()}|"
    with _lock:
        for d in (_fails, _locked_until):
            for k in [k for k in d if k.startswith(prefix)]:
                d.pop(k, None)


def reset() -> None:
    with _lock:
        _fails.clear()
        _locked_until.clear()
