"""Module risk: chấm điểm rủi ro bằng học máy (Logistic, Linear, CNN, Isolation Forest, K-Means), OCR,
tra cứu SĐT (danh sách đen + adapter nhà mạng giả lập), đồ thị liên kết tài khoản.

API công khai: CaseInput, RiskResult, score, transaction_features, read_image, cnn_predict, phone lookup, case_graph...
Nghe sự kiện: events.TRANSACTION_CREATED (chấm điểm bất thường).
"""
from app.modules.risk import ml_models, ocr
from app.modules.risk.features import TxnFeatures, transaction_features
from app.modules.risk.graph import case_graph
from app.modules.risk.models import PhoneBlacklist
from app.modules.risk.phone_lookup import lookup as lookup_phone
from app.modules.risk.risk_engine import CaseInput, RiskResult, result_dict, score

__all__ = ["CaseInput", "RiskResult", "score", "result_dict", "TxnFeatures", "transaction_features", "case_graph", "PhoneBlacklist",
           "lookup_phone", "ml_models", "ocr"]
