"""Linear Regression: điểm rủi ro liên tục 0-100 từ đặc trưng giao dịch và hành vi."""
import joblib
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ml.features import TXN_FEATURES, urgency_score
from ml.train.common import DISCLAIMER, MODELS, load_dataset, md_table, split, write_report


def main():
    df = load_dataset()
    df["log_amount"] = np.log1p(df["amount"])
    df["urgency"] = df["text"].map(urgency_score)
    df["account_age_days"] = df["account_age_days"].clip(upper=1800)
    tr, va, te = split(df)
    model = make_pipeline(StandardScaler(), LinearRegression())
    model.fit(tr[TXN_FEATURES], tr["risk_score"])

    rows = []
    for n, d in (("train", tr), ("val", va), ("test", te)):
        pred = np.clip(model.predict(d[TXN_FEATURES]), 0, 100)
        rows.append([n, len(d), f"{mean_absolute_error(d['risk_score'], pred):.2f}"])
    baseline = mean_absolute_error(te["risk_score"], np.full(len(te), tr["risk_score"].mean()))

    coef = model[-1].coef_
    cf = sorted(zip(TXN_FEATURES, coef), key=lambda x: -abs(x[1]))
    joblib.dump({"model": model, "features": TXN_FEATURES}, MODELS / "linreg.joblib")

    body = "# Báo cáo Linear Regression (điểm rủi ro 0-100)\n\n" + DISCLAIMER
    body += "\nNhãn `risk_score` là nhãn yếu do bộ mô phỏng sinh ra từ công thức có nhiễu (số điều kiện người lạ, độ gấp gáp, tần suất, số tiền, nhãn lừa đảo, nhiễu Gauss độ lệch 6). Vì vậy MAE thấp phản ánh việc mô hình học lại công thức mô phỏng, không phải độ chính xác với điểm rủi ro thật.\n\n"
    body += md_table(rows, ["Tập", "Số dòng", "MAE (điểm)"])
    body += f"\nMAE của mô hình hằng số (dự đoán trung bình train) trên test: {baseline:.2f}\n"
    body += "\n## Hệ số (đặc trưng đã chuẩn hóa)\n" + md_table([[k, f"{v:.2f}"] for k, v in cf], ["Đặc trưng", "Hệ số"])
    write_report("linreg.md", body)
    print(body)


if __name__ == "__main__":
    main()
