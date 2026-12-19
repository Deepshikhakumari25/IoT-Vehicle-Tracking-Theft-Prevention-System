from __future__ import annotations

from datetime import datetime

from app.models.enums import NotificationChannel, Severity
from app.schemas.common import ORMModel


class NotificationOut(ORMModel):
    id: int
    alert_id: int | None
    vehicle_id: str
    user_id: int | None
    title: str
    message: str
    severity: Severity
    channel: NotificationChannel
    is_read: bool
    created_at: datetime
