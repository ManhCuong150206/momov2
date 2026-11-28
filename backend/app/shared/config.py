"""Cấu hình: đọc config.yaml và biến môi trường."""
import os
import sys
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # để import được gói `ml`
MODELS_DIR = Path(os.environ.get("MODELS_DIR", ROOT / "ml" / "models"))
UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", ROOT / "data" / "uploads"))


@lru_cache
def get_config() -> dict:
    path = Path(os.environ.get("CONFIG_PATH", ROOT / "config.yaml"))
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{ROOT / 'data' / 'scamshield.db'}")
