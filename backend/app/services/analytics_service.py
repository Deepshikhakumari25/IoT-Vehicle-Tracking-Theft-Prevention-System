"""Analytics queries computed from persisted telemetry, trips and alerts."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.alert import Alert
from app.models.enums import TripStatus
from app.models.telemetry import Telemetry
from app.models.trip import Trip
from app.models.vehicle import Vehicle, VehicleStatus
from app.schemas.analytics import FleetOverview, VehicleAnalytics
from app.services.geo import haversine_m, validate_coordinates

MAX_PLAUSIBLE_SEGMENT_KM = 5.0


def _distance_km(db: Session, vehicle_id: str) -> float:
    rows = db.execute(
        select(Telemetry.latitude, Telemetry.longitude, Telemetry.gps_valid)
        .where(Telemetry.vehicle_id == vehicle_id)
        .order_by(Telemetry.timestamp, Telemetry.id)
    ).all()
    total_m = 0.0
    previous: tuple[float, float] | None = None
    for latitude, longitude, gps_valid in rows:
        if not gps_valid or not validate_coordinates(latitude, longitude):
            previous = None
            continue
        if previous is not None:
            segment = haversine_m(previous[0], previous[1], latitude, longitude)
            if segment / 1000.0 <= MAX_PLAUSIBLE_SEGMENT_KM:
                total_m += segment
        previous = (latitude, longitude)
    return round(total_m / 1000.0, 3)


def _severity_counts(db: Session, vehicle_id: str | None = None) -> dict[str, int]:
    query = select(Alert.severity, func.count(Alert.id)).group_by(Alert.severity)
    if vehicle_id is not None:
        query = query.where(Alert.vehicle_id == vehicle_id)
    rows = db.execute(query).all()
    counts = {"info": 0, "low": 0, "medium": 0, "high": 0, "critical": 0}
    for severity, count in rows:
        counts[str(severity)] = count
    return counts


def vehicle_analytics(db: Session, vehicle_id: str) -> VehicleAnalytics:
    count, first_seen, last_seen, avg_speed, max_speed = db.execute(
        select(
            func.count(Telemetry.id),
            func.min(Telemetry.timestamp),
            func.max(Telemetry.timestamp),
            func.avg(Telemetry.speed_kmh),
            func.max(Telemetry.speed_kmh),
        ).where(Telemetry.vehicle_id == vehicle_id)
    ).one()

    trip_count = (
        db.scalar(select(func.count(Trip.id)).where(Trip.vehicle_id == vehicle_id)) or 0
    )
    total_alerts = db.scalar(select(func.count(Alert.id)).where(Alert.vehicle_id == vehicle_id)) or 0
    open_alerts = (
        db.scalar(
            select(func.count(Alert.id)).where(
                Alert.vehicle_id == vehicle_id, Alert.is_acknowledged.is_(False)
            )
        )
        or 0
    )

    return VehicleAnalytics(
        vehicle_id=vehicle_id,
        telemetry_count=count or 0,
        distance_km=_distance_km(db, vehicle_id),
        avg_speed_kmh=round(float(avg_speed or 0.0), 2),
        max_speed_kmh=round(float(max_speed or 0.0), 2),
        trip_count=trip_count,
        total_alerts=total_alerts,
        open_alerts=open_alerts,
        alerts_by_severity=_severity_counts(db, vehicle_id),
        first_seen_at=first_seen,
        last_seen_at=last_seen,
    )


def fleet_overview(db: Session) -> FleetOverview:
    vehicle_count = db.scalar(select(func.count(Vehicle.id))) or 0
    online_count = db.scalar(select(func.count(Vehicle.id)).where(Vehicle.is_online.is_(True))) or 0
    locked_count = db.scalar(select(func.count(Vehicle.id)).where(Vehicle.security_status == "LOCKED")) or 0
    telemetry_count = db.scalar(select(func.count(Telemetry.id))) or 0
    distance_km = float(db.scalar(select(func.coalesce(func.sum(VehicleStatus.odometer_km), 0.0))) or 0.0)
    total_alerts = db.scalar(select(func.count(Alert.id))) or 0
    unacknowledged = (
        db.scalar(select(func.count(Alert.id)).where(Alert.is_acknowledged.is_(False))) or 0
    )
    active_trips = (
        db.scalar(select(func.count(Trip.id)).where(Trip.status == TripStatus.ACTIVE.value)) or 0
    )
    return FleetOverview(
        vehicle_count=vehicle_count,
        online_count=online_count,
        locked_count=locked_count,
        telemetry_count=telemetry_count,
        total_distance_km=round(distance_km, 3),
        total_alerts=total_alerts,
        unacknowledged_alerts=unacknowledged,
        alerts_by_severity=_severity_counts(db),
        active_trips=active_trips,
    )
