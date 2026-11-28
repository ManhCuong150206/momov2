"""Đặc trưng dùng chung cho huấn luyện (ml/) và suy luận (backend/)."""
import math
import re
import unicodedata

TXN_FEATURES = [
    "first_time", "not_friend", "not_in_contacts", "new_account", "no_prior_contact",
    "log_amount", "account_age_days", "txn_freq_24h", "urgency",
]
CONDITION_KEYS = TXN_FEATURES[:5]

URGENT_WORDS = [
    "gap", "ngay", "lap tuc", "nhanh", "khan", "han chot", "truoc", "hom nay", "canh sat", "cong an",
    "bao", "to cao", "kien", "lai", "phat", "den", "doi no", "hau qua", "lam to", "tra lai",
    "gui lai", "hoan lai", "chuyen lai", "chuyen nham", "nham", "vay", "no ",
]


def strip_diacritics(s: str) -> str:
    s = s.replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def normalize_text(s: str) -> str:
    t = strip_diacritics(s or "").lower()
    t = re.sub(r"\d{8,}", " sotaikhoan ", t)  # số tài khoản/điện thoại
    t = re.sub(r"\d+", " so ", t)
    return re.sub(r"\s+", " ", t).strip()


def urgency_score(text: str) -> float:
    """Độ gấp gáp 0-1: số cụm từ gấp gáp/đe dọa xuất hiện, bão hòa ở 5."""
    t = normalize_text(text)
    hits = sum(1 for w in URGENT_WORDS if w in t)
    hits += min(t.count("!"), 3) * 0.5
    return min(hits, 5) / 5


def txn_vector(conditions: dict, amount: float, age_days: float, freq_24h: float, text: str) -> list[float]:
    row = [float(conditions.get(k, 0)) for k in CONDITION_KEYS]
    row += [math.log1p(max(amount, 0)), float(age_days), float(freq_24h), urgency_score(text)]
    return row


def level_from_score(score: float, low_max: float = 35, high_min: float = 65) -> str:
    if score > high_min:
        return "high"
    if score >= low_max:
        return "medium"
    return "low"

