"""Domain event trong tiến trình (đồng bộ), để module giao tiếp mà không import ngược chiều.

Ví dụ: wallet phát `TRANSACTION_CREATED`; risk đăng ký để chấm điểm bất thường. wallet không cần biết risk tồn tại.
Handler chạy ngay trong cùng request (cùng phiên DB nếu payload có `db`). Lỗi ở một handler được ghi log,
không làm hỏng thao tác chính.
"""
import logging
from collections import defaultdict
from typing import Callable

log = logging.getLogger("events")

# Tên sự kiện (hợp đồng giữa các module)
TRANSACTION_CREATED = "wallet.transaction_created"  # payload: db, txn (đã flush, chưa commit)
USER_LOGGED_IN = "identity.user_logged_in"  # payload: db, user

_handlers: dict[str, list[Callable]] = defaultdict(list)


def subscribe(name: str) -> Callable[[Callable], Callable]:
    def deco(fn: Callable) -> Callable:
        if fn not in _handlers[name]:
            _handlers[name].append(fn)
        return fn

    return deco


def publish(name: str, **payload) -> None:
    for fn in list(_handlers[name]):
        try:
            fn(**payload)
        except Exception:  # noqa: BLE001
            log.exception("Handler %s cho sự kiện %s lỗi", fn.__qualname__, name)
