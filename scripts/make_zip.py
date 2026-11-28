"""Đóng gói mã nguồn nộp bài (T081): loại bí mật, môi trường, dữ liệu sinh lại được; quét khóa trước khi ghi.

    python scripts/make_zip.py                 # -> dist/ScamShield-source.zip
    python scripts/make_zip.py --list          # chỉ in danh sách file sẽ đóng gói

Dừng với mã lỗi 1 nếu phát hiện khóa/bí mật trong bất kỳ file nào sẽ đóng gói.
"""
import argparse
import fnmatch
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dist" / "ScamShield-source.zip"
MAX_FILE = 20 * 1024 * 1024  # file lớn hơn: coi là dữ liệu, không đóng gói

# Thư mục bỏ qua (so với đường dẫn tương đối, dạng posix)
EXCLUDE_DIRS = [
    ".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", ".vscode", ".idea", ".playwright-cli",
    "frontend/dist", "data", "dist", "output", "uploads",
    "ml/data", "ml/data_raw", "ml/knowledge/raw",  # sinh lại được bằng script (xem README)
]
EXCLUDE_FILES = [".env", ".env.*.local", "*.pem", "*.key", "*.p12", "*.pfx", "id_rsa*", "*.db", "*.sqlite3", "*.pyc", "*.log",
                 "docs/*.mp4", "*.zip", ".DS_Store", "Thumbs.db"]
KEEP = [".env.example"]

SECRET_PATTERNS = [
    ("khóa riêng PEM", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("khóa RSA base64 (MII...)", re.compile(r"MII[A-Za-z0-9+/]{60,}")),
    ("AWS access key", re.compile(r"\b(AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("AWS secret", re.compile(r"aws_secret_access_key\s*[=:]\s*['\"]?[A-Za-z0-9/+]{40}", re.I)),
    ("WaterCrawl API key", re.compile(r"\bwc-[A-Za-z0-9]{24,}")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}")),
    ("OpenAI-style key", re.compile(r"\bsk-[A-Za-z0-9_-]{30,}")),
]
TEXT_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".json", ".jsonl", ".yaml", ".yml", ".md", ".txt", ".html", ".css", ".sh",
            ".ps1", ".toml", ".cfg", ".ini", ".example", ".csv", ""}


def excluded(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    if name in KEEP:
        return False
    parts = rel.split("/")
    for d in EXCLUDE_DIRS:
        dp = d.split("/")
        if any(parts[i:i + len(dp)] == dp for i in range(len(parts) - len(dp))):
            return True
    return any(fnmatch.fnmatch(name, p) or fnmatch.fnmatch(rel, p) for p in EXCLUDE_FILES)


def collect() -> list[Path]:
    files = []
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT).as_posix()
        if excluded(rel) or p.stat().st_size > MAX_FILE:
            continue
        files.append(p)
    return files


def scan(files: list[Path]) -> list[str]:
    hits = []
    for p in files:
        if p.suffix.lower() not in TEXT_EXT and p.name != "Caddyfile" and p.name != "Dockerfile":
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        for label, rx in SECRET_PATTERNS:
            for m in rx.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                hits.append(f"{p.relative_to(ROOT).as_posix()}:{line}: {label}")
    return hits


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    files = collect()
    must = ["README.md", ".env.example", "Dockerfile", "docker-compose.yml", "config.yaml", "backend/app/main.py",
            "ml/models/logreg.joblib", "ml/models/cnn.pt", "ml/knowledge/corpus.jsonl"]
    rels = {p.relative_to(ROOT).as_posix() for p in files}
    missing = [m for m in must if m not in rels]
    hits = scan(files)
    if args.list:
        for p in files:
            print(f"{p.stat().st_size:>10}  {p.relative_to(ROOT).as_posix()}")
    if missing:
        print("THIẾU file bắt buộc:", ", ".join(missing))
    if hits:
        print("DỪNG: phát hiện bí mật trong file sẽ đóng gói:")
        for h in hits:
            print("  " + h)
        return 1
    if missing or args.list:
        return 1 if missing else 0
    OUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in files:
            z.write(p, f"ScamShield/{p.relative_to(ROOT).as_posix()}")
    with zipfile.ZipFile(OUT) as z:
        names = z.namelist()
        bad = [n for n in names if n.endswith("/.env") or n.endswith((".pem", ".key", ".db"))]
        assert not bad, bad
        assert z.testzip() is None
    size = sum(p.stat().st_size for p in files)
    print(f"Đã tạo {OUT} ({OUT.stat().st_size / 1e6:.1f} MB nén, {size / 1e6:.1f} MB gốc, {len(files)} file). Không phát hiện bí mật.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
