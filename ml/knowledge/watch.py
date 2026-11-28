"""Theo dõi thay đổi nguồn và lập danh sách ý tưởng. Mặc định chỉ đọc dữ liệu tại máy."""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from ml.knowledge import crawl_watercrawl as crawl
from ml.knowledge.clean import body

ROOT = Path(__file__).resolve().parents[2]
PAGES = (
    "https://www.scamshield.gov.sg/check-for-scams/how-to-check-for-scams-on-scamshield-app/",
    "https://docs.stripe.com/refunds",
    "https://www.momo.vn/an-toan-an-tam",
)
# Các giả thuyết thiết kế để thử nghiệm, không phải kết luận từ nhà cung cấp.
HYPOTHESES = (
    (("giả danh", "mạo danh", "impersonat"), "Thử nút kiểm tra kênh liên hệ chính thức ngay cạnh lời xưng danh."),
    (("mã qr", "qr code"), "Thử hiển thị người nhận và số tiền từ mã QR để người dùng đối chiếu trước khi trả."),
    (("ép", "đe dọa", "urgency"), "Thử lối thoát nhanh khỏi yêu cầu chuyển gấp để lưu bằng chứng vào hồ sơ."),
    (("dispute", "tranh chấp"), "Thử cảnh báo nhân viên khi có yêu cầu hoàn cho khoản đang tranh chấp."),
)


def database(path):
    db = sqlite3.connect(path, timeout=30)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS attempts(at TEXT NOT NULL, url TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS pages(url TEXT PRIMARY KEY, digest TEXT NOT NULL, content TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS signals(url TEXT, evidence TEXT, idea TEXT, at TEXT,
                                           PRIMARY KEY(url,evidence,idea));
    """)
    return db


def ingest(db, url, content, at):
    if urlsplit(url).scheme != "https" or len(content.strip()) < 100:
        return
    lines = [re.sub(r"\s+", " ", s).strip() for s in re.split(r"\n+|(?<=[.!?])\s+", content)]
    lines = list(dict.fromkeys(s for s in lines if len(s) >= 35))
    if not lines:
        return
    digest = hashlib.sha256("\n".join(lines).encode()).hexdigest()
    with db:
        old = db.execute("SELECT digest,content FROM pages WHERE url=?", (url,)).fetchone()
        if old and digest == old[0]:
            return
        known = set(json.loads(old[1])) if old else set()
        fresh = [s for s in lines if s not in known]
        proposed = []
        for terms, idea in HYPOTHESES:
            match = next((s for s in fresh if any(t in s.casefold() for t in terms)), None)
            if match:
                proposed.append((match[:240], idea))
        if fresh and not proposed:
            proposed.append((fresh[0][:240], "Đọc thay đổi và đối chiếu với chức năng hiện có."))
        db.executemany("INSERT OR IGNORE INTO signals VALUES(?,?,?,?)",
                       [(url, evidence, idea, at) for evidence, idea in proposed])
        db.execute("INSERT OR REPLACE INTO pages VALUES(?,?,?)", (url, digest, json.dumps(lines, ensure_ascii=False)))


def reserve(db, urls, day_limit, month_limit, at):
    # Giữ lượt trước khi gửi yêu cầu. Khởi động lại hoặc chạy trùng vẫn dùng chung hạn mức.
    with db:
        db.execute("BEGIN IMMEDIATE")
        day, month = db.execute("SELECT count(CASE WHEN substr(at,1,10)=? THEN 1 END), count(*) "
                                "FROM attempts WHERE substr(at,1,7)=?", (at[:10], at[:7])).fetchone()
        if day >= day_limit or month >= month_limit or not urls:
            return None
        last = dict(db.execute("SELECT url,max(at) FROM attempts GROUP BY url"))
        url = min(urls, key=lambda item: last.get(item, ""))
        db.execute("INSERT INTO attempts VALUES(?,?)", (at, url))
        return url


def run(folder, day_limit=0, month_limit=0):
    folder.mkdir(parents=True, exist_ok=True)
    at = datetime.now(timezone.utc).isoformat()
    db = database(folder / "watch.db")
    status = "Chỉ đọc dữ liệu tại máy."
    failed = False
    try:
        for path in sorted(crawl.OUT.glob("*.jsonl")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    # Bản lưu cục bộ chỉ dùng để khởi tạo. Tránh ghi đè một bản mới tải trực tiếp.
                    if row["url"] in PAGES and db.execute("SELECT 1 FROM attempts WHERE url=?", (row["url"],)).fetchone():
                        continue
                    ingest(db, row["url"], row.get("text") or body(row.get("markdown", "")), row.get("fetched_at") or at)
        if day_limit and month_limit:
            key = os.environ.get("WATERCRAWL_API_KEY")
            if not key:
                raise RuntimeError("Thiếu WATERCRAWL_API_KEY trong môi trường chạy lịch.")
            from watercrawl import WaterCrawlAPIClient
            urls = [url for url in PAGES if crawl.allowed(url)]
            url = reserve(db, urls, day_limit, month_limit, at)
            status = "Hết hạn mức hoặc chưa có nguồn được phép."
            if url:
                base = os.environ.get("WATERCRAWL_BASE_URL")
                client = WaterCrawlAPIClient(key, base_url=base) if base else WaterCrawlAPIClient(key)
                try:
                    job = client.create_crawl_request(url=url, spider_options={"page_limit": 1, "max_depth": 0},
                                                      page_options=crawl.page_options({}))
                    result = next((event["data"] for event in client.monitor_crawl_request(job["uuid"], True)
                                   if event["type"] == "result"), {})
                    payload = result.get("result") or result
                    final = (payload.get("metadata") or {}).get("url") or result.get("url") or url
                    content = body(payload.get("markdown") or "")
                    if final.rstrip("/") != url.rstrip("/") or len(content.strip()) < 100:
                        raise ValueError("Trang rỗng hoặc chuyển hướng")
                    ingest(db, url, content, at)
                    status = f"Đã cập nhật {url}"
                except Exception as exc:
                    status = f"Lỗi tải {url} ({type(exc).__name__}). Đã tính lượt."
                    failed = True
        report = {"checked_at": at, "status": status, "sources_seen": db.execute("SELECT count(*) FROM pages").fetchone()[0],
                  "signals": [dict(zip(("source", "evidence", "hypothesis", "first_seen"), r)) for r in db.execute(
                      "SELECT url,evidence,idea,at FROM signals ORDER BY at DESC,url,idea")]}
        with tempfile.NamedTemporaryFile(mode="w", dir=folder, encoding="utf-8", delete=False) as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        os.replace(f.name, folder / "ideas.json")
        print(f"{report['sources_seen']} URLs, {len(report['signals'])} signals. {folder / 'ideas.json'}")
        return int(failed)
    finally:
        db.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--daily", type=int, default=0)
    p.add_argument("--monthly", type=int, default=0)
    args = p.parse_args()
    if min(args.daily, args.monthly) < 0 or bool(args.daily) != bool(args.monthly):
        p.error("Đặt cả hai hạn mức dương hoặc cùng bằng 0.")
    raise SystemExit(run(ROOT / "data" / "research", args.daily, args.monthly))
