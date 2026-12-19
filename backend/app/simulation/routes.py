"""Predefined virtual routes used by the simulator.

Coordinates are real street-level waypoints so the generated GPS track looks
plausible on OpenStreetMap. Distances are computed with the Haversine formula.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.services.geo import route_cumulative_distances


@dataclass(frozen=True)
class RouteDefinition:
    id: str
    name: str
    description: str
    city: str
    waypoints: tuple[tuple[float, float], ...]

    @property
    def distance_km(self) -> float:
        return route_cumulative_distances(self.waypoints)[-1] / 1000.0

    @property
    def start_point(self) -> tuple[float, float]:
        return self.waypoints[0]


ROUTES: dict[str, RouteDefinition] = {
    "sf-embarcadero": RouteDefinition(
        id="sf-embarcadero",
        name="Embarcadero Waterfront Loop",
        description="Ferry Building -> Pier 39 -> North Beach -> back to the Embarcadero",
        city="San Francisco, CA",
        waypoints=(
            (37.7955, -122.3937),
            (37.7998, -122.3974),
            (37.8047, -122.4032),
            (37.8087, -122.4098),
            (37.8075, -122.4170),
            (37.8021, -122.4187),
            (37.7983, -122.4089),
            (37.7946, -122.4010),
            (37.7930, -122.3950),
            (37.7955, -122.3937),
        ),
    ),
    "sf-golden-gate": RouteDefinition(
        id="sf-golden-gate",
        name="Golden Gate Park to Ocean Beach",
        description="Panhandle -> Golden Gate Park -> Great Highway -> Sunset loop",
        city="San Francisco, CA",
        waypoints=(
            (37.7694, -122.4862),
            (37.7699, -122.4680),
            (37.7699, -122.4530),
            (37.7692, -122.4700),
            (37.7620, -122.5100),
            (37.7520, -122.5085),
            (37.7490, -122.4950),
            (37.7540, -122.4830),
            (37.7600, -122.4740),
            (37.7650, -122.4800),
            (37.7694, -122.4862),
        ),
    ),
    "sf-mission": RouteDefinition(
        id="sf-mission",
        name="Mission District Circuit",
        description="Mission St -> Valencia -> Duboce -> Market -> Dolores -> Bernal",
        city="San Francisco, CA",
        waypoints=(
            (37.7599, -122.4148),
            (37.7648, -122.4192),
            (37.7690, -122.4268),
            (37.7640, -122.4330),
            (37.7550, -122.4270),
            (37.7510, -122.4180),
            (37.7480, -122.4090),
            (37.7520, -122.4050),
            (37.7570, -122.4080),
            (37.7599, -122.4148),
        ),
    ),
}


def list_routes() -> list[RouteDefinition]:
    return list(ROUTES.values())


def get_route(route_id: str) -> RouteDefinition:
    try:
        return ROUTES[route_id]
    except KeyError:
        raise KeyError(f"Unknown route '{route_id}'. Available: {sorted(ROUTES)}") from None
