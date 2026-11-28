from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "ml" / "data"
MODELS = ROOT / "ml" / "models"
REPORTS = ROOT / "ml" / "reports"
EVAL = ROOT / "ml" / "eval"

DISCLAIMER = (
    "> **Lưu ý:** Dữ liệu là dữ liệu mô phỏng (sinh bằng mẫu và quy tắc). Số liệu dưới đây chỉ phản ánh "
    "dữ liệu mô phỏng, không phản ánh hiệu năng ngoài thực tế.\n"
)


def load_dataset() -> pd.DataFrame:
    df = pd.read_csv(DATA / "dataset.csv", keep_default_na=False)
    df["text"] = (df["message"].astype(str) + " " + df["note"].astype(str)).str.strip()
    return df


def split(df: pd.DataFrame):
    return df[df.split == "train"], df[df.split == "val"], df[df.split == "test"]


def write_report(name: str, body: str) -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / name).write_text(body, encoding="utf-8")


def md_table(rows: list[list], header: list[str]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out) + "\n"


def best_f1_threshold(y, p) -> float:
    from sklearn.metrics import precision_recall_curve

    pr, rc, th = precision_recall_curve(y, p)
    f1 = 2 * pr[:-1] * rc[:-1] / np.maximum(pr[:-1] + rc[:-1], 1e-9)
    return float(th[int(np.argmax(f1))])
