from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.metrics import metrics
from app.core.redis_client import check_redis_health
from app.database.session import get_db

router = APIRouter()


@router.get("/health/live", summary="Process liveness probe")
def health_live() -> dict[str, str]:
    return {
        "status": "alive",
        "instance_id": settings.INSTANCE_ID or metrics.instance_id,
    }


@router.get("/health/ready", summary="Dependency readiness probe")
def health_ready(db: Annotated[Session, Depends(get_db)]) -> dict:
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database readiness check failed",
        ) from exc

    redis_status = check_redis_health()
    if settings.REDIS_URL and redis_status.get("status") != "connected" and settings.APP_ENV == "production":
        # Redis is optional in degraded fallback mode, so report status clearly without breaking readiness unless DB fails.
        redis_status["degraded"] = True

    return {
        "status": "ready",
        "database": "connected",
        "redis": redis_status,
        "instance_id": settings.INSTANCE_ID or metrics.instance_id,
        "environment": settings.APP_ENV,
    }


@router.get("/health", summary="Service health")
def health(db: Annotated[Session, Depends(get_db)]) -> dict[str, str]:
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database health check failed",
        ) from exc
    return {
        "status": "ok",
        "database": "connected",
        "environment": settings.APP_ENV,
        "instance_id": settings.INSTANCE_ID or metrics.instance_id,
    }
