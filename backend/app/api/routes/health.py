from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.time import utcnow
from app.services.mqtt_service import mqtt_service
from app.services.simulation_manager import simulation_manager

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Liveness, database, MQTT and simulation status")
def health(db: Session = Depends(get_db)) -> dict:
    database = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - depends on environment
        database = f"error: {exc}"
    if not mqtt_service.enabled:
        mqtt = "disabled"
    else:
        mqtt = "connected" if mqtt_service.is_connected else "disconnected"
    return {
        "status": "ok" if database == "ok" else "degraded",
        "service": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "database": database,
        "mqtt": mqtt,
        "simulation": simulation_manager.state,
        "timestamp": utcnow().isoformat() + "Z",
    }
