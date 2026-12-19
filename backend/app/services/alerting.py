"""Alert creation with cooldown, notification fan-out and WebSocket events."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models.alert import Alert
from app.models.enums import NotificationChannel, Severity
from app.models.notification import Notification
from app.services.mqtt_bus import mqtt_bus
from app.services.websocket_manager import ws_manager


@dataclass
class AlertDraft:
    """A detection result proposed by a detector, not yet persisted."""

    alert_type: str
    severity: Severity
    description: str
    latitude: float | None = None
    longitude: float | None = None
    geofence_id: int | None = None
    details: dict[str, Any] = field(default_factory=dict)


def create_alert(
    db: Session,
    *,
    vehicle_id: str,
    draft: AlertDraft,
    now: datetime | None = None,
    cooldown_seconds: int = 60,
) -> Alert | None:
    """Persist an alert unless the same type fired within the cooldown window."""
    now = now or utcnow()
    if cooldown_seconds > 0:
        cutoff = now - timedelta(seconds=cooldown_seconds)
        existing = db.scalar(
            select(Alert.id)
            .where(
                Alert.vehicle_id == vehicle_id,
                Alert.alert_type == draft.alert_type,
                Alert.created_at >= cutoff,
            )
            .limit(1)
        )
        if existing is not None:
            return None

    alert = Alert(
        vehicle_id=vehicle_id,
        geofence_id=draft.geofence_id,
        alert_type=draft.alert_type,
        severity=draft.severity.value,
        description=draft.description,
        latitude=draft.latitude,
        longitude=draft.longitude,
        details=draft.details or None,
        created_at=now,
    )
    db.add(alert)
    db.flush()

    notification = Notification(
        alert_id=alert.id,
        vehicle_id=vehicle_id,
        user_id=None,
        title=f"{draft.severity.value.upper()} alert: {draft.alert_type.replace('_', ' ')}",
        message=draft.description,
        severity=draft.severity.value,
        channel=NotificationChannel.IN_APP.value,
        created_at=now,
    )
    db.add(notification)
    db.flush()
    return alert


def broadcast_alert(alert: Alert) -> None:
    payload = {
        "id": alert.id,
        "vehicle_id": alert.vehicle_id,
        "alert_type": alert.alert_type,
        "severity": alert.severity,
        "description": alert.description,
        "latitude": alert.latitude,
        "longitude": alert.longitude,
        "is_acknowledged": alert.is_acknowledged,
        "created_at": alert.created_at.isoformat() + "Z",
    }
    # Publish to the vehicle alert topic (no-op when MQTT is disabled).
    mqtt_bus.publish(f"vehicle/{alert.vehicle_id}/alerts", payload)
    ws_manager.broadcast_threadsafe({"event": "alert", "data": payload})


def severity_rank(severity: str) -> int:
    order = [s.value for s in Severity]
    try:
        return order.index(severity)
    except ValueError:
        return 0
