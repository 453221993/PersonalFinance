import os
from contextlib import asynccontextmanager
from zoneinfo import ZoneInfo

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app.database import engine, SessionLocal
from app import models
from app.config import settings
from app.auth import get_password_hash
from app.routers import auth, funds, holdings, profits, admin
from app.services.profit_calc import daily_settlement
from app.services.intraday import capture_estimate_snapshots

STATIC_DIR = os.getenv("STATIC_DIR", "/app/static")

# 创建表
models.Base.metadata.create_all(bind=engine)


def _check_production_safety():
    if settings.APP_ENV != "production":
        return
    if settings.SECRET_KEY == "change-me-in-production":
        raise RuntimeError("SECRET_KEY must be overridden in production")
    if int(os.getenv("WEB_CONCURRENCY", "1")) > 1:
        raise RuntimeError(
            "APScheduler is in-process; WEB_CONCURRENCY must be 1 to avoid duplicate firings"
        )


def init_admin():
    db = SessionLocal()
    try:
        if db.query(models.User).first() is not None:
            return
        password = settings.ADMIN_PASSWORD
        if not password:
            if settings.APP_ENV == "production":
                raise RuntimeError("ADMIN_PASSWORD must be set in production")
            password = "admin123"
            print("[WARN] ADMIN_PASSWORD not set, using dev default 'admin123'")
        admin_user = models.User(
            username=settings.ADMIN_USERNAME,
            password_hash=get_password_hash(password),
            is_admin=True,
        )
        db.add(admin_user)
        db.commit()
        print(f"Admin user '{settings.ADMIN_USERNAME}' created")
    finally:
        db.close()


def run_daily_settlement():
    db = SessionLocal()
    try:
        import asyncio
        asyncio.run(daily_settlement(db))
    finally:
        db.close()


def run_capture_snapshots():
    db = SessionLocal()
    try:
        import asyncio
        asyncio.run(capture_estimate_snapshots(db))
    finally:
        db.close()


scheduler = BackgroundScheduler(timezone=ZoneInfo("Asia/Shanghai"))
scheduler.add_job(run_daily_settlement, CronTrigger(hour=21, minute=0), id="daily_settlement")
scheduler.add_job(run_capture_snapshots, "interval", minutes=10, id="capture_snapshots")


@asynccontextmanager
async def lifespan(app: FastAPI):
    _check_production_safety()
    init_admin()
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(title="Personal Finance", lifespan=lifespan)

_origins = [o.strip() for o in settings.ALLOWED_ORIGINS.split(",") if o.strip()]
if _origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(auth.router, prefix="/api/auth")
app.include_router(funds.router, prefix="/api")
app.include_router(holdings.router, prefix="/api")
app.include_router(profits.router, prefix="/api")
app.include_router(admin.router, prefix="/api")


@app.get("/health")
def health():
    return {"status": "ok"}


if os.path.isdir(STATIC_DIR):
    _assets_dir = os.path.join(STATIC_DIR, "assets")
    if os.path.isdir(_assets_dir):
        app.mount("/assets", StaticFiles(directory=_assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        candidate = os.path.join(STATIC_DIR, full_path)
        if full_path and os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))
