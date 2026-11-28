import os
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp) / 'test.db'}"
os.environ["SECRET_KEY"] = "test-secret"

import pytest  # noqa: E402

import app.main  # noqa: E402,F401  (nạp mọi module: đủ bảng trong Base.metadata và handler domain event)
from app.modules.demo import seed as seed_mod  # noqa: E402
from app.shared.db import SessionLocal  # noqa: E402


@pytest.fixture()
def db():
    from app.modules.identity import login_guard
    from app.shared import rate_limit

    rate_limit.reset()
    login_guard.reset()  # bộ đếm tần suất là trạng thái toàn cục: mỗi test bắt đầu sạch
    seed_mod.reset_schema()
    with SessionLocal() as session:
        seed_mod.seed(session)
        yield session


@pytest.fixture()
def client(db):
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app)


def login(client, username, password=seed_mod.DEMO_PASSWORD):
    r = client.post("/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
