"""Thử truy xuất: python -m ml.knowledge.try_search "câu hỏi" ["câu hỏi 2" ...]"""
import sys

sys.path.insert(0, "backend")
from app.services import knowledge  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
for q in sys.argv[1:]:
    print(f"\n>>> {q}")
    for h in knowledge.search(q, k=3):
        print(f"  {h['score']:.3f} [{h['source']}] {h['title'][:70]}")
        print(f"        {h['text'][:160].replace(chr(10), ' ')}")
