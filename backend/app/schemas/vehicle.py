from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.enums import IgnitionStatus, SecurityStatus
from app.schemas.common import ORMModel


class VehicleStatusOut(ORMModel):
    latitude: float | None
    longitude: float | None
    speed_kmh: float
    heading: float
    gps_valid: bool
    ignition_status: IgnitionStatus
    security_status: SecurityStatus
    simulation_status: str
    network_connected: bool
    odometer_km: float
    last_seen_at: datetime | None


class VehicleOut(ORMModel):
    id: str
    name: str
    make: str
    model: str
    year: int
    plate_number: str
    color: str
    security_status: SecurityStatus
    ignition_status: IgnitionStatus
    is_online: bool
    created_at: datetime
    updated_at: datetime
    status: VehicleStatusOut | None = None
    open_alert_count: int = 0


class VehicleCreate(BaseModel):
    id: str = Field(min_length=3, max_length=32, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=120)
    make: str = Field(default="Simulated", max_length=60)
    model: str = Field(default="Virtual EV", max_length=60)
    year: int = Field(default=2024, ge=1990, le=2100)
    plate_number: str = Field(min_length=2, max_length=20)
    color: str = Field(default="Silver", max_length=30)

    @field_validator("id")
    @classmethod
    def _normalise_id(cls, value: str) -> str:
        return value.strip().upper()


class LocationOut(BaseModel):
    vehicle_id: str
    latitude: float | None
    longitude: float | None
    speed_kmh: float
    heading: float
    gps_valid: bool
    ignition_status: IgnitionStatus
    security_status: SecurityStatus
    is_online: bool
    last_seen_at: datetime | None
    stale: bool


class HistoryPoint(ORMModel):
    id: int
    latitude: float
    longitude: float
    speed_kmh: float
    heading: float
    timestamp: datetime
    gps_valid: bool
    ignition_status: IgnitionStatus
    security_status: SecurityStatus
    simulation_status: str


class HistoryResponse(BaseModel):
    vehicle_id: str
    points: list[HistoryPoint]
    total: int


class TripOut(ORMModel):
    id: int
    vehicle_id: str
    status: str
    started_at: datetime
    ended_at: datetime | None
    start_lat: float | None
    start_lon: float | None
    end_lat: float | None
    end_lon: float | None
    distance_km: float
    max_speed_kmh: float
    avg_speed_kmh: float
