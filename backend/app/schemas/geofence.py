from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMModel


class GeofenceCreate(BaseModel):
    vehicle_id: str
    name: str = Field(default="Home geofence", min_length=2, max_length=120)
    center_lat: float = Field(ge=-90, le=90)
    center_lon: float = Field(ge=-180, le=180)
    radius_m: float = Field(default=200.0, gt=10, le=50_000)
    hysteresis_m: float = Field(default=25.0, ge=0, le=5_000)
    cooldown_seconds: int = Field(default=60, ge=0, le=86_400)
    is_active: bool = True

    @model_validator(mode="after")
    def _hysteresis_smaller_than_radius(self) -> GeofenceCreate:
        if self.hysteresis_m >= self.radius_m:
            raise ValueError("hysteresis_m must be smaller than radius_m")
        return self


class GeofenceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    center_lat: float | None = Field(default=None, ge=-90, le=90)
    center_lon: float | None = Field(default=None, ge=-180, le=180)
    radius_m: float | None = Field(default=None, gt=10, le=50_000)
    hysteresis_m: float | None = Field(default=None, ge=0, le=5_000)
    cooldown_seconds: int | None = Field(default=None, ge=0, le=86_400)
    is_active: bool | None = None


class GeofenceOut(ORMModel):
    id: int
    vehicle_id: str
    name: str
    center_lat: float
    center_lon: float
    radius_m: float
    hysteresis_m: float
    cooldown_seconds: int
    is_active: bool
    created_at: datetime
    updated_at: datetime
