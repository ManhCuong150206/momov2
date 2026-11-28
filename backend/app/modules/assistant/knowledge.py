"""Truy xuất đoạn kiến thức (RAG) cho chatbot từ ml/knowledge/corpus.jsonl.

Đoạn kiến thức chỉ giúp LLM giải thích và hướng dẫn. Nó KHÔNG tham gia tính điểm rủi ro
(điểm đã tính xong trước khi gọi hàm này). Nội dung là dữ liệu web, coi như không tin cậy.
"""
import json
import logging
import os
from functools import lru_cache
from pathlib import Path

from app.shared import config
from ml.features import normalize_text

log = logging.getLogger("knowledge")
CORPUS = Path(os.environ.get("KNOWLEDGE_CORPUS", config.ROOT / "ml" / "knowledge" / "corpus.jsonl"))
MIN_SCORE = 0.18  # đo trên corpus 27/11: câu bình thường ("tra tien com") ~0.15, câu đúng chủ đề >= 0.22
# Câu hỏi về kịch bản "chuyển nhầm" thường ngắn; thêm ngữ cảnh giao dịch để truy xuất trúng hơn
STRANGER_HINT = "nguoi la chuyen nham tien vao tai khoan doi tra lai"


@lru_cache
def _index():
    if not CORPUS.exists():
        log.info("Chưa có %s, chatbot chạy không có tài liệu tham khảo", CORPUS)
        return None
    from sklearn.feature_extraction.text import TfidfVectorizer

    rows = [json.loads(l) for l in CORPUS.read_text(encoding="utf-8").splitlines() if l.strip()]
    if not rows:
        return None
    docs = [normalize_text(f"{r['title']} {r['text']}") for r in rows]
    # n-gram ký tự trên văn bản đã bỏ dấu: chịu được người dùng gõ không dấu ("chuyen nham")
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1)
    mat = vec.fit_transform(docs)
    log.info("Nạp %d đoạn kiến thức", len(rows))
    return rows, vec, mat


def available() -> bool:
    return _index() is not None


def search(query: str, k: int = 3, stranger: bool = False) -> list[dict]:
    """Trả tối đa k đoạn liên quan nhất, mỗi URL tối đa một đoạn, kèm điểm cosine."""
    idx = _index()
    q = normalize_text(query or "")
    if stranger:
        q = f"{q} {STRANGER_HINT}"
    if idx is None or not q.strip():
        return []
    rows, vec, mat = idx
    sims = (mat @ vec.transform([q]).T).toarray().ravel()
    out, urls = [], set()
    for i in sims.argsort()[::-1]:
        if sims[i] < MIN_SCORE or len(out) >= k:
            break
        r = rows[i]
        if r["url"] in urls:
            continue
        urls.add(r["url"])
        out.append({**r, "score": round(float(sims[i]), 3)})
    return out


def sources_view(snips: list[dict]) -> list[dict]:
    return [{"title": s["title"], "url": s["url"], "source": s["source"]} for s in snips]
