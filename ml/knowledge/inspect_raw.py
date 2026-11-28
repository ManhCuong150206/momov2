"""Xem nhanh chất lượng dữ liệu crawl: độ dài thân bài, mật độ từ khóa, tiêu đề.

    python -m ml.knowledge.inspect_raw [source_id ...] [--full N]
"""
import argparse
import json
import sys
from pathlib import Path

from ml.knowledge.clean import body as clean_body

RAW = Path(__file__).resolve().parent / "raw"
KEYWORDS = ["lừa đảo", "chuyển nhầm", "otp", "giả mạo", "mạo danh", "chiếm giữ", "chiếm đoạt", "công an", "hoàn trả"]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("sources", nargs="*")
    ap.add_argument("--full", type=int, default=0, help="in thân bài N trang đầu mỗi nguồn")
    args = ap.parse_args()
    files = [RAW / f"{s}.jsonl" for s in args.sources] if args.sources else sorted(RAW.glob("*.jsonl"))
    for f in files:
        if not f.exists():
            print(f"== {f.stem}: chưa có dữ liệu")
            continue
        recs = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        print(f"== {f.stem}: {len(recs)} trang")
        for r in recs:
            text = r.get("text") or clean_body(r["markdown"])  # file cũ chưa có trường text
            kw = sum(text.lower().count(k) for k in KEYWORDS)
            print(f"  {len(text):>6} ký tự | từ khóa {kw:>3} | {r['title'][:80]}")
            print(f"      {r['url']}")
        for r in recs[: args.full]:
            print(f"\n----- {r['url']}\n{r.get('text') or clean_body(r['markdown'])}\n")


if __name__ == "__main__":
    main()
