"""Sinh bộ dữ liệu mô phỏng bối cảnh Việt Nam.

PaySim (Kaggle) cần đăng nhập và chấp nhận điều khoản, nên script không tự tải.
- Nếu có file `ml/data_raw/PS_20174392719_1491204439457_log.csv`, các cột chung (step, type, amount,
  nameOrig, nameDest, oldbalanceOrg, newbalanceOrig, oldbalanceDest, newbalanceDest, isFraud) được dùng làm nền
  cho cột số tiền và số dư.
- Nếu không có, script sinh các cột cùng tên theo phân phối tương tự (log-normal), ghi rõ là mô phỏng.
Dữ liệu cuối cùng là mô phỏng. Số liệu đánh giá chỉ phản ánh dữ liệu mô phỏng.
"""
import json
import random
from pathlib import Path

import numpy as np
import pandas as pd

from ml.data_gen import texts
from ml.features import CONDITION_KEYS, urgency_score

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "ml" / "data"
PAYSIM = ROOT / "ml" / "data_raw" / "PS_20174392719_1491204439457_log.csv"

N_NORMAL, N_SCAM = 1500, 300


def load_paysim_amounts(rng: np.random.Generator, n: int) -> tuple[np.ndarray, str]:
    if PAYSIM.exists():
        df = pd.read_csv(PAYSIM, usecols=["amount", "type"], nrows=2_000_000)
        df = df[df["type"].isin(["TRANSFER", "CASH_OUT", "PAYMENT"])]
        # PaySim tính theo tiền tệ khác, quy về thang VND bằng hệ số cố định
        vals = df["amount"].sample(n, replace=True, random_state=0).to_numpy() * 0.5
        return np.clip(vals, 10_000, 200_000_000), "paysim"
    return np.clip(rng.lognormal(12.5, 1.3, n), 10_000, 200_000_000), "synthetic-paysim-like"


def conditions(r: random.Random, scam: bool, stranger_normal: bool) -> dict:
    if scam:
        p = {"first_time": .95, "not_friend": .97, "not_in_contacts": .95, "new_account": .0, "no_prior_contact": .9}
    elif stranger_normal:
        p = {"first_time": .95, "not_friend": .9, "not_in_contacts": .85, "new_account": .0, "no_prior_contact": .9}
    else:
        p = {"first_time": .12, "not_friend": .15, "not_in_contacts": .12, "new_account": .0, "no_prior_contact": .1}
    return {k: int(r.random() < v) for k, v in p.items()}


def main(seed: int = 7) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    r = random.Random(seed)
    rng = np.random.default_rng(seed)
    n_acc = N_NORMAL + N_SCAM
    train_t = {k: texts.split_templates(k) for k in ("wrong", "threat", "normal")}

    # Tài khoản người gửi
    accounts = []
    for i in range(n_acc):
        scam = i >= N_NORMAL
        if scam:
            age = float(rng.exponential(9)) if r.random() < 0.85 else float(rng.uniform(30, 400))
            device = f"dev-ring-{(i - N_NORMAL) // 6}"  # nhóm đồng bọn dùng chung thiết bị
        else:
            age = float(rng.uniform(1, 25)) if r.random() < 0.06 else float(rng.uniform(40, 1800))
            device = f"dev-{i}"
        # Chia theo tài khoản (nhóm đồng bọn đi cùng nhau để không rò rỉ giữa các tập)
        grp = (i - N_NORMAL) // 6 if scam else i
        u = (hash((grp, scam, seed)) % 100)
        split = "train" if u < 70 else ("val" if u < 85 else "test")
        accounts.append({"account_id": f"A{i:05d}", "is_scam_account": int(scam), "age_days": age,
                         "device_id": device, "split": split})
    acc_df = pd.DataFrame(accounts)

    amounts, amount_src = load_paysim_amounts(rng, 20000)
    ai = 0
    rows = []
    receivers = [f"V{j:05d}" for j in range(2500)]
    for a in accounts:
        scam = a["is_scam_account"] == 1
        n_events = r.randint(2, 8) if scam else r.randint(1, 6)
        for _ in range(n_events):
            stranger_normal = (not scam) and r.random() < 0.08
            label = int(scam)
            if scam:
                kind = r.choices(["wrong", "threat", "soft"], [0.55, 0.35, 0.10])[0]
            else:
                kind = "wrong" if r.random() < 0.02 else "normal"  # chuyển nhầm thật của người lương thiện
            pool_idx = 0 if a["split"] != "test" else 1
            if kind == "soft":
                text = r.choice(["chuyen khoan", "ck", "gui ban", "tien", ""])
                note = text
            else:
                tpl_pool = train_t[kind][pool_idx]
                text = texts.make(kind, r, tpl_pool)
                note = r.choice(["chuyen nham", "tra lai tien", "ck", text[:40]]) if scam else text[:40]
            cond = conditions(r, scam, stranger_normal)
            cond["new_account"] = int(a["age_days"] < 30)
            amount = float(amounts[ai % len(amounts)]) * (1.5 if scam else 0.4)
            ai += 1
            freq = float(rng.poisson(4 if scam else 0.8))
            urg = urgency_score(text + " " + note)
            risk = (
                7 * sum(cond.values()) + 22 * label + 14 * urg + 4 * min(freq, 8) / 2
                + 3 * np.log10(max(amount, 1)) + rng.normal(0, 6)
            )
            risk = float(np.clip(risk, 0, 100))
            old = float(rng.uniform(1e6, 1e8))
            rows.append({
                "step": r.randint(1, 720), "type": "TRANSFER", "amount": round(amount),
                "nameOrig": a["account_id"], "nameDest": r.choice(receivers),
                "oldbalanceOrg": round(old), "newbalanceOrig": round(max(old - amount, 0)),
                "oldbalanceDest": round(float(rng.uniform(0, 5e7))),
                "newbalanceDest": 0, "isFraud": label,
                "message": text, "note": note, "account_age_days": round(a["age_days"], 1),
                "txn_freq_24h": freq, "device_id": a["device_id"], "split": a["split"],
                "message_kind": kind, "risk_score": round(risk, 1), **cond,
            })
    df = pd.DataFrame(rows)
    df["newbalanceDest"] = df["oldbalanceDest"] + df["amount"]
    # Nhiễu nhãn 2%
    flip = df.sample(frac=0.02, random_state=seed).index
    df.loc[flip, "isFraud"] = 1 - df.loc[flip, "isFraud"]
    df.to_csv(OUT / "dataset.csv", index=False, encoding="utf-8")
    acc_df.to_csv(OUT / "accounts.csv", index=False, encoding="utf-8")
    (OUT / "meta.json").write_text(json.dumps({"amount_source": amount_src, "seed": seed, "rows": len(df)}))
    print(df.groupby("split")["isFraud"].agg(["count", "mean"]))
    print("amount source:", amount_src)


if __name__ == "__main__":
    main()
