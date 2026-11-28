import asyncio
import json

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.identity import User, current_user, current_user_sse
from app.modules.notifications import live
from app.modules.notifications.models import Notification
from app.modules.notifications.service import view
from app.shared.db import SessionLocal, get_db

router = APIRouter(prefix="/events", tags=["events"])
PING_SECONDS = 15


def _since(user_id: int, since: int) -> list[dict]:
    with SessionLocal() as s:
        rows = s.execute(select(Notification).where(Notification.user_id == user_id, Notification.id > since)
                         .order_by(Notification.id)).scalars().all()
        return [view(n) for n in rows]


def _sse(event: str, data: dict, event_id: int | None = None) -> str:
    head = f"id: {event_id}\n" if event_id else ""
    return f"{head}event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/poll")
def poll(since: int = 0, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Dự phòng khi SSE không dùng được (client chỉ gọi khi tab đang mở)."""
    return _since(user.id, since)


@router.get("/stream")
async def stream(request: Request, since: int = 0, user: User = Depends(current_user_sse)):
    """Một kết nối mỗi tab. Server chỉ gửi khi có sự kiện; 15 giây gửi một dòng ping để giữ kết nối."""
    user_id, role = user.id, user.role
    q = live.subscribe(user_id, role)  # đăng ký trước khi đọc DB để không lỡ sự kiện xảy ra giữa chừng

    async def gen():
        try:
            for n in await run_in_threadpool(_since, user_id, since):  # bù các thông báo lỡ khi mất kết nối
                yield _sse("notification", n, n["id"])
            yield _sse("ready", {})
            while not await request.is_disconnected():
                try:
                    event, data = await asyncio.wait_for(q.get(), timeout=PING_SECONDS)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                yield _sse(event, data, data.get("id") if event == "notification" else None)
        finally:
            live.unsubscribe(user_id, role, q)

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
