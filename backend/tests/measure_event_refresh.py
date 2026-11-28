"""Kiểm tra giao diện chỉ tải lại khi có sự kiện: mở tab user_demo, tạo giao dịch mô phỏng từ ngoài,
xem tab có tự gọi /transactions/incoming và chuyển sang trợ lý không.

    python backend/tests/measure_event_refresh.py
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

import httpx

sys.path.insert(0, os.path.dirname(__file__))
from measure_idle_traffic import BASE, BROWSERS, log_lines, open_tab  # noqa: E402


async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    exe = next(b for b in BROWSERS if os.path.exists(b))
    port = 9334
    proc = subprocess.Popen([exe, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={tempfile.mkdtemp()}",
                             "--no-first-run", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(30):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version")
                break
            except OSError:
                time.sleep(0.5)
        tab = await open_tab(port, "user_demo")
        await asyncio.sleep(8)
        c = httpx.Client(base_url=BASE, timeout=30)
        tok = c.post("/auth/login", json={"username": "user_demo", "password": "Demo@1234"}).json()["access_token"]
        start = len(log_lines())
        t0 = time.time()
        sim = c.post("/demo/simulate", headers={"Authorization": f"Bearer {tok}"}).json()
        seen = None
        while time.time() - t0 < 5:
            new = [l for l in log_lines()[start:] if "/transactions/incoming" in l]
            if new:
                seen = time.time() - t0
                break
            await asyncio.sleep(0.1)
        await asyncio.sleep(1)
        n = 0
        await tab.send(json.dumps({"id": 99, "method": "Runtime.evaluate",
                                   "params": {"expression": "document.querySelector('h1')?.textContent || ''"}}))
        while True:
            msg = json.loads(await tab.recv())
            if msg.get("id") == 99:
                heading = msg["result"]["result"].get("value", "")
                break
        after = [l.split('"')[1] for l in log_lines()[start:] if "/health" not in l]
        await tab.close()
    finally:
        proc.terminate()
    print(f"Giao dịch mô phỏng #{sim['txn_id']} (cảnh báo={sim['alert']})")
    print(f"Tab tự tải /transactions/incoming sau: {f'{seen:.2f}s' if seen else 'KHÔNG'}; tiêu đề trang giờ là: {heading!r}")
    print("Request phát sinh:", after)
    return 0 if seen and seen < 3 and "Trợ lý" in heading else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
