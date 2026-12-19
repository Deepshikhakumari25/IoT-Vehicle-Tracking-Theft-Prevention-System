from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel

from app.models.enums import AlertType, Severity
from app.schemas.common import ORMModel


class AlertOut(ORMModel):
    id: int
    vehicle_id: str
    geofence_id: int | None
    alert_type: AlertType
    severity: Severity
    description: str
    latitude: float | None
    longitude: float | None
    is_acknowledged: bool
    acknowledged_by: int | None
    acknowledged_at: datetime | None
    details: dict[str, Any] | None
    created_at: datetime


class AlertAcknowledgeRequest(BaseModel):
    note: str | None = None
