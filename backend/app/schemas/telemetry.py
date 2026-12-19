from __future__ import annotations

import math
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import IgnitionStatus, SecurityStatus
from app.schemas.common import ORMModel


class TelemetryPayload(BaseModel):
    """MQTT/API telemetry contract published by the virtual vehicle.

    ``speed`` is expressed in km/h. ``message_id`` makes ingestion idempotent;
    when omitted the backend derives one from the payload content.
    """

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    vehicle_id: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)
    speed: float = Field(ge=0, le=400, allow_inf_nan=False)
    timestamp: datetime
    gps_valid: bool = True
    ignition_status: IgnitionStatus = IgnitionStatus.OFF
    security_status: SecurityStatus = SecurityStatus.UNLOCKED
    simulation_status: str = Field(default="normal", max_length=32)
    heading: float = Field(default=0.0, ge=0.0, lt=360.0, allow_inf_nan=False)
    network_connected: bool = True
    message_id: str | None = Field(default=None, max_length=64)

    @field_validator("latitude", "longitude")
    @classmethod
    def _finite_coordinate(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Coordinate must be a finite number")
        return value

    @field_validator("timestamp")
    @classmethod
    def _timestamp_not_future_by_years(cls, value: datetime) -> datetime:
        # Guard against obvious sensor clock garbage (e.g. year 2100) while
        # keeping deterministic replay timestamps possible.
        if value.year < 2000 or value.year > 2100:
            raise ValueError("Timestamp is outside the supported range (2000-2100)")
        return value


class TelemetryOut(ORMModel):
    id: int
    vehicle_id: str
    message_id: str
    latitude: float
    longitude: float
    speed_kmh: float
    heading: float
    timestamp: datetime
    gps_valid: bool
    ignition_status: IgnitionStatus
    security_status: SecurityStatus
    simulation_status: str
    network_connected: bool
    source: str
    created_at: datetime


class IngestResponse(BaseModel):
    accepted: bool
    duplicate: bool = False
    telemetry_id: int | None = None
    alerts_created: int = 0
