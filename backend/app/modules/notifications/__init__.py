"""Module notifications: thông báo trong app, tin nhắn, đẩy sự kiện thời gian thực (SSE, dự phòng polling).

API công khai: Notification, Message, notify, push, push_role, broadcast, bind_loop.
"""
from app.modules.notifications.live import bind_loop, broadcast, push, push_role
from app.modules.notifications.models import Message, Notification
from app.modules.notifications.service import notify

from app.modules.notifications.api import router  # noqa: E402  (api import identity; đặt sau để tránh vòng import)

__all__ = ["router", "Message", "Notification", "notify", "push", "push_role", "broadcast", "bind_loop"]
