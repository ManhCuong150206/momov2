"""Logistic Regression: TF-IDF (ký tự + từ) của tin nhắn + nội dung chuyển khoản, cộng đặc trưng giao dịch."""
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix, precision_recall_fscore_support
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.features import TXN_FEATURES, normalize_text, txn_vector
from ml.train.common import DISCLAIMER, EVAL, MODELS, best_f1_threshold, load_dataset, md_table, split, write_report

NUM_COLS = [c for c in TXN_FEATURES if c != "urgency"]  # urgency suy ra từ văn bản, để TF-IDF tự học


def build() -> Pipeline:
    pre = ColumnTransformer([
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True, max_features=60000), "text_norm"),
        ("word", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=3, sublinear_tf=True), "text_norm"),
        ("num", StandardScaler(), NUM_COLS),
    ])
    return Pipeline([("pre", pre), ("clf", LogisticRegression(C=0.3, max_iter=2000, class_weight="balanced"))])


def prep(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["text_norm"] = d["text"].map(normalize_text)
    d["log_amount"] = np.log1p(d["amount"])
    d = d.rename(columns={"account_age_days": "account_age_days", "txn_freq_24h": "txn_freq_24h"})
    return d


def metrics(y, p, th):
    pred = (p >= th).astype(int)
    pr, rc, f1, _ = precision_recall_fscore_support(y, pred, average="binary", zero_division=0)
    return {"precision": pr, "recall": rc, "f1": f1, "pr_auc": average_precision_score(y, p),
            "cm": confusion_matrix(y, pred).tolist()}


def main():
    df = load_dataset()
    tr, va, te = [prep(x) for x in split(df)]
    model = build()
    cols = ["text_norm"] + NUM_COLS
    model.fit(tr[cols], tr["isFraud"])
    th = best_f1_threshold(va["isFraud"], model.predict_proba(va[cols])[:, 1])

    res = {n: metrics(d["isFraud"], model.predict_proba(d[cols])[:, 1], th) for n, d in (("val", va), ("test", te))}

    # Tập khác phân phối: tin nhắn viết tay, không có đặc trưng giao dịch -> dùng giá trị trung bình của tập train
    ood = pd.read_csv(EVAL / "ood_set.csv")
    o = pd.DataFrame({"text_norm": ood["text"].map(normalize_text)})
    for c in NUM_COLS:
        o[c] = tr[c].mean()
    res["ood"] = metrics(ood["label"], model.predict_proba(o[cols])[:, 1], th)
    # OOD chỉ văn bản (không giả định đặc trưng giao dịch), để công bằng với trường hợp chỉ có tin nhắn
    # đã gồm trong dòng trên vì số đặc trưng giao dịch lấy trung bình.

    names = model.named_steps["pre"].get_feature_names_out()
    coef = model.named_steps["clf"].coef_[0]
    order = np.argsort(coef)
    top_pos = [(names[i], round(float(coef[i]), 3)) for i in order[::-1][:20]]
    top_neg = [(names[i], round(float(coef[i]), 3)) for i in order[:10]]

    MODELS.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "threshold": th, "num_cols": NUM_COLS, "means": {c: float(tr[c].mean()) for c in NUM_COLS}},
                MODELS / "logreg.joblib")

    rows = [[n, f"{r['precision']:.3f}", f"{r['recall']:.3f}", f"{r['f1']:.3f}", f"{r['pr_auc']:.3f}", r["cm"]]
            for n, r in res.items()]
    body = "# Báo cáo Logistic Regression (phân loại lừa đảo)\n\n" + DISCLAIMER
    body += f"\n- Dữ liệu: {len(tr)} train / {len(va)} val / {len(te)} test dòng. Chia theo tài khoản người gửi (nhóm đồng bọn đi cùng nhau); tập test dùng mẫu tin nhắn giữ riêng.\n"
    body += f"- Ngưỡng quyết định (chọn F1 cao nhất trên val): {th:.3f}\n"
    body += f"- Tỉ lệ lừa đảo: train {tr.isFraud.mean():.2f}, test {te.isFraud.mean():.2f}. Có nhiễu nhãn 2%.\n\n"
    body += md_table(rows, ["Tập", "Precision", "Recall", "F1", "PR-AUC", "Ma trận nhầm lẫn [[TN,FP],[FN,TP]]"])
    body += "\n**Tập OOD** gồm 27 tin nhắn viết tay, khác mẫu sinh. Đây là phép thử giới hạn: số mẫu nhỏ nên sai số lớn. PR-AUC cao nhưng recall thấp nghĩa là mô hình xếp hạng tin lừa đảo cao hơn tin bình thường, nhưng xác suất thấp hơn ngưỡng chọn trên dữ liệu mô phỏng (tin viết tay khác mẫu, đặc trưng giao dịch lấy giá trị trung bình). Mô hình không nên dùng ngưỡng cứng trên văn bản lạ; hệ thống dùng xác suất như một thành phần của điểm tổng.\n"
    body += "\n## Hệ số lớn nhất (đẩy về lừa đảo)\n" + md_table(top_pos, ["Đặc trưng", "Hệ số"])
    body += "\n## Hệ số âm nhất (đẩy về bình thường)\n" + md_table(top_neg, ["Đặc trưng", "Hệ số"])
    write_report("logreg.md", body)
    print(body)


if __name__ == "__main__":
    main()


