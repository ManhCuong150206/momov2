"""Module cases: ca cần xác minh, gán theo ca trực (nhân viên ít việc nhất), cổng nhân viên, nhật ký hành động.

API công khai: Case, CaseEvidence, Evidence, open_case_for, upsert_case, routers.
Nghe sự kiện: events.USER_LOGGED_IN (gán ca đang chờ khi nhân viên đăng nhập).
Đẩy realtime: case_changed (người dùng), queue_changed (nhân viên).
"""
from app.modules.cases.models import Case, CaseAction, CaseEvidence, StaffShift
from app.modules.cases.service import Evidence, open_case_for, upsert_case
from app.modules.cases.staff_api import router as staff_router
from app.modules.cases.user_api import router as user_router

routers = [user_router, staff_router]

__all__ = ["routers", "Case", "CaseAction", "CaseEvidence", "StaffShift", "Evidence", "open_case_for", "upsert_case"]
