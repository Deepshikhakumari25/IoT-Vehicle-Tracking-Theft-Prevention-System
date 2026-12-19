from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class VehicleAnalytics(BaseModel):
    vehicle_id: str
    telemetry_count: int
    distance_km: float
    avg_speed_kmh: float
    max_speed_kmh: float
    trip_count: int
    total_alerts: int
    open_alerts: int
    alerts_by_severity: dict[str, int] = Field(default_factory=dict)
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None


class FleetOverview(BaseModel):
    vehicle_count: int
    online_count: int
    locked_count: int
    telemetry_count: int
    total_distance_km: float
    total_alerts: int
    unacknowledged_alerts: int
    alerts_by_severity: dict[str, int] = Field(default_factory=dict)
    active_trips: int
