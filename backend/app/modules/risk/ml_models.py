"""Nạp và chạy các mô hình đã huấn luyện (ml/models). Nạp lười, một lần."""
from functools import lru_cache

import joblib
import numpy as np
import pandas as pd

from app.shared import config
from ml.features import normalize_text, urgency_score


@lru_cache
def _artifact(name: str):
    return joblib.load(config.MODELS_DIR / name)


def models_available() -> bool:
    return all((config.MODELS_DIR / n).exists() for n in ("logreg.joblib", "linreg.joblib", "iforest.joblib"))


def _txn_frame(text: str, cond: dict, amount: float, age_days: float, freq: float) -> pd.DataFrame:
    return pd.DataFrame([{
        **{k: int(cond.get(k, 0)) for k in ("first_time", "not_friend", "not_in_contacts", "new_account", "no_prior_contact")},
        "log_amount": float(np.log1p(max(amount, 0))),
        "account_age_days": float(min(age_days, 1800)),
        "txn_freq_24h": float(freq),
        "urgency": urgency_score(text),
        "text_norm": normalize_text(text),
    }])


def logreg_proba(text: str, cond: dict, amount, age_days, freq) -> float:
    art = _artifact("logreg.joblib")
    df = _txn_frame(text, cond, amount, age_days, freq)
    return float(art["model"].predict_proba(df[["text_norm"] + art["num_cols"]])[0, 1])


def logreg_top_terms(k: int = 8) -> list[tuple[str, float]]:
    """Các từ/cụm có hệ số dương lớn nhất, để giải thích cho nhân viên."""
    art = _artifact("logreg.joblib")
    pre, clf = art["model"].named_steps["pre"], art["model"].named_steps["clf"]
    names, coef = pre.get_feature_names_out(), clf.coef_[0]
    out = [(n.split("__", 1)[1], float(c)) for n, c in zip(names, coef) if n.startswith("word__")]
    return sorted(out, key=lambda x: -x[1])[:k]


def logreg_matched_terms(text: str, k: int = 6) -> list[tuple[str, float]]:
    """Từ trong văn bản đóng góp dương nhiều nhất vào P(lừa đảo)."""
    art = _artifact("logreg.joblib")
    pre, clf = art["model"].named_steps["pre"], art["model"].named_steps["clf"]
    word = pre.named_transformers_["word"]
    vocab = word.get_feature_names_out()
    names = pre.get_feature_names_out()
    coef = dict(zip(names, clf.coef_[0]))
    vec = word.transform([normalize_text(text)])
    contrib = []
    for j in vec.nonzero()[1]:
        c = coef.get(f"word__{vocab[j]}", 0.0) * float(vec[0, j])
        if c > 0:
            contrib.append((str(vocab[j]), c))
    return sorted(contrib, key=lambda x: -x[1])[:k]


def linear_score(text: str, cond: dict, amount, age_days, freq) -> float:
    art = _artifact("linreg.joblib")
    df = _txn_frame(text, cond, amount, age_days, freq)
    return float(np.clip(art["model"].predict(df[art["features"]])[0], 0, 100))


def anomaly_score(cond: dict, amount, age_days, freq, balance_ratio: float = 0.2) -> float:
    art = _artifact("iforest.joblib")
    row = pd.DataFrame([{
        "log_amount": float(np.log1p(max(amount, 0))),
        "account_age_days": float(min(age_days, 1800)),
        "txn_freq_24h": float(freq),
        "cond_sum": float(sum(cond.get(k, 0) for k in ("first_time", "not_friend", "not_in_contacts", "new_account", "no_prior_contact"))),
        "balance_ratio": float(min(balance_ratio, 1)),
    }])
    raw = -art["model"].score_samples(row[art["features"]])[0]
    return float(np.clip((raw - art["lo"]) / max(art["hi"] - art["lo"], 1e-9), 0, 1))


def cluster_of(account_features: dict) -> tuple[int, bool]:
    art = _artifact("kmeans.joblib")
    x = pd.DataFrame([{k: account_features[k] for k in art["features"]}])
    lab = int(art["kmeans"].predict(art["scaler"].transform(x))[0])
    return lab, lab in art["suspicious_clusters"]


@lru_cache
def _cnn():
    import torch

    from ml.train.train_cnn import SmallCNN

    ckpt = torch.load(config.MODELS_DIR / "cnn.pt", map_location="cpu")
    m = SmallCNN(len(ckpt["classes"]))
    m.load_state_dict(ckpt["state_dict"])
    m.eval()
    return m, ckpt["classes"]


def cnn_predict(path: str) -> tuple[str, float]:
    import torch
    from PIL import Image

    from ml.train.train_cnn import preprocess

    model, classes = _cnn()
    x = torch.tensor(preprocess(Image.open(path))).unsqueeze(0).unsqueeze(0)
    with torch.no_grad():
        probs = torch.softmax(model(x), dim=1)[0]
    i = int(probs.argmax())
    return classes[i], float(probs[i])
