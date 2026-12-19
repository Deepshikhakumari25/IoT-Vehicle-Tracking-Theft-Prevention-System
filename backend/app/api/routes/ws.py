"""Live WebSocket feed: /ws/live?token=<JWT>."""

from __future__ import annotations

import json

import jwt
from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.logging import get_logger
from app.core.security import decode_access_token
from app.models.alert import Alert
from app.models.user import User
from app.models.vehicle import Vehicle
from app.services.simulation_manager import simulation_manager
from app.services.websocket_manager import ws_manager

logger = get_logger(__name__)
router = APIRouter()


def _snapshot(db: Session) -> dict:
    vehicles = db.scalars(select(Vehicle).order_by(Vehicle.created_at)).all()
    alerts = db.scalars(select(Alert).order_by(Alert.created_at.desc()).limit(20)).all()
    return {
        "event": "snapshot",
        "data": {
            "vehicles": [
                {
                    "id": vehicle.id,
                    "name": vehicle.name,
                    "security_status": vehicle.security_status,
                    "ignition_status": vehicle.ignition_status,
                    "is_online": vehicle.is_online,
                    "latitude": vehicle.status.latitude if vehicle.status else None,
                    "longitude": vehicle.status.longitude if vehicle.status else None,
                    "speed_kmh": vehicle.status.speed_kmh if vehicle.status else 0.0,
                    "gps_valid": vehicle.status.gps_valid if vehicle.status else True,
                    "last_seen_at": (
                        vehicle.status.last_seen_at.isoformat() + "Z"
                        if vehicle.status and vehicle.status.last_seen_at
                        else None
                    ),
                }
                for vehicle in vehicles
            ],
            "simulation": simulation_manager.status().model_dump(mode="json"),
            "recent_alerts": [
                {
                    "id": alert.id,
                    "vehicle_id": alert.vehicle_id,
                    "alert_type": alert.alert_type,
                    "severity": alert.severity,
                    "description": alert.description,
                    "created_at": alert.created_at.isoformat() + "Z",
                }
                for alert in alerts
            ],
        },
    }


@router.websocket("/ws/live")
async def live_feed(
    websocket: WebSocket,
    token: str = Query(default=""),
    db: Session = Depends(get_db),
) -> None:
    try:
        payload = decode_access_token(token)
        user = db.get(User, int(payload["sub"]))
        if user is None or not user.is_active:
            raise jwt.InvalidTokenError("User not found or disabled")
    except (jwt.PyJWTError, KeyError, ValueError):
        await websocket.accept()
        await websocket.send_text(json.dumps({"event": "error", "data": {"message": "Unauthorized"}}))
        await websocket.close(code=4401)
        return

    await ws_manager.connect(websocket)
    try:
        await websocket.send_text(json.dumps(_snapshot(db), default=str))
        while True:
            message = await websocket.receive_text()
            if message.strip().lower() == "ping":
                await websocket.send_text(json.dumps({"event": "pong"}))
    except WebSocketDisconnect:
        pass
    except Exception:  # pragma: no cover - transport errors
        logger.debug("WebSocket closed unexpectedly", exc_info=True)
    finally:
        ws_manager.disconnect(websocket)
