from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app import models  # noqa: F401
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.middleware import VaelGatewayMiddleware
from app.database.base import Base
from app.database.session import SessionLocal, engine, is_sqlite
from app.services.seed import seed_catalog
from app.websocket.orders import router as ws_router, ws_manager


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.APP_ENV == "production":
        if (
            not settings.SECRET_KEY
            or settings.SECRET_KEY == "dev-only-secret-change-in-production"
            or len(settings.SECRET_KEY) < 32
        ):
            raise RuntimeError("Production deployment requires a strong SECRET_KEY (>= 32 chars)")
        if is_sqlite:
            raise RuntimeError("Production deployment requires PostgreSQL DATABASE_URL")
        if any(host in settings.DATABASE_URL for host in ("@localhost", "@127.0.0.1")):
            raise RuntimeError("Production deployment must not use localhost as DATABASE_URL host")
    Path(settings.MEDIA_UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    if settings.APP_ENV != "test":
        if is_sqlite:
            Base.metadata.create_all(bind=engine)
        if settings.AUTO_SEED_CATALOG:
            with SessionLocal() as db:
                seed_catalog(db)
        ws_manager.start_subscriber()
    try:
        yield
    finally:
        await ws_manager.stop_subscriber()


app = FastAPI(
    title=settings.APP_NAME,
    version="0.3.0",
    docs_url="/docs" if settings.APP_ENV != "production" else None,
    redoc_url="/redoc" if settings.APP_ENV != "production" else None,
    lifespan=lifespan,
)
app.add_middleware(VaelGatewayMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "X-CSRF-Token", "Idempotency-Key"],
)

Path(settings.MEDIA_UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.MEDIA_UPLOAD_DIR), name="uploads")
app.include_router(api_router, prefix=settings.API_V1_PREFIX)
app.include_router(ws_router, prefix=settings.API_V1_PREFIX)
