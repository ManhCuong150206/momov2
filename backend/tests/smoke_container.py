"""Kiểm thử khói trên container đang chạy (không phải pytest).

    python backend/tests/smoke_container.py http://localhost:8080
"""
import json
import sys
import time
from pathlib import Path

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"
SAMPLE = Path(__file__).resolve().parents[2] / "docs" / "samples" / "mau_wrong.png"
sys.stdout.reconfigure(encoding="utf-8")


def sse(text: str) -> list[dict]:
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


def main() -> int:
    c = httpx.Client(base_url=BASE, timeout=120)
    ok = True

    def check(name, cond, extra=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"[{'OK ' if cond else 'FAIL'}] {name} {extra}")

    def login(u):
        r = c.post("/auth/login", json={"username": u, "password": "Demo@1234"})
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    check("frontend /", c.get("/").status_code == 200 and "<div" in c.get("/").text)
    check("SPA chặn path traversal", "thresholds" not in c.get("/..%2F..%2Fconfig.yaml").text)
    user = login("user_demo")
    sim = c.post("/demo/simulate", headers=user).json()
    check("mô phỏng tạo cảnh báo người lạ", sim.get("alert") is True, str(sim))

    t = time.time()
    r = c.post("/assistant/chat", headers=user,
               data={"message": "Có người lạ chuyển nhầm 3 triệu, đòi tôi chuyển lại sang tài khoản khác", "txn_id": sim["txn_id"],
                     "consent": "true"},
               files={"image": ("a.png", SAMPLE.read_bytes(), "image/png")})
    ev = sse(r.text)
    risk = next((e["data"] for e in ev if e["event"] == "risk"), {})
    reply = "".join(e["data"] for e in ev if e["event"] == "token")
    check("chat trả risk + token + done", risk and reply and ev[-1]["event"] == "done", f"({time.time() - t:.1f}s)")
    check("OCR tiếng Việt chạy trong container", risk.get("image", {}).get("ocr_engine") not in (None, "none"),
          str({k: risk.get("image", {}).get(k) for k in ("ocr_engine", "cnn_label")}))
    check("có nguồn tham khảo (RAG)", len(risk.get("sources", [])) > 0, str([s["source"] for s in risk.get("sources", [])]))
    print(f"      mức {risk.get('level')} {risk.get('score')}; trả lời: {reply[:240]!r}")

    staff = login("staff_demo_1")
    cid = risk.get("case_id") or c.post("/cases", headers=user, json={"txn_id": sim["txn_id"]}).json()["id"]
    cases = c.get("/staff/cases", headers=staff).json()["cases"]
    found = any(case["id"] == cid for case in cases)
    check("nhân viên thấy ca mới", found)
    if found:
        check("đồ thị ca", c.get(f"/staff/cases/{cid}/graph", headers=staff).status_code == 200)
        check("kết luận nguy hiểm", c.post(f"/staff/cases/{cid}/decision", headers=staff, json={"decision": "dangerous"}).status_code == 200)
        check("người dùng nhận thông báo", any(n["type"] == "decision_dangerous" for n in c.get("/events/poll", headers=user).json()))
    print("KẾT QUẢ:", "ĐẠT" if ok else "CÓ LỖI")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
