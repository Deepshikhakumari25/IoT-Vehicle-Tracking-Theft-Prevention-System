"""Geofencing engine based on the Haversine formula.

Each fence keeps an in-memory inside/outside latch with hysteresis so a
vehicle hovering around the boundary does not generate alert storms. The
latch is re-armed once the vehicle is clearly back inside the fence.
"""

from __future__ import annotations

import threading
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.time import ensure_utc_naive, utcnow
from app.models.enums import AlertType, Severity
from app.models.geofence import Geofence
from app.models.telemetry import Telemetry
from app.services.alerting import AlertDraft
from app.services.geo import haversine_m, validate_coordinates

# geofence_id -> True when the vehicle is latched outside the fence.
_outside_state: dict[int, bool] = {}
_state_lock = threading.Lock()


def reset_state(geofence_id: int | None = None) -> None:
    """Clear latch state (used by tests or when a fence is reconfigured)."""
    with _state_lock:
        if geofence_id is None:
            _outside_state.clear()
        else:
            _outside_state.pop(geofence_id, None)


def is_latched_outside(geofence_id: int) -> bool:
    with _state_lock:
        return _outside_state.get(geofence_id, False)


def evaluate_geofences(
    db: Session,
    telemetry: Telemetry,
    *,
    now: datetime | None = None,
    stale_seconds: int | None = None,
) -> list[AlertDraft]:
    """Return geofence-exit alert drafts for a telemetry sample.

    Invalid coordinates, invalid GPS fixes and stale readings are ignored.
    """
    if not telemetry.gps_valid:
        return []
    if not validate_coordinates(telemetry.latitude, telemetry.longitude):
        return []

    now = now or utcnow()
    stale_after = settings.telemetry_stale_seconds if stale_seconds is None else stale_seconds
    age = (now - ensure_utc_naive(telemetry.timestamp)).total_seconds()
    if age > stale_after:
        return []

    fences = db.scalars(
        select(Geofence).where(
            Geofence.vehicle_id == telemetry.vehicle_id,
            Geofence.is_active.is_(True),
        )
    ).all()

    drafts: list[AlertDraft] = []
    for fence in fences:
        distance = haversine_m(
            fence.center_lat, fence.center_lon, telemetry.latitude, telemetry.longitude
        )
        with _state_lock:
            outside = _outside_state.get(fence.id, False)
            if not outside and distance > fence.radius_m:
                _outside_state[fence.id] = True
                outside = True
                breached = True
            else:
                breached = False
                if outside and distance < fence.radius_m - fence.hysteresis_m:
                    _outside_state[fence.id] = False
        if breached:
            drafts.append(
                AlertDraft(
                    alert_type=AlertType.GEOFENCE_EXIT.value,
                    severity=Severity.HIGH,
                    description=(
                        f"Vehicle {telemetry.vehicle_id} left geofence '{fence.name}' "
                        f"({distance:.0f} m from centre, radius {fence.radius_m:.0f} m)"
                    ),
                    latitude=telemetry.latitude,
                    longitude=telemetry.longitude,
                    geofence_id=fence.id,
                    details={
                        "distance_m": round(distance, 1),
                        "radius_m": fence.radius_m,
                        "geofence_name": fence.name,
                    },
                )
            )
    return drafts
