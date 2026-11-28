"""Module demo: dữ liệu giả ban đầu, nút "Mô phỏng kịch bản lừa đảo" và "Đặt lại dữ liệu demo".

Phụ thuộc mọi module (chỉ dùng API công khai của chúng). Không module nào được phụ thuộc vào demo.
"""
from app.modules.demo import seed
from app.modules.demo.api import router
from app.modules.demo.dye import migrate_dye_runs

__all__ = ["router", "seed"]
