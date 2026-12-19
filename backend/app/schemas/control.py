from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import CommandStatus, CommandType
from app.schemas.common import ORMModel


class ControlRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class ControlCommandOut(ORMModel):
    id: int
    vehicle_id: str
    command: CommandType
    status: CommandStatus
    requested_by: int | None
    reason: str | None
    created_at: datetime
    acknowledged_at: datetime | None


class ControlResult(BaseModel):
    command: ControlCommandOut
    vehicle_id: str
    security_status: str
    mqtt_published: bool
    message: str
