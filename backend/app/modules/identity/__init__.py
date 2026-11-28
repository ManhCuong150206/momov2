"""Module identity: tài khoản, đăng nhập (khóa khi sai nhiều lần), quên mật khẩu, phân quyền.

API công khai cho module khác: User, current_user, current_user_sse, require_role, PROTECTED_USERNAMES.
Phát sự kiện: events.USER_LOGGED_IN.
"""
from app.modules.identity.api import PROTECTED_USERNAMES
from app.modules.identity.api import router
from app.modules.identity.deps import current_user, current_user_sse, require_role
from app.modules.identity.models import PasswordReset, User

__all__ = ["router", "User", "PasswordReset", "current_user", "current_user_sse", "require_role", "PROTECTED_USERNAMES"]
