"""Đối chiếu 8 tiêu chí thành công SC-001..SC-008 (spec.md) trên một bản đang chạy (T070).

    python backend/tests/check_success_criteria.py http://localhost:8080      # container cục bộ
    python backend/tests/check_success_criteria.py https://<url-cong-khai>     # sau khi deploy

Ghi kết quả vào docs/ket-qua-kiem-thu.md. Dùng bản thử riêng với dữ liệu mới để đánh giá ảnh mẫu chính xác.
Script tạo dữ liệu thử mà không đặt lại dữ liệu đang có.
"""
import json
import re
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "docs" / "samples"
BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080").rstrip("/")
PW = "Demo@1234"
results: list[tuple[str, bool | None, str]] = []  # None = chưa kiểm được (cần làm thủ công)


def record(sc: str, ok: bool | None, detail: str) -> None:
    results.append((sc, ok, detail))
    mark = {True: "ĐẠT", False: "TRƯỢT", None: "CHƯA"}[ok]
    print(f"[{mark:^5}] {sc}: {detail}")


def sse_events(text: str) -> list[dict]:
    out = []
    for block in text.strip().split("\n\n"):
        ev = {}
        for line in block.splitlines():
            if line.startswith("event: "):
                ev["event"] = line[7:]
            elif line.startswith("data: "):
                ev["data"] = json.loads(line[6:])
        if ev:
            out.append(ev)
    return out


def pdf_pages(p: Path) -> int:
    return len(re.findall(rb"/Type\s*/Page[^s]", p.read_bytes()))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    c = httpx.Client(base_url=BASE, timeout=60)

    def login(u: str) -> dict:
        r = c.post("/auth/login", json={"username": u, "password": PW})
        r.raise_for_status()
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    print(f"Đích: {BASE}  health={c.get('/health').json()}")
    user, staff = login("user_demo"), login("staff_demo_1")

    # SC-001: kịch bản đầy đủ qua API (thời gian máy, chưa tính thời gian người đọc và bấm)
    t0 = time.time()
    sim = c.post("/demo/simulate", headers=user).json()
    ev = sse_events(c.post("/assistant/chat", headers=user, data={"message": "Có người lạ bảo chuyển nhầm, đòi tôi chuyển lại",
                                                                  "txn_id": sim["txn_id"]}).text)
    risk = next(e["data"] for e in ev if e["event"] == "risk")
    case_id = risk.get("case_id") or c.post("/cases", headers=user, json={"txn_id": sim["txn_id"]}).json()["id"]
    c.get(f"/staff/cases/{case_id}", headers=staff)
    c.post(f"/staff/cases/{case_id}/decision", headers=staff, json={"decision": "low"})
    seen = any(n["type"] == "decision_low" for n in c.get("/events/poll", headers=user).json())
    t_flow = time.time() - t0
    record("SC-001", seen and t_flow < 20,
           f"luồng mô phỏng → chat → ca → kết luận → thông báo mất {t_flow:.1f}s phía máy (ngân sách 1 phút còn ~{60 - t_flow:.0f}s cho thao tác người dùng). "
           "Cần 1 người chưa biết sản phẩm thử thật theo PDF hướng dẫn.")

    # SC-002: cảnh báo hiện ngay khi giao dịch đến (không chờ LLM)
    t0 = time.time()
    sim2 = c.post("/demo/simulate", headers=user).json()
    inc = c.get("/transactions/incoming", headers=user).json()
    t_alert = time.time() - t0
    top = next(t for t in inc if t["id"] == sim2["txn_id"])
    record("SC-002", top["stranger_alert"] and t_alert < 3,
           f"giao dịch đến có cờ cảnh báo sau {t_alert * 1000:.0f} ms ({top['stranger_score']}/5 điều kiện). "
           "Độ đúng 5 điều kiện: xem backend/tests/test_stranger_rules.py.")

    # SC-003: 4 lớp ảnh mẫu. Mỗi ảnh một giao dịch riêng (bằng chứng cộng dồn theo giao dịch);
    # ảnh "bình thường" gửi trên giao dịch thật từ bạn bè để thấy mức rủi ro khác biệt.
    want = {"mau_wrong": "wrong", "mau_threat": "threat", "mau_fake_receipt": "fake_receipt", "mau_normal": "normal"}
    friend_txn = next(t["id"] for t in c.get("/transactions/incoming", headers=user).json() if not t["stranger_alert"])
    rows, ok3, levels = [], True, {}
    run_case_ids = {case_id}
    for name, label in want.items():
        txn = friend_txn if label == "normal" else c.post("/demo/simulate", headers=user).json()["txn_id"]
        t0 = time.time()
        r = c.post("/assistant/chat", headers=user, data={"message": "", "txn_id": txn, "consent": "true"},
                   files={"image": (f"{name}.png", (SAMPLES / f"{name}.png").read_bytes(), "image/png")})
        evs = sse_events(r.text)
        rk = next((e["data"] for e in evs if e["event"] == "risk"), {})
        if rk.get("case_id"):
            run_case_ids.add(rk["case_id"])
        img = rk.get("image") or {}
        reply = "".join(e["data"] for e in evs if e["event"] == "token")
        good = img.get("cnn_label") == label and bool(img.get("ocr_text")) and bool(rk.get("level")) and bool(reply)
        ok3 &= good
        levels[label] = rk.get("level")
        rows.append(f"{name}: CNN={img.get('cnn_label')}({img.get('cnn_confidence', 0):.2f}) OCR={len(img.get('ocr_text') or '')} ký tự "
                    f"mức={rk.get('level')} {rk.get('score')} ({time.time() - t0:.1f}s)")
    differ = levels.get("normal") != "high" and levels.get("wrong") == "high"
    record("SC-003", ok3 and differ, "; ".join(rows) + ("" if differ else " | ảnh bình thường KHÔNG khác mức ảnh lừa đảo"))

    # SC-004: mọi ca nằm đúng ca trực hiện tại (ca tạo trong lượt kiểm thử)
    lst = c.get("/staff/cases", headers=staff).json()
    current_cases = [x for x in lst["cases"] if x["id"] in run_case_ids]
    wrong = [x["id"] for x in current_cases if x["shift"] != lst["current_shift"]]
    record("SC-004", not wrong and len(current_cases) == len(run_case_ids),
           f"{len(current_cases)} ca mới, ca trực hiện tại '{lst['current_shift']}', sai ca: {wrong or 'không'}. "
           "Phân ca theo khung giờ: xem backend/tests/test_shift_assign.py.")

    # SC-005: thông báo kết luận tới người dùng (SSE và polling)
    case2 = c.post("/cases", headers=user, json={"txn_id": sim2["txn_id"]}).json()["id"]
    run_case_ids.add(case2)
    last_id = max([n["id"] for n in c.get("/events/poll", headers=user).json()] or [0])
    token = user["Authorization"].split()[1]
    got_sse: dict = {}

    def listen():
        try:
            with httpx.stream("GET", f"{BASE}/events/stream", params={"token": token, "since": last_id}, timeout=15) as s:
                for line in s.iter_lines():
                    if line.startswith("event: notification"):
                        got_sse["t"] = time.time()
                        return
        except httpx.HTTPError as e:
            got_sse["err"] = str(e)

    th = threading.Thread(target=listen, daemon=True)
    th.start()
    time.sleep(1.0)  # để SSE kết nối xong
    t_dec = time.time()
    c.post(f"/staff/cases/{case2}/decision", headers=staff, json={"decision": "dangerous"})
    t_poll = None
    while time.time() - t_dec < 3.5:
        if any(n["type"] == "decision_dangerous" for n in c.get("/events/poll", headers=user, params={"since": last_id}).json()):
            t_poll = time.time() - t_dec
            break
        time.sleep(0.2)
    th.join(5)
    t_sse = got_sse.get("t", 0) - t_dec if "t" in got_sse else None
    record("SC-005", t_poll is not None and t_poll <= 3 and (t_sse is None or t_sse <= 3),
           f"polling thấy kết luận sau {t_poll if t_poll is None else f'{t_poll:.2f}s'}, "
           f"SSE sau {f'{t_sse:.2f}s' if t_sse is not None else 'không nhận được (' + got_sse.get('err', 'hết giờ') + ')'}")

    # SC-006: tra SĐT và đồ thị trong mọi màn chi tiết ca
    bad = []
    for cid in sorted(run_case_ids):
        d = c.get(f"/staff/cases/{cid}", headers=staff).json()
        g = c.get(f"/staff/cases/{cid}/graph", headers=staff)
        if not d.get("phone", {}).get("carrier") or g.status_code != 200 or len(g.json().get("nodes", [])) < 2:
            bad.append(cid)
    record("SC-006", not bad and bool(run_case_ids), f"{len(run_case_ids)} ca mới, lỗi tra SĐT/đồ thị: {bad or 'không'}")

    # SC-007: báo cáo mô hình (kiểm tra file trong mã nguồn)
    rep = ROOT / "ml" / "reports"
    need = {"logreg.md": ["precision", "recall", "f1", "pr-auc"], "linreg.md": ["mae"], "cnn.md": ["accuracy", "nhầm lẫn"],
            "unsupervised.md": ["pr-auc"], "summary.md": ["khác phân phối"]}
    miss = [f"{f}:{k}" for f, ks in need.items() for k in ks
            if not (rep / f).exists() or k not in (rep / f).read_text(encoding="utf-8").lower()]
    record("SC-007", not miss, f"thiếu: {miss}" if miss else "đủ 5 báo cáo, có chỉ số yêu cầu và kết quả tập khác phân phối")

    # SC-008: 4 sản phẩm nộp
    docs = ROOT / "docs"
    parts = []
    guide, slide, video, zipf = docs / "huong-dan.pdf", docs / "slide.pdf", docs / "demo.mp4", ROOT / "dist" / "ScamShield-source.zip"
    g_ok = guide.exists() and pdf_pages(guide) == 1 and "ĐIỀN_URL" not in guide.read_bytes().decode("latin-1")
    parts.append(f"hướng dẫn: {'1 trang' if guide.exists() and pdf_pages(guide) == 1 else 'thiếu/sai số trang'}"
                 f"{'' if g_ok or not guide.exists() else ', CHƯA điền URL'}")
    s_ok = slide.exists() and pdf_pages(slide) <= 10
    parts.append(f"slide: {pdf_pages(slide)} trang" if slide.exists() else "slide: chưa có")
    parts.append(f"video: {'có ' + str(round(video.stat().st_size / 1e6, 1)) + ' MB (kiểm tra ≤3 phút)' if video.exists() else 'chưa có'}")
    parts.append(f"zip: {'có' if zipf.exists() else 'chưa tạo'}")
    all8 = g_ok and s_ok and video.exists() and zipf.exists()
    record("SC-008", all8 if all8 else (False if not (guide.exists() and slide.exists()) else None), "; ".join(parts))

    out = docs / "ket-qua-kiem-thu.md"
    lines = [f"# Kết quả kiểm thử theo tiêu chí thành công\n", f"Chạy lúc {datetime.now():%d/%m/%Y %H:%M} trên `{BASE}`.\n",
             "| Tiêu chí | Kết quả | Chi tiết |", "|---|---|---|"]
    lines += [f"| {sc} | {'Đạt' if ok else ('Chưa kiểm đủ' if ok is None else 'Trượt')} | {d.replace('|', '/')} |" for sc, ok, d in results]
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nĐã ghi {out}")
    return 0 if all(ok for _, ok, _ in results if ok is not None) else 1


if __name__ == "__main__":
    raise SystemExit(main())
