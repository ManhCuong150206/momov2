"""Ngân sách gọi LLM theo ngày (giờ Việt Nam), lưu trong DB nên khởi động lại không mất bộ đếm.

Hết ngân sách: chatbot dùng bản trả lời mẫu, không gọi Bedrock nữa cho tới 00:00 hôm sau.
Điểm rủi ro không bị ảnh hưởng vì không phụ thuộc LLM.
"""
import logging
import threading

from sqlalchemy.exc import IntegrityError

from app.modules.assistant.models import LlmUsage
from app.shared import config
from app.shared.clock import local_now
from app.shared.db import SessionLocal

log = logging.getLogger("llm")
_lock = threading.Lock()
_warned_day = ""


def _cfg() -> dict:
    c = config.get_config().get("llm_budget", {})
    return {"max_calls_per_day": int(c.get("max_calls_per_day", 300)),
            "max_tokens_per_day": int(c.get("max_tokens_per_day", 300_000))}


def today() -> str:
    return local_now().date().isoformat()


def _row(s, day: str) -> LlmUsage:
    row = s.get(LlmUsage, day)
    if row is None:
        row = LlmUsage(day=day)
        s.add(row)
        try:
            s.flush()
        except IntegrityError:  # tiến trình khác vừa tạo
            s.rollback()
            row = s.get(LlmUsage, day)
    return row


def usage(day: str | None = None) -> dict:
    day = day or today()
    with SessionLocal() as s:
        row = s.get(LlmUsage, day)
        calls, tin, tout, img = (row.calls, row.input_tokens, row.output_tokens, row.image_calls) if row else (0, 0, 0, 0)
    cfg = _cfg()
    return {"day": day, "calls": calls, "image_calls": img, "input_tokens": tin, "output_tokens": tout,
            "tokens": tin + tout, **cfg, "exhausted": calls >= cfg["max_calls_per_day"] or tin + tout >= cfg["max_tokens_per_day"]}


def reserve(kind: str = "chat") -> bool:
    """Giữ chỗ một lượt gọi. False nếu đã hết ngân sách hôm nay (không gọi LLM)."""
    global _warned_day
    day, cfg = today(), _cfg()
    with _lock, SessionLocal() as s:
        row = _row(s, day)
        if row.calls >= cfg["max_calls_per_day"] or row.input_tokens + row.output_tokens >= cfg["max_tokens_per_day"]:
            if _warned_day != day:
                log.warning("Hết ngân sách LLM ngày %s (%d lượt, %d token). Chatbot dùng bản mẫu tới hết ngày.",
                            day, row.calls, row.input_tokens + row.output_tokens)
                _warned_day = day
            return False
        row.calls += 1
        if kind == "image":
            row.image_calls += 1
        s.commit()
    return True


def record_tokens(input_tokens: int, output_tokens: int) -> None:
    with _lock, SessionLocal() as s:
        row = _row(s, today())
        row.input_tokens += int(input_tokens or 0)
        row.output_tokens += int(output_tokens or 0)
        s.commit()
