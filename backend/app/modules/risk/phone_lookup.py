"""Tra cứu SĐT: danh sách đen nội bộ + adapter GIẢ LẬP nhà mạng/cơ quan chức năng (không kết nối dịch vụ thật)."""
import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.risk.models import PhoneBlacklist

CARRIER_PREFIX = {
    "Viettel": ("086", "096", "097", "098", "032", "033", "034", "035", "036", "037", "038", "039"),
    "MobiFone": ("089", "090", "093", "070", "076", "077", "078", "079"),
    "Vinaphone": ("088", "091", "094", "081", "082", "083", "084", "085"),
}
# Dữ liệu giả cho kịch bản demo
SIMULATED_REPORTS = {
    "0987000111": {"reports": 14, "agency_flag": True, "note": "Nhiều phản ánh chuyển nhầm, đòi tiền (giả lập)"},
    "0987000222": {"reports": 9, "agency_flag": True, "note": "Liên quan nhóm thiết bị chung (giả lập)"},
}


class CarrierAdapter:
    """Giao diện adapter. Thay bằng dịch vụ thật khi có tích hợp."""

    def lookup(self, phone: str) -> dict:
        carrier = next((c for c, ps in CARRIER_PREFIX.items() if phone.startswith(ps)), "Không xác định")
        h = int(hashlib.sha256(phone.encode()).hexdigest(), 16)
        sim = SIMULATED_REPORTS.get(phone, {})
        return {
            "carrier": carrier,
            "registered_days": 3 + h % 1500 if not sim else 2 + h % 20,
            "reports": sim.get("reports", h % 2),
            "agency_flag": sim.get("agency_flag", False),
            "note": sim.get("note", ""),
            "simulated": True,
        }


def lookup(db: Session, phone: str, adapter: CarrierAdapter | None = None) -> dict:
    adapter = adapter or CarrierAdapter()
    bl = db.execute(select(PhoneBlacklist).where(PhoneBlacklist.phone == phone)).scalar_one_or_none()
    carrier = adapter.lookup(phone)
    risk = 1.0 if bl else (0.7 if carrier["agency_flag"] else min(carrier["reports"] / 20, 0.3))
    return {
        "phone": phone,
        "blacklisted": bl is not None,
        "blacklist": {"source": bl.source, "reason": bl.reason, "added_at": bl.added_at.isoformat()} if bl else None,
        "carrier": carrier,
        "risk": risk,
    }
