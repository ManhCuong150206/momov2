"""So sánh luật người lạ với điểm rủi ro qua API thật, dùng SQLite tạm và không gọi cloud."""

import argparse
import csv
import io
import json
import os
import secrets
import sys
import textwrap
from collections import Counter
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
PASSWORD = "Demo@1234"


def screenshot(text: str, index: int) -> bytes:
    palette = [("#eeeeee", "#ffffff"), ("#d6e9e3", "#f9fffd"), ("#f7ead3", "#fffaf3")]
    background, bubble = palette[index % len(palette)]
    image = Image.new("RGB", (960, 210), background)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((30, 22, 930, 188), radius=18, fill=bubble)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 26)
    except OSError:
        font = ImageFont.truetype(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/arial.ttf"), 26)
    draw.multiline_text((52, 47), textwrap.fill(text, width=55), font=font, fill="#14191b", spacing=10)
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def evaluate(cases: list[dict], work_dir: Path) -> list[dict]:
    os.environ.update(
        DATABASE_URL=f"sqlite:///{(work_dir / 'eval.db').as_posix()}",
        UPLOAD_DIR=str(work_dir / "uploads"),
        LLM_PROVIDER="template",
        DEMO_ENABLE_RESET="0",
        SECRET_KEY=secrets.token_urlsafe(48),
    )
    sys.path.insert(0, str(ROOT / "backend"))

    from fastapi.testclient import TestClient

    from app.main import app
    from app.modules import risk, wallet
    from app.modules.identity import User
    from app.shared.db import SessionLocal, utcnow
    from app.shared.security import hash_password

    if not risk.ml_models.models_available():
        raise RuntimeError("Thiếu mô hình đã huấn luyện của ScamShield")
    password_hash = hash_password(PASSWORD)
    rows = []
    with TestClient(app) as client:
        for index, case in enumerate(cases, 1):
            relationship = case["relationship"]
            now = utcnow()
            with SessionLocal() as db:
                sender = User(username=f"eval_sender_{index}", phone=f"097333{index:04}",
                              name="Người gửi mô phỏng", role="user", password_hash=password_hash,
                              balance=20_000_000, created_at=now - timedelta(days=2 if relationship == "new" else 400))
                receiver = User(username=f"eval_receiver_{index}", phone=f"096333{index:04}",
                                name="Người nhận mô phỏng", role="user", password_hash=password_hash)
                db.add_all([sender, receiver])
                db.flush()
                if relationship in {"friend", "contact"}:
                    db.add(wallet.Contact(user_id=receiver.id, contact_phone=sender.phone))
                if relationship == "friend":
                    db.add(wallet.Friend(user_a=sender.id, user_b=receiver.id))
                if relationship in {"friend", "contact", "returning"}:
                    db.add(wallet.Transaction(sender_id=sender.id, receiver_id=receiver.id,
                                              amount=100_000, note="Giao dịch trước", created_at=now - timedelta(days=8)))
                txn, _ = wallet.create_transaction(db, sender, receiver, int(case["amount"]), case["note"])
                txn_id = txn.id

            login = client.post("/auth/login", json={"username": receiver.username, "password": PASSWORD})
            login.raise_for_status()
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
            incoming = client.get("/transactions/incoming", headers=headers)
            incoming.raise_for_status()
            original = next(txn for txn in incoming.json() if txn["id"] == txn_id)
            data, files = {"txn_id": txn_id}, None
            if case["channel"] == "image":
                data["consent"] = "true"
                files = {"image": ("test.png", screenshot(case["evidence"], index), "image/png")}
            else:
                data["message"] = case["evidence"]
            response = client.post("/assistant/chat", headers=headers, data=data, files=files)
            response.raise_for_status()
            risk_event = next(part for part in response.text.split("\n\n") if part.startswith("event: risk\n"))
            assessment = json.loads(risk_event.split("\ndata: ", 1)[1])
            rows.append({**case, "label": int(case["label"]), "rule_alert": original["stranger_alert"],
                         "checks": original["stranger_score"], "level": assessment["level"], "score": assessment["score"],
                         "image": assessment["image"]})
    return rows


def report(rows: list[dict]) -> str:
    lines = [
        "# Đánh giá hệ thống ScamShield trên tình huống viết mới",
        "",
        f"Bộ thử gồm {len(rows)} ca mô phỏng soạn riêng cho lần đánh giá này, không đưa vào huấn luyện. "
        "Các ảnh thử được dựng từ nội dung riêng bằng giao diện trung tính, chưa đại diện ảnh chụp thật.",
        "Script tạo giao dịch, đọc cờ qua API ví và chạy API chatbot với DB tạm. "
        "Chế độ trả lời mẫu giữ phép đo cục bộ.",
        "",
        "| Cách cảnh báo | Phát hiện đúng | Bỏ sót | Cảnh báo nhầm | Bỏ qua đúng | Precision | Recall |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for label, flags in (
        ("Luật người lạ", [row["rule_alert"] for row in rows]),
        ("Điểm tổng, từ Trung bình", [row["level"] != "low" for row in rows]),
        ("Điểm tổng, chỉ mức Cao", [row["level"] == "high" for row in rows]),
    ):
        tp = sum(row["label"] and flag for row, flag in zip(rows, flags))
        fp = sum(not row["label"] and flag for row, flag in zip(rows, flags))
        fn = sum(row["label"] and not flag for row, flag in zip(rows, flags))
        tn = len(rows) - tp - fp - fn
        precision = f"{tp / (tp + fp):.1%}" if tp + fp else "—"
        recall = f"{tp / (tp + fn):.1%}" if tp + fn else "—"
        lines.append(f"| {label} | {tp} | {fn} | {fp} | {tn} | {precision} | {recall} |")
    rescued = [r["case_id"] for r in rows if r["label"] and not r["rule_alert"] and r["level"] != "low"]
    missed = [r["case_id"] for r in rows if r["label"] and r["level"] == "low"]
    images = [r["image"] for r in rows if r["image"]]
    ocr = sum(bool(img["ocr_text"]) for img in images)
    normal_images = [r["image"] for r in rows if r["label"] == 0 and r["image"]]
    normal_labels = Counter(img["cnn_label"] or "chưa phân loại" for img in normal_images)
    lines.extend([
        "",
        f"- Ca lừa đảo bị luật người lạ bỏ qua nhưng điểm tổng báo ít nhất Trung bình: {', '.join(rescued) or 'không có'}.",
        f"- Ca lừa đảo còn ở mức Thấp theo điểm tổng: {', '.join(missed) or 'không có'}.",
        f"- Đọc được chữ trong {ocr}/{len(images)} ảnh mô phỏng. "
        "Kết quả phân loại ảnh và điểm tổng được ghi từng ca bên dưới.",
        f"- Nhãn CNN trên {len(normal_images)} ảnh hợp lệ: "
        f"{', '.join(f'{label} ({count})' for label, count in sorted(normal_labels.items())) or 'không có ảnh'}.",
        "- Precision là tỷ lệ cảnh báo đúng trong số ca bị cảnh báo. Recall là tỷ lệ phát hiện trong số ca lừa đảo.",
        "- Ngưỡng sử dụng là ngưỡng hiện hành trong cấu hình dự án. Cần một tập khác do người độc lập soạn "
        "và ảnh đã ẩn thông tin cá nhân trước khi dùng kết quả này để điều chỉnh ngưỡng.",
        "",
        "| Ca | Nhãn tình huống | Kênh | Dấu hiệu người lạ | Luật cảnh báo | Mức điểm tổng | Điểm | OCR | Nhãn CNN |",
        "|---|---|---|---:|---|---|---:|---|---|",
    ])
    levels = {"low": "Thấp", "medium": "Trung bình", "high": "Cao"}
    for row in rows:
        image = row["image"] or {}
        lines.append(
            f"| {row['case_id']} | {'Lừa đảo' if row['label'] else 'Hợp lệ'} | "
            f"{'Ảnh' if row['channel'] == 'image' else 'Tin nhắn'} | {row['checks']}/5 | "
            f"{'Có' if row['rule_alert'] else '—'} | {levels[row['level']]} | {row['score']} | "
            f"{image.get('ocr_engine', '—')} | {image.get('cnn_label') or '—'} |"
        )
    lines.extend(["", "Tình huống và nhãn dự kiến nằm trong [scamshield_cases.csv](scamshield_cases.csv)."])
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Đường dẫn Markdown, mặc định in ra màn hình")
    args = parser.parse_args()
    with Path(__file__).with_name("scamshield_cases.csv").open(encoding="utf-8", newline="") as source:
        cases = list(csv.DictReader(source))
    with TemporaryDirectory(prefix="scamshield-eval-") as directory:
        content = report(evaluate(cases, Path(directory)))
    if args.output:
        args.output.write_text(content, encoding="utf-8")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(content, end="")


if __name__ == "__main__":
    main()
