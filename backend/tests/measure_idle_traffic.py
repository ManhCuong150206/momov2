"""Đo lượt gọi API khi mở giao diện nhưng KHÔNG thao tác (Edge/Chrome headless qua DevTools Protocol).

    python backend/tests/measure_idle_traffic.py [base_url] [giây]

Đăng nhập user_demo và staff_demo_1 ở hai tab, chờ, rồi đếm request trong log container `scamshield-test`.
"""
import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request

import websockets

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"
IDLE = int(sys.argv[2]) if len(sys.argv) > 2 else 45
ROLES = (sys.argv[3] if len(sys.argv) > 3 else "user_demo,staff_demo_1").split(",")
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Google\Chrome\Application\chrome.exe"]


async def cdp(ws_url: str):
    ws = await websockets.connect(ws_url, max_size=None)
    n = 0

    async def call(method, **params):
        nonlocal n
        n += 1
        await ws.send(json.dumps({"id": n, "method": method, "params": params}))
        while True:
            msg = json.loads(await ws.recv())
            if msg.get("id") == n:
                return msg.get("result", {})

    return ws, call


async def open_tab(port: int, username: str):
    req = urllib.request.Request(f"http://127.0.0.1:{port}/json/new?{BASE}/", method="PUT")
    tab = json.loads(urllib.request.urlopen(req).read())
    ws, call = await cdp(tab["webSocketDebuggerUrl"])
    await call("Runtime.enable")
    await asyncio.sleep(2)
    js = f"""fetch('/auth/login',{{method:'POST',headers:{{'Content-Type':'application/json'}},
        body:JSON.stringify({{username:'{username}',password:'Demo@1234'}})}}).then(r=>r.json())
        .then(s=>{{sessionStorage.setItem('scamshield_session',JSON.stringify(s));location.reload();}})"""
    await call("Runtime.evaluate", expression=js, awaitPromise=True)
    return ws


def log_lines() -> list[str]:
    out = subprocess.run(["docker", "logs", "scamshield-test"], capture_output=True, text=True, encoding="utf-8", errors="ignore")
    return [l for l in (out.stdout + out.stderr).splitlines() if '"GET ' in l or '"POST ' in l]


async def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    exe = next(b for b in BROWSERS if os.path.exists(b))
    port = 9333
    prof = tempfile.mkdtemp()
    proc = subprocess.Popen([exe, "--headless=new", f"--remote-debugging-port={port}", f"--user-data-dir={prof}",
                             "--no-first-run", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(30):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version")
                break
            except OSError:
                time.sleep(0.5)
        tabs = [await open_tab(port, u) for u in ROLES]
        await asyncio.sleep(8)  # để trang tải xong và mở SSE
        start = len(log_lines())
        print(f"Đang để yên {IDLE} giây với tab: {ROLES} ...")
        await asyncio.sleep(IDLE)
        lines = log_lines()[start:]
        for t in tabs:
            await t.close()
    finally:
        proc.terminate()
    calls = [l for l in lines if "/health" not in l]
    print(f"Request trong {IDLE} giây không thao tác: {len(calls)} (đã bỏ /health của Docker)")
    for l in calls[:20]:
        print("   ", l.split('"')[1] if '"' in l else l)
    return 0 if len(calls) == 0 else 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
