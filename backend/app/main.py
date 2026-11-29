"""Điểm lắp ráp (composition root): nạp các module, gắn router, middleware dùng chung, phục vụ frontend."""
import asyncio
import importlib
import logging
import re
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.modules import ORDER
from app.shared import config, rate_limit
from app.shared.db import Base, SessionLocal, engine

log = logging.getLogger("app")
_VERSIONED_ASSET = re.compile(r"/assets/[^/]+-[A-Za-z0-9_-]{8}\.[a-z0-9]+")

# Nạp mọi module theo thứ tự phụ thuộc: đăng ký bảng (Base.metadata) và handler domain event
MODULES = {name: importlib.import_module(f"app.modules.{name}") for name in ORDER}
identity, notifications, wallet, risk, cases, assistant, demo = (MODULES[n] for n in ORDER)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if config.SECRET_KEY == "dev-only-change-me" or len(config.SECRET_KEY) < 32:
        log.warning("SECRET_KEY đang là giá trị mặc định hoặc ngắn hơn 32 ký tự. Đặt SECRET_KEY trong .env trước khi deploy.")
    notifications.bind_loop(asyncio.get_running_loop())
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.query(identity.User).count() == 0:
            demo.seed.seed(db)
        demo.migrate_dye_runs(db)
    ml = risk.ml_models
    try:  # nạp trước mô hình để lần chat đầu không chậm
        if ml.models_available():
            ml.anomaly_score({}, 1e6, 100, 1)
            ml.logreg_proba("khởi động", {}, 1e6, 100, 1)
            ml.linear_score("khởi động", {}, 1e6, 100, 1)
        ml._cnn()
    except Exception as e:  # noqa: BLE001
        log.warning("Chưa nạp được một số mô hình: %s", e)
    yield


app = FastAPI(title="ScamShield", lifespan=lifespan)
for r in (identity.router, wallet.router, *assistant.routers, *cases.routers, notifications.router, demo.router):
    app.include_router(r)


@app.middleware("http")
async def api_rate_limit(request: Request, call_next):
    """Giới hạn chung theo IP cho mọi API (chặn lạm dụng URL công khai). Không áp cho tệp tĩnh và /health."""
    path = request.url.path
    if path != "/health" and not path.startswith("/assets") and not path.startswith("/samples"):
        ip = request.client.host if request.client else "unknown"
        limit = int(config.get_config().get("security", {}).get("api_rate_per_ip_per_min", 1200))
        wait = rate_limit.hit([(f"api:ip:{ip}", limit)])
        if wait:
            return JSONResponse({"detail": f"Quá nhiều yêu cầu. Vui lòng thử lại sau {int(wait) + 1} giây."},
                                status_code=429, headers={"Retry-After": str(int(wait) + 1)})
    response = await call_next(request)
    if response.status_code in (200, 304) and _VERSIONED_ASSET.fullmatch(path):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


@app.get("/health")
def health():
    return {"status": "ok", "models": risk.ml_models.models_available()}


# Phục vụ frontend đã build (nếu có)
_dist = Path(config.ROOT) / "frontend" / "dist"
if _dist.exists():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        root = _dist.resolve()
        f = (root / path).resolve()
        # Chỉ trả tệp nằm trong dist, chặn kiểu "../../config.yaml"
        if f.is_file() and f.is_relative_to(root) and f.name != "index.html":
            return FileResponse(f)
        return FileResponse(root / "index.html", headers={"Cache-Control": "no-cache"})
