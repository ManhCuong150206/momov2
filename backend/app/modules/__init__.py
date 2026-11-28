"""Các module nghiệp vụ (modular monolith).

Quy tắc (kiểm tra tự động bởi tests/test_architecture.py):
- Module chỉ dùng module khác qua gói gốc `app.modules.<tên>` (API công khai trong __init__.py),
  không import file bên trong module khác.
- Phụ thuộc một chiều, không vòng: xem DEPENDENCIES.
- Giao tiếp ngược chiều (vd. wallet báo cho risk) dùng domain event trong `app.shared.events`.
- `app.shared` không import `app.modules`.
"""

# Module -> các module nó được phép dùng
DEPENDENCIES: dict[str, set[str]] = {
    "identity": set(),
    "notifications": {"identity"},
    "wallet": {"identity", "notifications"},
    "risk": {"identity", "wallet"},
    "cases": {"identity", "notifications", "wallet", "risk"},
    "assistant": {"identity", "wallet", "risk", "cases"},
    "demo": {"identity", "notifications", "wallet", "risk", "cases", "assistant"},
}

# Thứ tự nạp: phụ thuộc trước
ORDER = ["identity", "notifications", "wallet", "risk", "cases", "assistant", "demo"]
