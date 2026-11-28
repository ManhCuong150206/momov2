"""Giới hạn tần suất (cửa sổ trượt, trong bộ nhớ).

Đủ cho một tiến trình uvicorn trên một EC2 (cách triển khai hiện tại). Nhiều tiến trình hoặc nhiều máy
thì cần kho dùng chung (Redis). Mục đích: tài khoản dùng thử dùng chung trên URL công khai không bị lạm dụng
để tiêu hết credit Bedrock hoặc làm đầy cơ sở dữ liệu.
"""
import threading
import time
from collections import defaultdict, deque

from app.shared import config

WINDOW = 60.0
_lock = threading.Lock()
_hits: dict[str, deque] = defaultdict(deque)


def _limits() -> tuple[int, int]:
    cfg = config.get_config().get("assistant", {})
    return int(cfg.get("rate_per_user_per_min", 20)), int(cfg.get("rate_global_per_min", 60))


def _prune(q: deque, now: float, window: float) -> None:
    while q and now - q[0] >= window:
        q.popleft()


def hit(keys: list[tuple[str, int]], window: float = WINDOW, now: float | None = None) -> float:
    """Ghi một lượt cho mọi khóa (khóa, giới hạn). Trả 0 nếu được phép, hoặc số giây cần chờ.
    Lượt bị từ chối không được tính, nên người dùng chờ đủ là gọi lại được."""
    now = time.monotonic() if now is None else now
    with _lock:
        qs = []
        for key, limit in keys:
            q = _hits[key]
            _prune(q, now, window)
            if len(q) >= limit:
                return max(1.0, window - (now - q[0]))
            qs.append(q)
        for q in qs:
            q.append(now)
        return 0.0


def check(user_id: int, now: float | None = None) -> float:
    """Chatbot: giới hạn theo tài khoản và toàn hệ thống mỗi phút."""
    per_user, global_ = _limits()
    return hit([(f"chat:u:{user_id}", per_user), ("chat:global", global_)], now=now)


def reset() -> None:
    with _lock:
        _hits.clear()
