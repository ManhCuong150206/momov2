"""Hub đẩy sự kiện thời gian thực (SSE) trong bộ nhớ: chỉ gửi khi có sự kiện, không quét DB định kỳ.

Gọi được từ cả handler đồng bộ (threadpool) lẫn async: chuyển việc về event loop bằng call_soon_threadsafe.
Phạm vi: một tiến trình uvicorn (cách triển khai hiện tại). Nhiều tiến trình thì cần Redis pub/sub.
"""
import asyncio
import logging
from collections import defaultdict

log = logging.getLogger("live")
QUEUE_MAX = 100
_loop: asyncio.AbstractEventLoop | None = None
_by_user: dict[int, set[asyncio.Queue]] = defaultdict(set)
_by_role: dict[str, set[asyncio.Queue]] = defaultdict(set)


def bind_loop(loop: asyncio.AbstractEventLoop) -> None:
    global _loop
    _loop = loop


def subscribe(user_id: int, role: str) -> asyncio.Queue:
    """Gọi trong event loop (endpoint async)."""
    global _loop
    if _loop is None:
        _loop = asyncio.get_running_loop()
    q: asyncio.Queue = asyncio.Queue(maxsize=QUEUE_MAX)
    _by_user[user_id].add(q)
    _by_role[role].add(q)
    return q


def unsubscribe(user_id: int, role: str, q: asyncio.Queue) -> None:
    _by_user[user_id].discard(q)
    _by_role[role].discard(q)


def connections() -> int:
    return sum(len(s) for s in _by_user.values())


def _deliver(queues: list[asyncio.Queue], event: str, data: dict) -> None:
    for q in queues:
        try:
            q.put_nowait((event, data))
        except asyncio.QueueFull:  # client chậm: bỏ sự kiện, client sẽ đồng bộ lại khi kết nối lại
            log.warning("Hàng đợi SSE đầy, bỏ sự kiện %s", event)


def _send(queues: set[asyncio.Queue], event: str, data: dict) -> None:
    if _loop is None or not queues:
        return
    snapshot = list(queues)
    try:
        running = asyncio.get_running_loop()
    except RuntimeError:
        running = None
    if running is _loop:
        _deliver(snapshot, event, data)
    else:
        _loop.call_soon_threadsafe(_deliver, snapshot, event, data)


def push(user_id: int, event: str, data: dict | None = None) -> None:
    _send(_by_user.get(user_id, set()), event, data or {})


def push_role(role: str, event: str, data: dict | None = None) -> None:
    _send(_by_role.get(role, set()), event, data or {})


def broadcast(event: str, data: dict | None = None) -> None:
    _send({q for qs in _by_user.values() for q in qs}, event, data or {})
