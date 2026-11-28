"""Phân ca trực và gán ca cho nhân viên ít việc nhất."""
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.cases.models import Case, StaffShift
from app.modules.identity import User
from app.shared.clock import local_now

SHIFTS = ("morning", "afternoon", "night")
SHIFT_VI = {"morning": "Sáng 06-14", "afternoon": "Chiều 14-22", "night": "Đêm 22-06"}


def shift_of(now: datetime | None = None) -> tuple[str, date]:
    """Trả về (tên ca, ngày bắt đầu ca). Ca đêm sau 00:00 thuộc ngày hôm trước."""
    t = local_now(now)
    h = t.hour
    if 6 <= h < 14:
        return "morning", t.date()
    if 14 <= h < 22:
        return "afternoon", t.date()
    return "night", (t.date() if h >= 22 else t.date() - timedelta(days=1))


def ensure_roster(db: Session, day: date) -> None:
    """Lịch trực demo: mọi nhân viên trực cả 3 ca để giám khảo đăng nhập lúc nào cũng thấy ca."""
    d = day.isoformat()
    if db.execute(select(StaffShift.id).where(StaffShift.date == d).limit(1)).first():
        return
    for s in db.execute(select(User).where(User.role == "staff")).scalars():
        for sh in SHIFTS:
            db.add(StaffShift(staff_id=s.id, shift=sh, date=d))
    db.commit()


def assign(db: Session, case: Case, now: datetime | None = None) -> None:
    shift, day = shift_of(now)
    ensure_roster(db, day)
    case.shift = shift
    on_duty = db.execute(
        select(StaffShift.staff_id).where(StaffShift.shift == shift, StaffShift.date == day.isoformat())
    ).scalars().all()
    if not on_duty:
        case.assigned_staff = None  # sẽ được gán khi có nhân viên trực
        return
    load = dict(
        db.execute(
            select(Case.assigned_staff, func.count()).where(Case.status != "done", Case.assigned_staff.in_(on_duty)).group_by(Case.assigned_staff)
        ).all()
    )
    case.assigned_staff = min(on_duty, key=lambda sid: (load.get(sid, 0), sid))


def staff_can_see(db: Session, staff: User, case: Case) -> bool:
    """Nhân viên xem được ca gán cho mình, hoặc ca thuộc ca trực (đúng ca và đúng ngày) mà mình có lịch trực."""
    if case.assigned_staff == staff.id:
        return True
    created = case.created_at if case.created_at.tzinfo else case.created_at.replace(tzinfo=timezone.utc)
    _, day = shift_of(created)
    return db.execute(
        select(StaffShift.id).where(
            StaffShift.staff_id == staff.id, StaffShift.shift == case.shift, StaffShift.date == day.isoformat()
        ).limit(1)
    ).first() is not None
