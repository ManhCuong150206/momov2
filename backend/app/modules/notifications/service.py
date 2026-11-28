from sqlalchemy.orm import Session

from app.modules.notifications import live
from app.modules.notifications.models import Notification


def view(n: Notification) -> dict:
    return {"id": n.id, "type": n.type, "title": n.title, "body": n.body, "case_id": n.case_id, "created_at": n.created_at.isoformat()}


def notify(db: Session, user_id: int, type_: str, title: str, body: str = "", case_id: int | None = None) -> Notification:
    """Lưu thông báo rồi đẩy ngay tới các kết nối SSE của người nhận."""
    n = Notification(user_id=user_id, type=type_, title=title, body=body, case_id=case_id)
    db.add(n)
    db.commit()
    live.push(user_id, "notification", view(n))
    return n
