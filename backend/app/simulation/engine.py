"""Deterministic virtual vehicle movement engine.

The engine advances a virtual vehicle along a route polyline at a configurable
speed. Speed variation is a deterministic sine wave (never ``random``) so tests
and demos are reproducible.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from app.core.time import utcnow
from app.models.enums import IgnitionStatus, SecurityStatus
from app.simulation.routes import RouteDefinition
from app.services.geo import position_along_route, route_cumulative_distances


@dataclass
class TelemetryFrame:
    vehicle_id: str
    latitude: float
    longitude: float
    speed_kmh: float
    heading: float
    timestamp: datetime
    gps_valid: bool
    ignition_status: str
    security_status: str
    simulation_status: str
    network_connected: bool
    message_id: str
    tick: int
    distance_travelled_m: float


@dataclass
class VehicleSimulator:
    """Stateful, deterministic movement generator."""

    vehicle_id: str
    route: RouteDefinition
    speed_kmh: float = 40.0
    simulation_speed: float = 1.0
    tick_seconds: float = 1.0
    loop: bool = True
    run_id: str = "run"
    clock: Callable[[], datetime] = utcnow
    start_distance_m: float = 0.0

    tick: int = 0
    distance_m: float = field(init=False, default=0.0)
    gps_valid: bool = True
    network_connected: bool = True
    ignition_on: bool = False
    locked: bool = False
    motion_enabled: bool = True
    mode: str = "normal"

    _last_lat: float | None = field(init=False, default=None)
    _last_lon: float | None = field(init=False, default=None)
    _last_heading: float = field(init=False, default=0.0)
    _timers: dict[str, int] = field(init=False, default_factory=dict)

    def __post_init__(self) -> None:
        self._cumulative = route_cumulative_distances(self.route.waypoints)
        self.distance_m = self.start_distance_m
        lat, lon, heading = position_along_route(
            self.route.waypoints, self._cumulative, self.distance_m, self.loop
        )
        self._last_lat, self._last_lon, self._last_heading = lat, lon, heading

    # ------------------------------------------------------------------
    # Controls
    # ------------------------------------------------------------------
    def set_security_status(self, security_status: str) -> None:
        self.locked = security_status == SecurityStatus.LOCKED.value

    def trigger_scenario(self, scenario: str, duration_ticks: int | None = None) -> None:
        """Apply a named scenario.

        Persisting scenarios (theft, ignition tamper) run until ``normal`` is
        triggered; time-boxed ones (GPS loss, network loss) auto-restore.
        """
        if scenario == "theft":
            self.locked = True
            self.ignition_on = True
            self.motion_enabled = True
            self.mode = "theft"
        elif scenario == "ignition_tamper":
            self.locked = True
            self.ignition_on = True
            self.mode = "theft"
        elif scenario == "gps_loss":
            self.gps_valid = False
            self.mode = "gps_loss"
            if duration_ticks:
                self._timers["gps_loss"] = duration_ticks
        elif scenario == "gps_restore":
            self.gps_valid = True
            self._timers.pop("gps_loss", None)
            if self.mode == "gps_loss":
                self.mode = "normal"
        elif scenario == "network_disconnect":
            self.network_connected = False
            self.mode = "network_disconnected"
            if duration_ticks:
                self._timers["network_disconnect"] = duration_ticks
        elif scenario == "network_restore":
            self.network_connected = True
            self._timers.pop("network_disconnect", None)
            if self.mode == "network_disconnected":
                self.mode = "normal"
        elif scenario == "stop_motion":
            self.motion_enabled = False
        elif scenario == "normal":
            self.gps_valid = True
            self.network_connected = True
            self.motion_enabled = True
            self.ignition_on = False
            self.mode = "normal"
            self._timers.clear()
        else:
            raise ValueError(f"Unknown scenario '{scenario}'")

    @property
    def active_scenarios(self) -> list[str]:
        active = list(self._timers)
        if self.mode != "normal":
            active.append(self.mode)
        return sorted(set(active))

    # ------------------------------------------------------------------
    # Simulation step
    # ------------------------------------------------------------------
    def _apply_timers(self) -> None:
        expired: list[str] = []
        for name in list(self._timers):
            self._timers[name] -= 1
            if self._timers[name] <= 0:
                expired.append(name)
                del self._timers[name]
        for name in expired:
            if name == "gps_loss":
                self.gps_valid = True
                if self.mode == "gps_loss":
                    self.mode = "normal"
            elif name == "network_disconnect":
                self.network_connected = True
                if self.mode == "network_disconnected":
                    self.mode = "normal"

    def current_speed_kmh(self) -> float:
        if not self.motion_enabled:
            return 0.0
        # Deterministic +/-8% variation, no randomness.
        variation = 1.0 + 0.08 * math.sin(self.tick / 7.0)
        return round(self.speed_kmh * variation, 2)

    def step(self) -> TelemetryFrame:
        self.tick += 1
        self._apply_timers()

        speed = self.current_speed_kmh()
        delta_m = (speed / 3.6) * self.tick_seconds * self.simulation_speed
        self.distance_m += delta_m

        lat, lon, heading = position_along_route(
            self.route.waypoints, self._cumulative, self.distance_m, self.loop
        )
        if self.gps_valid:
            self._last_lat, self._last_lon, self._last_heading = lat, lon, heading
        # While GPS is lost the last known fix is replayed (realistic stale fix).

        # A moving virtual vehicle has its ignition on; explicit scenario state
        # (theft/ignition tamper) can force it on even while stationary.
        moving = self.motion_enabled and speed > 0
        ignition_on = self.ignition_on or moving

        return TelemetryFrame(
            vehicle_id=self.vehicle_id,
            latitude=self._last_lat if self._last_lat is not None else lat,
            longitude=self._last_lon if self._last_lon is not None else lon,
            speed_kmh=speed,
            heading=self._last_heading,
            timestamp=self.clock(),
            gps_valid=self.gps_valid,
            ignition_status=IgnitionStatus.ON.value if ignition_on else IgnitionStatus.OFF.value,
            security_status=SecurityStatus.LOCKED.value if self.locked else SecurityStatus.UNLOCKED.value,
            simulation_status=self.mode,
            network_connected=self.network_connected,
            message_id=f"{self.run_id}-{self.tick}",
            tick=self.tick,
            distance_travelled_m=round(self.distance_m, 2),
        )
