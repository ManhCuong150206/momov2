"""Cắt dữ liệu crawl (ml/knowledge/raw/*.jsonl) thành đoạn ngắn cho bước truy xuất của chatbot.

    python -m ml.knowledge.build_corpus

Kết quả: ml/knowledge/corpus.jsonl, mỗi dòng {id, source, url, title, text}. File này được copy vào image Docker;
thư mục raw/ thì không (chứa markdown thô, lớn và còn menu).
"""
import json
import re
import sys
from pathlib import Path

from ml.knowledge.clean import neutralize

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"
OUT = HERE / "corpus.jsonl"
MAX_CHARS = 700  # một đoạn vừa đủ ý, 3 đoạn vẫn ngắn khi đưa vào prompt
MIN_CHARS = 120
# bỏ đoạn kể chuyện thành tích/tuyên truyền, giữ đoạn có hướng dẫn hoặc mô tả thủ đoạn
USEFUL = re.compile(r"lừa đảo|chuyển nhầm|chuyển khoản nhầm|hoàn trả|chiếm giữ|otp|mã qr|đường link|giả danh|giả mạo|"
                    r"mạo danh|tín dụng đen|ngân hàng|công an|tra soát|không cung cấp|tuyệt đối|cảnh giác|khuyến cáo", re.I)


def paragraphs(text: str) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n|\n(?=\*\*|#)", text) if p.strip()]
    out = []
    for p in paras:
        # bỏ dòng tiêu đề (đã nằm trong trường title), giữ phần thân phía sau nó
        p = "\n".join(l for l in p.splitlines() if not l.lstrip().startswith("#"))
        p = re.sub(r"[*_]{1,3}", "", p)  # bỏ định dạng markdown đậm/nghiêng
        p = re.sub(r"[ \t]+", " ", p).strip()
        if p:
            out.append(p)
    return out


def chunks(text: str) -> list[str]:
    """Gộp các đoạn liền nhau tới MAX_CHARS; đoạn quá dài thì cắt theo câu."""
    res, cur = [], ""
    for p in paragraphs(text):
        pieces = [p] if len(p) <= MAX_CHARS else re.split(r"(?<=[.!?…])\s+", p)
        for s in pieces:
            if cur and len(cur) + len(s) + 1 > MAX_CHARS:
                res.append(cur)
                cur = ""
            cur = f"{cur}\n{s}".strip() if cur else s[:MAX_CHARS * 2]
    if cur:
        res.append(cur)
    return [c for c in res if len(c) >= MIN_CHARS and USEFUL.search(c)]


def build() -> list[dict]:
    rows, seen = [], set()
    for f in sorted(RAW.glob("*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            text = r.get("text") or ""
            for i, c in enumerate(chunks(text)):
                key = re.sub(r"\W+", "", c.lower())[:200]
                if key in seen:  # nhiều báo đăng lại cùng một khuyến cáo
                    continue
                seen.add(key)
                rows.append({"id": f"{r['source']}:{len(rows)}", "source": r["source"], "url": r["url"],
                             "title": neutralize(r.get("title", ""))[:200], "text": neutralize(c)})
    return rows


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    rows = build()
    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    by_src: dict[str, int] = {}
    for r in rows:
        by_src[r["source"]] = by_src.get(r["source"], 0) + 1
    print(f"{len(rows)} đoạn -> {OUT}")
    for s, n in sorted(by_src.items()):
        print(f"  {s}: {n}")


if __name__ == "__main__":
    main()
