"""Geospatial helpers.

All distance calculations use the Haversine great-circle formula. Simple
Euclidean latitude/longitude arithmetic is intentionally never used.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

EARTH_RADIUS_M = 6_371_008.8


def validate_coordinates(latitude: float | None, longitude: float | None) -> bool:
    """Return True when the pair is a usable WGS-84 coordinate."""
    if latitude is None or longitude is None:
        return False
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError):
        return False
    if not (math.isfinite(lat) and math.isfinite(lon)):
        return False
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres between two WGS-84 points."""
    if not validate_coordinates(lat1, lon1) or not validate_coordinates(lat2, lon2):
        raise ValueError("Invalid coordinates supplied to haversine_m")
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = phi2 - phi1
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Initial bearing in degrees [0, 360) from point 1 to point 2."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_lambda = math.radians(lon2 - lon1)
    x = math.sin(d_lambda) * math.cos(phi2)
    y = math.cos(phi1) * math.sin(phi2) - math.sin(phi1) * math.cos(phi2) * math.cos(d_lambda)
    return (math.degrees(math.atan2(x, y)) + 360.0) % 360.0


def route_cumulative_distances(waypoints: Sequence[tuple[float, float]]) -> list[float]:
    """Cumulative Haversine distance (metres) along a polyline."""
    if len(waypoints) < 2:
        raise ValueError("A route needs at least two waypoints")
    cumulative = [0.0]
    for (lat1, lon1), (lat2, lon2) in zip(waypoints, waypoints[1:]):
        cumulative.append(cumulative[-1] + haversine_m(lat1, lon1, lat2, lon2))
    return cumulative


def position_along_route(
    waypoints: Sequence[tuple[float, float]],
    cumulative: Sequence[float],
    distance_m: float,
    loop: bool = True,
) -> tuple[float, float, float]:
    """Interpolate (lat, lon, heading) at ``distance_m`` along a polyline.

    When ``loop`` is True the route wraps around; otherwise the final waypoint
    is returned once the end is reached.
    """
    if len(waypoints) < 2 or len(cumulative) != len(waypoints):
        raise ValueError("Mismatched route geometry")
    total = cumulative[-1]
    if total <= 0:
        raise ValueError("Route has zero length")
    d = distance_m % total if loop else min(max(distance_m, 0.0), total)

    # Locate the segment containing d.
    lo, hi = 0, len(cumulative) - 1
    while lo < hi - 1:
        mid = (lo + hi) // 2
        if cumulative[mid] <= d:
            lo = mid
        else:
            hi = mid
    segment_start = cumulative[lo]
    segment_length = cumulative[lo + 1] - segment_start
    ratio = 0.0 if segment_length == 0 else (d - segment_start) / segment_length
    lat1, lon1 = waypoints[lo]
    lat2, lon2 = waypoints[lo + 1]
    lat = lat1 + (lat2 - lat1) * ratio
    lon = lon1 + (lon2 - lon1) * ratio
    return lat, lon, bearing_deg(lat1, lon1, lat2, lon2)
