"""Isolation Forest (giao dịch bất thường) và K-Means (cụm tài khoản đồng bọn)."""
import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score
from sklearn.preprocessing import StandardScaler

from ml.train.common import DISCLAIMER, MODELS, load_dataset, md_table, split, write_report

IF_FEATURES = ["log_amount", "account_age_days", "txn_freq_24h", "cond_sum", "balance_ratio"]
ACC_FEATURES = ["account_age_days", "n_txn", "mean_amount_log", "n_dest", "first_time_ratio", "mean_freq"]


def main():
    df = load_dataset()
    df["log_amount"] = np.log1p(df["amount"])
    df["account_age_days"] = df["account_age_days"].clip(upper=1800)
    df["cond_sum"] = df[["first_time", "not_friend", "not_in_contacts", "new_account", "no_prior_contact"]].sum(axis=1)
    df["balance_ratio"] = (df["amount"] / df["oldbalanceOrg"].clip(lower=1)).clip(upper=1)
    tr, va, te = split(df)

    # Isolation Forest không dùng nhãn khi huấn luyện
    iso = IsolationForest(n_estimators=200, contamination="auto", random_state=0).fit(tr[IF_FEATURES])
    raw_tr = -iso.score_samples(tr[IF_FEATURES])  # cao = bất thường
    lo, hi = np.percentile(raw_tr, 5), np.percentile(raw_tr, 99)
    joblib.dump({"model": iso, "features": IF_FEATURES, "lo": float(lo), "hi": float(hi)}, MODELS / "iforest.joblib")
    raw_te = -iso.score_samples(te[IF_FEATURES])
    ap = average_precision_score(te["isFraud"], raw_te)

    # K-Means trên đặc trưng tài khoản
    g = df.groupby("nameOrig")
    acc = pd.DataFrame({
        "account_age_days": g["account_age_days"].first(),
        "n_txn": g.size(),
        "mean_amount_log": g["log_amount"].mean(),
        "n_dest": g["nameDest"].nunique(),
        "first_time_ratio": g["first_time"].mean(),
        "mean_freq": g["txn_freq_24h"].mean(),
        "is_scam_account": g["isFraud"].max(),
        "split": g["split"].first(),
    })
    atr = acc[acc.split == "train"]
    sc = StandardScaler().fit(atr[ACC_FEATURES])
    km = KMeans(n_clusters=4, n_init=10, random_state=0).fit(sc.transform(atr[ACC_FEATURES]))
    atr_lab = km.labels_
    rate = pd.Series(atr["is_scam_account"].to_numpy()).groupby(atr_lab).mean()
    suspicious = [int(c) for c in rate.index if rate[c] >= 0.5]
    joblib.dump({"scaler": sc, "kmeans": km, "features": ACC_FEATURES, "suspicious_clusters": suspicious}, MODELS / "kmeans.joblib")

    ate = acc[acc.split == "test"]
    lab = km.predict(sc.transform(ate[ACC_FEATURES]))
    pred = np.isin(lab, suspicious).astype(int)
    tp = int(((pred == 1) & (ate.is_scam_account == 1)).sum())
    prec = tp / max(pred.sum(), 1)
    rec = tp / max(ate.is_scam_account.sum(), 1)

    body = "# Báo cáo mô hình không giám sát\n\n" + DISCLAIMER
    body += "\n## Isolation Forest (điểm bất thường giao dịch)\n"
    body += f"- Huấn luyện không dùng nhãn trên {len(tr)} dòng. Điểm chuẩn hóa về 0-1 theo phân vị 5 và 99 của train.\n"
    body += f"- Kiểm tra phụ (nhãn không dùng khi huấn luyện): PR-AUC của điểm bất thường với nhãn lừa đảo trên test = {ap:.3f}. Tỉ lệ lừa đảo nền trên test = {te['isFraud'].mean():.3f}.\n"
    body += "\n## K-Means (cụm tài khoản)\n"
    body += f"- 4 cụm trên {len(atr)} tài khoản train. Cụm nghi ngờ (>= 50% tài khoản đồng bọn): {suspicious}.\n"
    body += md_table([[int(c), int((atr_lab == c).sum()), f"{rate[c]:.2f}"] for c in rate.index], ["Cụm", "Số tài khoản", "Tỉ lệ tài khoản lừa đảo"])
    body += f"\nTrên {len(ate)} tài khoản test: precision {prec:.3f}, recall {rec:.3f} khi coi cụm nghi ngờ là đồng bọn.\n"
    body += "\nNhóm đồng bọn thật trên hệ thống do thành phần liên thông đồ thị (giao dịch chung người nhận, thiết bị chung) cộng cụm K-Means cho nhân viên xem xét. Đây chỉ là gợi ý.\n"
    write_report("unsupervised.md", body)
    print(body)


if __name__ == "__main__":
    main()
