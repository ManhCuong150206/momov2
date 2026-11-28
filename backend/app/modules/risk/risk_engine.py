"""Gộp các mô hình thành điểm rủi ro tổng. LLM không tham gia: điểm tính xong trước khi gọi LLM."""
from dataclasses import dataclass, field

from app.modules.risk import ml_models
from app.shared import config
from ml.features import level_from_score

CNN_RISK = {"threat": 1.0, "wrong": 0.85, "fake_receipt": 0.7, "normal": 0.0}
LABEL_VI = {
    "threat": "tin đe dọa/đòi nợ", "wrong": 'tin "chuyển nhầm"', "fake_receipt": "biên lai nghi giả", "normal": "ảnh bình thường",
}
FACTOR_VI = {
    "logreg": "Nội dung tin nhắn giống kịch bản lừa đảo",
    "linear": "Điểm rủi ro từ hành vi giao dịch",
    "cnn": "Loại ảnh chụp màn hình",
    "anomaly": "Giao dịch bất thường",
    "phone": "Tra cứu số điện thoại",
}


@dataclass
class CaseInput:
    transaction_id: int
    sender_phone: str
    amount: int
    note: str = ""
    stranger_conditions: dict[str, int] = field(default_factory=dict)
    user_messages: list[str] = field(default_factory=list)
    ocr_texts: list[str] = field(default_factory=list)
    image_labels: list[str] = field(default_factory=list)  # nhãn CNN của từng ảnh
    sender_age_days: float = 365.0
    txn_freq_24h: float = 1.0
    phone_risk: float = 0.0  # 0-1 từ phone_lookup
    phone_blacklisted: bool = False

    @property
    def text(self) -> str:
        return " ".join([self.note, *self.user_messages, *self.ocr_texts]).strip()


@dataclass
class RiskResult:
    score: float  # 0-100
    level: str  # low | medium | high
    contributions: list[dict] = field(default_factory=list)
    overrides: list[str] = field(default_factory=list)
    matched_terms: list[str] = field(default_factory=list)


def result_dict(r: RiskResult) -> dict:
    return {"score": r.score, "level": r.level, "contributions": r.contributions,
            "overrides": r.overrides, "matched_terms": r.matched_terms}


def score(ci: CaseInput) -> RiskResult:
    cfg = config.get_config()["risk"]
    w, th = cfg["weights"], cfg["thresholds"]
    n_cond = sum(ci.stranger_conditions.values())

    values: dict[str, float] = {}
    terms: list[str] = []
    if ml_models.models_available():
        values["logreg"] = ml_models.logreg_proba(ci.text, ci.stranger_conditions, ci.amount, ci.sender_age_days, ci.txn_freq_24h)
        values["linear"] = ml_models.linear_score(ci.text, ci.stranger_conditions, ci.amount, ci.sender_age_days, ci.txn_freq_24h) / 100
        values["anomaly"] = ml_models.anomaly_score(ci.stranger_conditions, ci.amount, ci.sender_age_days, ci.txn_freq_24h)
        terms = [t for t, _ in ml_models.logreg_matched_terms(ci.text)]
    else:  # dự phòng khi chưa có mô hình
        values["linear"] = min(1.0, n_cond / 5)
    if ci.image_labels:
        values["cnn"] = max(CNN_RISK.get(l, 0.0) for l in ci.image_labels)
    values["phone"] = ci.phone_risk

    total_w = sum(w[k] for k in values)
    contributions = []
    s = 0.0
    for k, v in values.items():
        share = w[k] / total_w  # chuẩn hóa trọng số trên các thành phần có dữ liệu
        pts = 100 * share * v
        s += pts
        contributions.append({"factor": k, "label": FACTOR_VI[k], "value": round(v, 3), "weight": round(share, 3), "points": round(pts, 1)})
    contributions.sort(key=lambda c: -c["points"])

    s = round(min(max(s, 0.0), 100.0), 1)
    level = level_from_score(s, th["low_max"], th["high_min"])
    overrides = []
    if ci.phone_blacklisted:
        level = "high"
        s = max(s, float(th["high_min"]) + 0.1)
        overrides.append("SĐT nằm trong danh sách đen nội bộ: tự động mức Cao")
    return RiskResult(score=s, level=level, contributions=contributions, overrides=overrides, matched_terms=terms)
