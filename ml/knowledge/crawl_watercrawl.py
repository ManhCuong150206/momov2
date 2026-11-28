"""Thu thập kiến thức chống lừa đảo cho LLM bằng WaterCrawl (https://github.com/watercrawl/watercrawl).

Cách chạy (từ thư mục gốc repo):
    pip install watercrawl-py pyyaml
    python -m ml.knowledge.crawl_watercrawl --check              # chỉ kiểm tra robots.txt, không cần API key
    set WATERCRAWL_API_KEY=...                                    # key của app.watercrawl.dev hoặc bản self-host
    set WATERCRAWL_BASE_URL=http://localhost/                     # bỏ qua nếu dùng bản cloud
    python -m ml.knowledge.crawl_watercrawl                       # crawl mọi nguồn
    python -m ml.knowledge.crawl_watercrawl --only momo_faq legal

Kết quả: ml/knowledge/raw/<source_id>.jsonl, mỗi dòng {url, title, source, fetched_at, markdown}.
Script tôn trọng robots.txt (kiểm tra "*", "Scrapy" và các bot AI) và bỏ qua trang bị chặn.
Nội dung thu về là DỮ LIỆU tham khảo; khi đưa vào prompt phải đặt trong khối dữ liệu như llm_client đang làm.
"""
from __future__ import annotations

import argparse
import fnmatch
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import yaml

from ml.knowledge.clean import body as clean_body
from ml.knowledge.clean import same_topic, title_of
HERE = Path(__file__).resolve().parent
SOURCES = HERE / "sources.yaml"
OUT = HERE / "raw"
# "*" và "Scrapy" (WaterCrawl chạy trên Scrapy). Thêm các bot AI: site chặn chúng là không muốn nội dung bị dùng cho AI.
AGENTS = ("*", "Scrapy", "GPTBot", "ClaudeBot", "CCBot", "Google-Extended")
UA = "Mozilla/5.0 (compatible; ScamShieldKnowledgeBot/0.1; research)"
MIN_CHARS = 200  # tính trên phần thân bài sau khi làm sạch
TOPIC_KEYWORDS = ("lừa đảo", "chuyển nhầm", "chiếm đoạt", "chiếm giữ", "hoàn trả", "giả mạo", "mạo danh", "otp", "tín dụng đen")

_robots: dict[str, "Robots | None"] = {}


class Robots:
    """robots.txt theo RFC 9309: chọn nhóm user-agent cụ thể nhất, luật khớp dài nhất thắng, Allow thắng khi bằng nhau.
    (urllib.robotparser lấy luật khớp đầu tiên, nên 'Allow: /' đứng trước sẽ che mọi 'Disallow'.)"""

    def __init__(self, text: str):
        self.groups: dict[str, list[tuple[bool, str]]] = {}
        agents: list[str] = []
        in_rules = False
        for line in text.splitlines():
            line = line.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            k, v = (x.strip() for x in line.split(":", 1))
            k = k.lower()
            if k == "user-agent":
                if in_rules:
                    agents, in_rules = [], False
                agents.append(v.lower())
                for a in agents:
                    self.groups.setdefault(a, [])
            elif k in ("allow", "disallow") and agents:
                in_rules = True
                if v:  # "Disallow:" rỗng nghĩa là cho phép tất cả
                    for a in agents:
                        self.groups[a].append((k == "allow", v))

    @staticmethod
    def _match(pattern: str, path: str) -> bool:
        rx = re.escape(pattern).replace(r"\*", ".*")
        if rx.endswith(r"\$"):
            rx = rx[:-2] + "$"
        return re.match(rx, path) is not None

    def can_fetch(self, agent: str, url: str) -> bool:
        p = urlparse(url)
        path = (p.path or "/") + (f"?{p.query}" if p.query else "")
        rules = self.groups.get(agent.lower(), self.groups.get("*", []))
        best: tuple[int, bool] = (-1, True)
        for allow, pat in rules:
            if self._match(pat, path):
                cand = (len(pat), allow)
                if cand[0] > best[0] or (cand[0] == best[0] and allow):
                    best = cand
        return best[1]


def _excluded_hosts() -> set[str]:
    data = yaml.safe_load(SOURCES.read_text(encoding="utf-8"))
    return {d.strip() for e in data.get("excluded", []) for d in e["domain"].split(",")}


def _fetch_robots(host: str) -> Robots | None:
    req = urllib.request.Request(f"https://{host}/robots.txt", headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        if 400 <= e.code < 500 and e.code not in (401, 403):
            raw = b""  # không có robots.txt: được phép (theo RFC 9309)
        else:
            print(f"  ! robots.txt của {host} trả {e.code}")
            return None
    except Exception as e:  # noqa: BLE001  (không đọc được robots: không crawl cho chắc)
        print(f"  ! không đọc được robots.txt của {host}: {e}")
        return None
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return Robots(raw.decode("utf-8", errors="replace"))


def allowed(url: str) -> bool:
    host = urlparse(url).netloc.lower()
    if any(host == d or host.endswith("." + d) for d in _excluded_hosts()):
        return False  # nguồn đã loại có chủ đích (xem 'excluded' trong sources.yaml)
    if host not in _robots:
        _robots[host] = _fetch_robots(host)
    rp = _robots[host]
    return rp is not None and all(rp.can_fetch(a, url) for a in AGENTS)


def load_sources(only: list[str] | None) -> list[dict]:
    data = yaml.safe_load(SOURCES.read_text(encoding="utf-8"))
    srcs = data["sources"]
    return [s for s in srcs if not only or s["id"] in only]


def seed_urls(src: dict) -> list[str]:
    if src["kind"] == "urls":
        return src["urls"]
    if src["kind"] == "crawl":
        return [src["url"]]
    if not src.get("domain"):
        return []  # search nhiều domain: robots.txt được kiểm tra theo từng kết quả lúc chạy
    return [f"https://{src['domain']}/"]


def check(sources: list[dict]) -> int:
    bad = 0
    for s in sources:
        for u in seed_urls(s):
            ok = allowed(u)
            bad += not ok
            print(f"[{'OK ' if ok else 'BLOCK'}] {s['id']:<14} {u}")
    return bad


def page_options(src: dict) -> dict:
    return {
        "only_main_content": True,
        "include_html": False,
        "include_links": False,
        "exclude_tags": ["nav", "footer", "aside", "script", "style", "form"],
        "wait_time": src.get("wait_time", 1000),
        "timeout": 20000,
        "locale": "vi-VN",
    }


def record(src: dict, url: str, res: dict | None) -> dict | None:
    """Chuẩn hóa một trang. Trả None (kèm lý do qua `_why`) nếu trang rỗng, lạc đề hoặc bị chuyển hướng sang trang khác."""
    if not isinstance(res, dict):
        return _why(f"API không trả kết quả ({type(res).__name__})")
    body = res.get("result") if isinstance(res.get("result"), dict) else res
    md = (body or {}).get("markdown") or ""
    meta = (body or {}).get("metadata") or {}
    final_url = meta.get("url") or meta.get("source_url") or res.get("url") or url
    if final_url != url and not allowed(final_url):
        return _why(f"chuyển hướng sang URL không được phép: {final_url}")
    text = clean_body(md)
    if len(text) < MIN_CHARS:
        return _why(f"quá ngắn sau làm sạch ({len(text)} ký tự)")
    if src["kind"] != "urls" and not relevant(text):
        return _why("không chứa từ khóa chủ đề")
    must = src.get("must_have")
    if must and not any(k in text.lower() for k in must):
        return _why(f"không nhắc tới {', '.join(must)}")
    h1 = title_of(text)
    # Trang momo.vn bị chuyển hướng nội bộ giữ <title> cũ nhưng H1 là câu hỏi khác: so hai cái để phát hiện.
    expected = meta.get("title", "") if src["kind"] == "urls" else ""  # báo chí hay đặt <title> khác H1: chỉ kiểm tra URL cố định
    if expected and h1 and not same_topic(h1, expected):
        return _why(f"nội dung khác tiêu đề trang (H1 '{h1}' / title '{expected}')")
    return {"url": url, "final_url": final_url, "title": h1 or meta.get("title", ""), "source": src["id"],
            "fetched_at": datetime.now(timezone.utc).isoformat(), "text": text, "markdown": md}


_last_reason = ""


def _why(reason: str) -> None:
    global _last_reason
    _last_reason = reason
    return None


def relevant(text: str) -> bool:
    low = text.lower()
    return sum(low.count(k) for k in TOPIC_KEYWORDS) >= 3


def reprocess(sources: list[dict]) -> int:
    """Chạy lại làm sạch và bộ lọc trên markdown đã lưu, không gọi WaterCrawl (không tốn credit)."""
    total = 0
    seen: set[str] = set()  # trùng URL giữa các nguồn: giữ ở nguồn xuất hiện trước trong sources.yaml
    for src in sources:
        f = OUT / f"{src['id']}.jsonl"
        if not f.exists():
            continue
        old = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        new = []
        for r in old:
            if _canon(r["url"]) in seen:
                print(f"  - loại {r['url']}  (trùng với nguồn khác)")
                continue
            seen.add(_canon(r["url"]))
            rec = record(src, r["url"], {"url": r.get("final_url", r["url"]),
                                         "result": {"markdown": r["markdown"], "metadata": {"title": r.get("title", "")}}})
            if rec:
                rec["fetched_at"] = r["fetched_at"]
                new.append(rec)
            else:
                print(f"  - loại {r['url']}  ({_last_reason})")
        if new:
            f.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in new), encoding="utf-8")
        else:
            f.unlink()
        print(f"== {src['id']}: {len(old)} -> {len(new)} trang")
        total += len(new)
    return total


def domain_ok(url: str, domains: list[str]) -> bool:
    """Khớp đúng domain, subdomain, hoặc mẫu fnmatch (vd. 'congan.*.gov.vn').
    Tránh lỗi endswith: 'evilbocongan.gov.vn' không được tính là 'bocongan.gov.vn'."""
    host = urlparse(url).netloc.lower().split(":")[0]
    return any(host == d or host.endswith("." + d) or ("*" in d and fnmatch.fnmatchcase(host, d)) for d in domains)


class BudgetExceeded(Exception):
    pass


# Ngân sách credit WaterCrawl cho một lượt chạy: mỗi trang scrape/crawl và mỗi lần search đều tốn credit
BUDGET = {"pages": 40, "searches": 12, "used_pages": 0, "used_searches": 0}


def _spend(kind: str, n: int = 1) -> None:
    used, cap = f"used_{kind}", BUDGET[kind]
    if BUDGET[used] + n > cap:
        raise BudgetExceeded(f"hết ngân sách {kind} ({BUDGET[used]}/{cap}). Tăng bằng --max-{kind} nếu thật sự cần.")
    BUDGET[used] += n


def scrape_one(client, src: dict, url: str) -> dict | None:
    if not allowed(url):
        print(f"  - bỏ qua (robots.txt hoặc nguồn bị loại): {url}")
        return None
    rec = None
    for attempt, extra in enumerate(({}, {"wait_time": 4000, "timeout": 45000})):  # lần 2: chờ render lâu hơn
        _spend("pages")  # mỗi lần gọi (kể cả lần thử lại) đều tốn credit
        try:
            res = client.scrape_url(url, page_options={**page_options(src), **extra})
        except Exception as e:  # noqa: BLE001
            res = None
            _why(f"lỗi scrape: {e}")
        rec = record(src, url, res)
        if rec or not _last_reason.startswith(("API không trả", "lỗi scrape")):
            break  # thành công, hoặc bị loại vì nội dung (thử lại cũng vậy)
        time.sleep(2)
    print(f"  + {url}" if rec else f"  . {url}  ({_last_reason})")
    return rec


def run_urls(client, src: dict) -> list[dict]:
    out = []
    try:
        for u in src["urls"]:
            if rec := scrape_one(client, src, u):
                out.append(rec)
            time.sleep(1)  # lịch sự với máy chủ nguồn
    except BudgetExceeded as e:
        _stop(e)
    return out


def _crawl_pages(src: dict) -> int:
    """Giữ trước số trang cho cả lượt crawl (WaterCrawl tính credit theo trang), không vượt phần ngân sách còn lại."""
    n = min(src.get("page_limit", 20), BUDGET["pages"] - BUDGET["used_pages"])
    if n <= 0:
        raise BudgetExceeded("hết ngân sách pages cho crawl")
    _spend("pages", n)
    return n


def run_crawl(client, src: dict) -> list[dict]:
    if not allowed(src["url"]):
        print(f"  - bỏ qua (robots.txt): {src['url']}")
        return []
    try:
        pages = _crawl_pages(src)
    except BudgetExceeded as e:
        _stop(e)
        return []
    req = client.create_crawl_request(
        url=src["url"],
        spider_options={
            "max_depth": src.get("max_depth", 1), "page_limit": pages,
            "concurrent_requests": src.get("concurrent_requests", 1),
            "allowed_domains": [urlparse(src["url"]).netloc],
            "include_paths": src.get("include_paths", []), "exclude_paths": src.get("exclude_paths", []),
        },
        page_options=page_options(src),
        plugin_options={},
    )
    out = []
    domains = [urlparse(src["url"]).netloc.lower()]
    for ev in client.monitor_crawl_request(req["uuid"]):
        if ev.get("type") != "result":
            continue
        data = ev["data"]
        url = data.get("url", "")
        if not url or not domain_ok(url, domains) or not allowed(url):
            continue
        if rec := record(src, url, data):
            out.append(rec)
            print(f"  + {url}")
        else:
            print(f"  . {url}  ({_last_reason})")
    return out


def _canon(url: str) -> str:
    """Chuẩn hóa để so trùng: bỏ 'www.', fragment và dấu '/' cuối."""
    p = urlparse(url)
    host = p.netloc.lower().removeprefix("www.")
    return f"{p.scheme}://{host}{p.path.rstrip('/') or '/'}" + (f"?{p.query}" if p.query else "")


def known_urls(exclude_source: str) -> set[str]:
    out = set()
    for f in OUT.glob("*.jsonl"):
        if f.stem != exclude_source:
            out |= {_canon(json.loads(l)["url"]) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()}
    return out


def run_search(client, src: dict, known: set[str] | None = None) -> list[dict]:
    # domains: danh sách domain được nhận (vd. "congan.*.gov.vn"). Mặc định chỉ `domain`.
    domains = [d.lower() for d in src.get("domains") or [src["domain"]]]
    site = f" site:{src['domain']}" if src.get("domain") else ""
    seen, out = set(known or ()), []  # known: URL đã có ở nguồn khác, không scrape lại (tránh trùng và tốn credit)
    try:
        _search_loop(client, src, domains, site, seen, out)
    except BudgetExceeded as e:
        _stop(e)
    return out


def _stop(e: Exception) -> None:
    print(f"  ! DỪNG: {e}")
    BUDGET["stop"] = True


def _search_loop(client, src, domains, site, seen, out) -> None:
    for q in src["queries"]:
        _spend("searches")
        try:
            res = client.create_search_request(
                query=q + site,
                search_options={"language": "vi", "country": "vn", "time_range": "any", "search_type": "web", "depth": "basic"},
                result_limit=src.get("result_limit", 5), sync=True, download=True,
            ) or {}
        except Exception as e:  # noqa: BLE001  (một truy vấn lỗi không bỏ cả nguồn)
            print(f"  ! search lỗi '{q}': {e}")
            continue
        # API thật trả về "result"; tài liệu WaterCrawl ghi "results". Nhận cả hai.
        hits = res.get("result") or res.get("results") or []
        if not isinstance(hits, list):
            print(f"  ! kết quả search không đúng dạng ({type(hits).__name__}), trạng thái {res.get('status')}")
            hits = []
        kept = [h for h in hits if isinstance(h, dict) and h.get("url") and domain_ok(h["url"], domains)]
        print(f"  ? '{q}': {len(hits)} kết quả, {len(kept)} đúng domain")
        for h in kept:
            url = _canon(h["url"])
            if url in seen:
                continue
            seen.add(url)
            if rec := scrape_one(client, src, url):
                out.append(rec)
            time.sleep(1)


RUNNERS = {"urls": run_urls, "crawl": run_crawl, "search": run_search}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="chỉ kiểm tra robots.txt của các nguồn")
    ap.add_argument("--only", nargs="*", help="chỉ chạy các source id này")
    ap.add_argument("--max-pages", type=int, default=40, help="tối đa số trang scrape/crawl trong lượt chạy (credit)")
    ap.add_argument("--max-searches", type=int, default=12, help="tối đa số lần search trong lượt chạy (credit)")
    ap.add_argument("--dry-run", action="store_true", help="in ước tính credit tối đa rồi dừng, không gọi API")
    ap.add_argument("--reprocess", action="store_true", help="làm sạch và lọc lại dữ liệu đã tải, không gọi API")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # console Windows mặc định cp1252
        sys.stderr.reconfigure(encoding="utf-8")
    sources = load_sources(args.only)
    BUDGET.update(pages=args.max_pages, searches=args.max_searches, used_pages=0, used_searches=0, stop=False)

    if args.check:
        return 1 if check(sources) else 0
    if args.reprocess:
        print(f"Tổng: {reprocess(sources)} trang")
        return 0
    est = estimate(sources)
    print(f"Ước tính tối đa (nếu không có giới hạn): {est['pages']} lượt scrape/trang, {est['searches']} lần search. "
          f"Giới hạn lượt này: {args.max_pages} trang, {args.max_searches} search.")
    if args.dry_run:
        return 0

    key = os.environ.get("WATERCRAWL_API_KEY")
    if not key:
        print("Thiếu WATERCRAWL_API_KEY. Lấy key ở app.watercrawl.dev hoặc trang quản trị bản self-host.", file=sys.stderr)
        return 2
    from watercrawl import WaterCrawlAPIClient

    base = os.environ.get("WATERCRAWL_BASE_URL")
    client = WaterCrawlAPIClient(key, base_url=base) if base else WaterCrawlAPIClient(key)

    OUT.mkdir(parents=True, exist_ok=True)
    total = 0
    for src in sources:
        print(f"== {src['id']} ({src['kind']})")
        try:
            if src["kind"] == "search":
                recs = run_search(client, src, known_urls(src["id"]))
            else:
                recs = RUNNERS[src["kind"]](client, src)
        except Exception as e:  # noqa: BLE001  (một nguồn lỗi không dừng cả lượt)
            print(f"  ! nguồn {src['id']} lỗi: {e}")
            continue
        if not recs:
            # Không ghi đè dữ liệu tốt của lần trước bằng file rỗng (lỗi mạng, API đổi định dạng...)
            print("  => 0 trang, giữ nguyên file cũ (nếu có)")
            continue
        with open(OUT / f"{src['id']}.jsonl", "w", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        total += len(recs)
        print(f"  => {len(recs)} trang")
        if BUDGET.get("stop"):
            break
    print(f"Tổng: {total} trang trong {OUT}. Đã dùng {BUDGET['used_pages']}/{BUDGET['pages']} trang, "
          f"{BUDGET['used_searches']}/{BUDGET['searches']} search.")
    return 0


def estimate(sources: list[dict]) -> dict:
    """Trần credit nếu chạy hết (mỗi trang có thể thử lại 1 lần)."""
    pages = searches = 0
    for s in sources:
        if s["kind"] == "urls":
            pages += 2 * len(s["urls"])
        elif s["kind"] == "crawl":
            pages += s.get("page_limit", 20)
        else:
            searches += len(s["queries"])
            pages += 2 * len(s["queries"]) * s.get("result_limit", 5)
    return {"pages": pages, "searches": searches}


if __name__ == "__main__":
    raise SystemExit(main())
