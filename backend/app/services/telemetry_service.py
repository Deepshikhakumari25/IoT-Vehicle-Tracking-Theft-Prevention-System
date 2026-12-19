"""Telemetry ingestion pipeline.

One validated sample flows through:
    validation -> duplicate protection -> persistence -> vehicle state update
    -> geofence engine -> theft detection -> alert/notification creation
    -> trip tracking -> WebSocket fan-out
"""

from __future__ import annotations

import hashlib
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.core.time import ensure_utc_naive, utcnow
from app.models.enums import IgnitionStatus, TripStatus
from app.models.telemetry import Telemetry
from app.models.trip import Trip
from app.models.vehicle import Vehicle, VehicleStatus
from app.schemas.telemetry import IngestResponse, TelemetryPayload
from app.services import geofence_service, theft_detection
from app.services.alerting import broadcast_alert, create_alert
from app.services.geo import haversine_m, validate_coordinates
from app.services.theft_detection import StatusSnapshot
from app.services.websocket_manager import ws_manager

logger = get_logger(__name__)

# A GPS jump longer than this between two consecutive samples is treated as a
# teleport / bad fix rather than real movement, and is excluded from distance.
MAX_PLAUSIBLE_SEGMENT_KM = 5.0


def derive_message_id(payload: TelemetryPayload) -> str:
    canonical = "|".join(
        [
            payload.vehicle_id,
            ensure_utc_naive(payload.timestamp).isoformat(),
            f"{payload.latitude:.6f}",
            f"{payload.longitude:.6f}",
            f"{payload.speed:.2f}",
        ]
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:40]


def _get_active_trip(db: Session, vehicle_id: str) -> Trip | None:
    return db.scalar(
        select(Trip)
        .where(Trip.vehicle_id == vehicle_id, Trip.status == TripStatus.ACTIVE.value)
        .order_by(Trip.id.desc())
        .limit(1)
    )


def _update_trip(
    db: Session,
    telemetry: Telemetry,
    segment_m: float,
) -> None:
    trip = _get_active_trip(db, telemetry.vehicle_id)
    ignition_on = telemetry.ignition_status == IgnitionStatus.ON.value
    moving = telemetry.speed_kmh > 0.5

    if trip is None:
        if ignition_on and moving:
            db.add(
                Trip(
                    vehicle_id=telemetry.vehicle_id,
                    status=TripStatus.ACTIVE.value,
                    started_at=telemetry.timestamp,
                    start_lat=telemetry.latitude,
                    start_lon=telemetry.longitude,
                    end_lat=telemetry.latitude,
                    end_lon=telemetry.longitude,
                    max_speed_kmh=telemetry.speed_kmh,
                )
            )
        return

    trip.distance_km += segment_m / 1000.0
    trip.max_speed_kmh = max(trip.max_speed_kmh, telemetry.speed_kmh)
    trip.end_lat = telemetry.latitude
    trip.end_lon = telemetry.longitude
    duration_hours = (telemetry.timestamp - trip.started_at).total_seconds() / 3600.0
    if duration_hours > 0:
        trip.avg_speed_kmh = trip.distance_km / duration_hours
    if not ignition_on:
        _complete_trip(trip, telemetry.timestamp)


def _complete_trip(trip: Trip, ended_at: datetime) -> None:
    trip.status = TripStatus.COMPLETED.value
    trip.ended_at = ended_at
    duration_hours = (ended_at - trip.started_at).total_seconds() / 3600.0
    if duration_hours > 0 and trip.distance_km > 0:
        trip.avg_speed_kmh = trip.distance_km / duration_hours


def finalize_active_trip(db: Session, vehicle_id: str, ended_at: datetime | None = None) -> None:
    """Close an active trip when simulation stops."""
    trip = _get_active_trip(db, vehicle_id)
    if trip is not None:
        _complete_trip(trip, ended_at or utcnow())
        db.commit()


def ingest_telemetry(
    db: Session,
    payload: TelemetryPayload,
    *,
    source: str = "mqtt",
    now: datetime | None = None,
) -> IngestResponse:
    """Validate, de-duplicate and persist one telemetry sample."""
    now = now or utcnow()
    vehicle = db.get(Vehicle, payload.vehicle_id)
    if vehicle is None:
        raise NotFoundError("Vehicle", payload.vehicle_id)

    message_id = payload.message_id or derive_message_id(payload)
    existing_id = db.scalar(select(Telemetry.id).where(Telemetry.message_id == message_id))
    if existing_id is not None:
        return IngestResponse(accepted=False, duplicate=True, telemetry_id=existing_id)

    timestamp = ensure_utc_naive(payload.timestamp)
    status = vehicle.status
    if status is None:
        status = VehicleStatus(vehicle_id=vehicle.id)
        db.add(status)
        db.flush()

    previous = StatusSnapshot(
        latitude=status.latitude,
        longitude=status.longitude,
        gps_valid=status.gps_valid,
        ignition_status=status.ignition_status,
        security_status=status.security_status,
        network_connected=status.network_connected,
        gps_invalid_streak=status.gps_invalid_streak,
    )

    segment_m = 0.0
    if (
        payload.gps_valid
        and previous.gps_valid
        and validate_coordinates(previous.latitude, previous.longitude)
        and validate_coordinates(payload.latitude, payload.longitude)
    ):
        candidate = haversine_m(
            previous.latitude, previous.longitude, payload.latitude, payload.longitude
        )
        if candidate / 1000.0 <= MAX_PLAUSIBLE_SEGMENT_KM:
            segment_m = candidate

    telemetry = Telemetry(
        vehicle_id=payload.vehicle_id,
        message_id=message_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        speed_kmh=payload.speed,
        heading=payload.heading,
        timestamp=timestamp,
        gps_valid=payload.gps_valid,
        ignition_status=payload.ignition_status.value,
        security_status=payload.security_status.value,
        simulation_status=payload.simulation_status,
        network_connected=payload.network_connected,
        source=source,
    )
    db.add(telemetry)

    # Update current vehicle + status snapshot.
    vehicle.is_online = True
    vehicle.ignition_status = payload.ignition_status.value
    vehicle.security_status = payload.security_status.value
    status.latitude = payload.latitude
    status.longitude = payload.longitude
    status.speed_kmh = payload.speed
    status.heading = payload.heading
    status.gps_valid = payload.gps_valid
    status.ignition_status = payload.ignition_status.value
    status.security_status = payload.security_status.value
    status.simulation_status = payload.simulation_status
    status.network_connected = payload.network_connected
    status.gps_invalid_streak = 0 if payload.gps_valid else previous.gps_invalid_streak + 1
    status.odometer_km += segment_m / 1000.0
    status.last_seen_at = timestamp

    drafts = geofence_service.evaluate_geofences(db, telemetry, now=now)
    drafts.extend(theft_detection.evaluate_theft_indicators(telemetry, previous))

    created_alerts = []
    for draft in drafts:
        alert = create_alert(
            db,
            vehicle_id=payload.vehicle_id,
            draft=draft,
            now=now,
            cooldown_seconds=settings.alert_cooldown_seconds,
        )
        if alert is not None:
            created_alerts.append(alert)

    _update_trip(db, telemetry, segment_m)

    try:
        db.commit()
    except IntegrityError:
        # Concurrent duplicate (MQTT retry / QoS 1 redelivery).
        db.rollback()
        existing_id = db.scalar(select(Telemetry.id).where(Telemetry.message_id == message_id))
        return IngestResponse(accepted=False, duplicate=True, telemetry_id=existing_id)

    for alert in created_alerts:
        broadcast_alert(alert)

    ws_manager.broadcast_threadsafe(
        {
            "event": "telemetry",
            "data": {
                "vehicle_id": payload.vehicle_id,
                "latitude": payload.latitude,
                "longitude": payload.longitude,
                "speed_kmh": payload.speed,
                "heading": payload.heading,
                "gps_valid": payload.gps_valid,
                "ignition_status": payload.ignition_status.value,
                "security_status": payload.security_status.value,
                "simulation_status": payload.simulation_status,
                "network_connected": payload.network_connected,
                "timestamp": timestamp.isoformat() + "Z",
            },
        }
    )

    return IngestResponse(
        accepted=True,
        duplicate=False,
        telemetry_id=telemetry.id,
        alerts_created=len(created_alerts),
    )
