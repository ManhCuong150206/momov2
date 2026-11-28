"""Gửi SMS: adapter GIẢ LẬP (không gửi thật). Thay bằng nhà cung cấp SMS/brandname khi tích hợp thật.

Bản giả lập ghi tin vào nhật ký máy chủ (che bớt số điện thoại) để kiểm thử luồng quên mật khẩu.
"""
import logging

from app.shared.security import mask_phone

log = logging.getLogger("sms")
outbox: list[dict] = []  # chỉ phục vụ test tự động; không có API nào đọc được danh sách này


class SimulatedSmsAdapter:
    def send(self, phone: str, text: str) -> None:
        outbox.append({"phone": phone, "text": text})
        del outbox[:-50]
        log.info("[SMS giả lập] tới %s: %s", mask_phone(phone), text)


adapter = SimulatedSmsAdapter()
