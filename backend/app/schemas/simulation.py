from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

ScenarioName = Literal[
    "normal",
    "theft",
    "gps_loss",
    "gps_restore",
    "network_disconnect",
    "network_restore",
    "ignition_tamper",
    "stop_motion",
]


class SimulationStartRequest(BaseModel):
    vehicle_id: str | None = None
    route_id: str = Field(default="sf-embarcadero")
    speed_kmh: float = Field(default=40.0, gt=0, le=200)
    simulation_speed: float = Field(default=1.0, gt=0, le=100, description="Time multiplier")
    loop: bool = True


class ScenarioRequest(BaseModel):
    scenario: ScenarioName
    vehicle_id: str | None = None
    duration_ticks: int | None = Field(default=None, ge=1, le=10_000)


class SimulationControlRequest(BaseModel):
    """Optional target for pause/resume/stop in multi-vehicle simulations."""

    vehicle_id: str | None = None


class SimulationStatusOut(BaseModel):
    state: Literal["idle", "running", "paused", "stopped"]
    vehicle_id: str | None = None
    route_id: str | None = None
    route_name: str | None = None
    speed_kmh: float | None = None
    simulation_speed: float | None = None
    tick: int = 0
    elapsed_seconds: float = 0.0
    started_at: datetime | None = None
    mode: str = "normal"
    gps_valid: bool = True
    network_connected: bool = True
    mqtt_connected: bool = False
    active_scenarios: list[str] = Field(default_factory=list)
    last_error: str | None = None
    last_message_at: datetime | None = None


class RouteOut(BaseModel):
    id: str
    name: str
    description: str
    city: str
    distance_km: float
    waypoint_count: int
