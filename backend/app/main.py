from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import app.models  # noqa: F401
from app.api.admin import router as admin_router
from app.api.v1.auth import router as auth_router
from app.api.v1.discovery import router as discovery_router
from app.api.v1.matchmaker import router as matchmaker_router
from app.api.v1.profile import router as profile_router
from app.api.v1.public import router as public_router
from app.api.v1.social import router as social_router
from app.api.v1.store import router as store_router
from app.api.v1.vip import router as vip_router
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.seed import seed_demo_data
from app.ws.manager import ws_manager
from app.ws.router import router as ws_router

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings.ensure_dirs()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()
    await ws_manager.start()
    yield
    await ws_manager.stop()


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="喜+喜小程序（一期核心闭环：单身找对象 + 热心红娘分佣 + 自建 WebSocket 实时聊天 + 运营后台）",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

upload_path = Path(settings.UPLOAD_DIR)
upload_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(upload_path)), name="uploads")

# API v1
app.include_router(auth_router, prefix="/api/v1")
app.include_router(public_router, prefix="/api/v1")
app.include_router(profile_router, prefix="/api/v1")
app.include_router(discovery_router, prefix="/api/v1")
app.include_router(social_router, prefix="/api/v1")
app.include_router(store_router, prefix="/api/v1")
app.include_router(vip_router, prefix="/api/v1")
app.include_router(matchmaker_router, prefix="/api/v1")

# Admin Console API
app.include_router(admin_router, prefix="/api")

# Self-hosted WebSocket Chat Gateway
app.include_router(ws_router)


@app.get("/health", tags=["系统状态"])
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
        "mock_external": settings.MOCK_EXTERNAL_SERVICES,
        "online_ws_users": ws_manager.online_count(),
    }
