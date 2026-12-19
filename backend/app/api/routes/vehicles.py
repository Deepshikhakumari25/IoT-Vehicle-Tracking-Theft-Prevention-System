from __future__ import annotations

import csv
import io
import json
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.exceptions import ConflictError, NotFoundError
from app.core.time import ensure_utc_naive, utcnow
from app.models.alert import Alert
from app.models.enums import UserRole
from app.models.telemetry import Telemetry
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleStatus
from app.schemas.analytics import VehicleAnalytics
from app.schemas.vehicle import (
    HistoryPoint,
    HistoryResponse,
    LocationOut,
    TripOut,
    VehicleCreate,
    VehicleOut,
)
from app.services.analytics_service import vehicle_analytics
from app.services.audit_service import record_audit

router = APIRouter(prefix="/vehicles", tags=["Vehicles"])


def get_vehicle_or_404(db: Session, vehicle_id: str) -> Vehicle:
    vehicle = db.scalar(
        select(Vehicle).options(selectinload(Vehicle.status)).where(Vehicle.id == vehicle_id)
    )
    if vehicle is None:
        raise NotFoundError("Vehicle", vehicle_id)
    return vehicle


def _open_alert_counts(db: Session, vehicle_ids: list[str]) -> dict[str, int]:
    if not vehicle_ids:
        return {}
    rows = db.execute(
        select(Alert.vehicle_id, func.count(Alert.id))
        .where(Alert.vehicle_id.in_(vehicle_ids), Alert.is_acknowledged.is_(False))
        .group_by(Alert.vehicle_id)
    ).all()
    return {vehicle_id: count for vehicle_id, count in rows}


def _to_vehicle_out(vehicle: Vehicle, open_alerts: int = 0) -> VehicleOut:
    out = VehicleOut.model_validate(vehicle)
    out.open_alert_count = open_alerts
    return out


def _history_filters(
    vehicle_id: str, since: datetime | None, until: datetime | None
) -> list:
    filters = [Telemetry.vehicle_id == vehicle_id]
    if since is not None:
        filters.append(Telemetry.timestamp >= ensure_utc_naive(since))
    if until is not None:
        filters.append(Telemetry.timestamp <= ensure_utc_naive(until))
    return filters


@router.get("", response_model=list[VehicleOut], summary="List all vehicles")
def list_vehicles(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> list[VehicleOut]:
    vehicles = db.scalars(
        select(Vehicle).options(selectinload(Vehicle.status)).order_by(Vehicle.created_at)
    ).all()
    counts = _open_alert_counts(db, [v.id for v in vehicles])
    return [_to_vehicle_out(v, counts.get(v.id, 0)) for v in vehicles]


@router.post(
    "",
    response_model=VehicleOut,
    status_code=status.HTTP_201_CREATED,
    summary="Register a virtual vehicle",
)
def create_vehicle(
    payload: VehicleCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> VehicleOut:
    if db.get(Vehicle, payload.id) is not None:
        raise ConflictError(f"Vehicle '{payload.id}' already exists")
    vehicle = Vehicle(
        id=payload.id,
        name=payload.name,
        make=payload.make,
        model=payload.model,
        year=payload.year,
        plate_number=payload.plate_number,
        color=payload.color,
    )
    vehicle.status = VehicleStatus()
    db.add(vehicle)
    record_audit(
        db,
        action="vehicle.create",
        entity_type="vehicle",
        entity_id=payload.id,
        user_id=current_user.id,
        details={"name": payload.name, "plate_number": payload.plate_number},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(vehicle)
    return _to_vehicle_out(vehicle)


@router.get("/{vehicle_id}", response_model=VehicleOut, summary="Vehicle details")
def get_vehicle(
    vehicle_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> VehicleOut:
    vehicle = get_vehicle_or_404(db, vehicle_id)
    counts = _open_alert_counts(db, [vehicle_id])
    return _to_vehicle_out(vehicle, counts.get(vehicle_id, 0))


@router.get(
    "/{vehicle_id}/location",
    response_model=LocationOut,
    summary="Latest known position and online state",
)
def get_location(
    vehicle_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> LocationOut:
    vehicle = get_vehicle_or_404(db, vehicle_id)
    status = vehicle.status
    last_seen = status.last_seen_at if status else None
    stale = (
        last_seen is None
        or (utcnow() - ensure_utc_naive(last_seen)).total_seconds()
        > settings.telemetry_stale_seconds
    )
    return LocationOut(
        vehicle_id=vehicle.id,
        latitude=status.latitude if status else None,
        longitude=status.longitude if status else None,
        speed_kmh=status.speed_kmh if status else 0.0,
        heading=status.heading if status else 0.0,
        gps_valid=status.gps_valid if status else True,
        ignition_status=vehicle.ignition_status,
        security_status=vehicle.security_status,
        is_online=vehicle.is_online,
        last_seen_at=last_seen,
        stale=stale,
    )


@router.get(
    "/{vehicle_id}/history",
    response_model=HistoryResponse,
    summary="Route history (raw GPS samples)",
)
def get_history(
    vehicle_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
    limit: int = Query(default=200, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    since: datetime | None = Query(default=None),
    until: datetime | None = Query(default=None),
) -> HistoryResponse:
    get_vehicle_or_404(db, vehicle_id)
    filters = _history_filters(vehicle_id, since, until)
    total = db.scalar(select(func.count(Telemetry.id)).where(*filters)) or 0
    rows = db.scalars(
        select(Telemetry)
        .where(*filters)
        .order_by(Telemetry.timestamp.desc(), Telemetry.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    points = [HistoryPoint.model_validate(row) for row in rows]
    points.reverse()  # return chronologically for easy polyline rendering
    return HistoryResponse(vehicle_id=vehicle_id, points=points, total=total)


@router.get(
    "/{vehicle_id}/analytics",
    response_model=VehicleAnalytics,
    summary="Per-vehicle analytics",
)
def get_vehicle_analytics(
    vehicle_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> VehicleAnalytics:
    get_vehicle_or_404(db, vehicle_id)
    return vehicle_analytics(db, vehicle_id)


@router.get(
    "/{vehicle_id}/trips",
    response_model=list[TripOut],
    summary="Recorded trips for a vehicle",
)
def list_trips(
    vehicle_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[TripOut]:
    get_vehicle_or_404(db, vehicle_id)
    rows = db.scalars(
        select(Trip)
        .where(Trip.vehicle_id == vehicle_id)
        .order_by(Trip.started_at.desc(), Trip.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [TripOut.model_validate(row) for row in rows]


@router.get(
    "/{vehicle_id}/history/export",
    summary="Export route history as GeoJSON or CSV",
    response_class=Response,
)
def export_history(
    vehicle_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
    format: Literal["geojson", "csv"] = Query(default="geojson"),
    since: datetime | None = Query(default=None),
    until: datetime | None = Query(default=None),
    limit: int = Query(default=10_000, ge=1, le=20_000),
) -> Response:
    get_vehicle_or_404(db, vehicle_id)
    points = db.scalars(
        select(Telemetry)
        .where(*_history_filters(vehicle_id, since, until))
        .order_by(Telemetry.timestamp, Telemetry.id)
        .limit(limit)
    ).all()

    if format == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "timestamp",
                "latitude",
                "longitude",
                "speed_kmh",
                "heading",
                "gps_valid",
                "ignition_status",
                "security_status",
                "simulation_status",
                "message_id",
            ]
        )
        for point in points:
            writer.writerow(
                [
                    point.timestamp.isoformat(),
                    point.latitude,
                    point.longitude,
                    point.speed_kmh,
                    point.heading,
                    point.gps_valid,
                    point.ignition_status,
                    point.security_status,
                    point.simulation_status,
                    point.message_id,
                ]
            )
        return Response(
            content=buffer.getvalue(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{vehicle_id}-history.csv"'},
        )

    features: list[dict] = []
    if points:
        features.append(
            {
                "type": "Feature",
                "geometry": {
                    "type": "LineString",
                    "coordinates": [[point.longitude, point.latitude] for point in points],
                },
                "properties": {"vehicle_id": vehicle_id, "point_count": len(points)},
            }
        )
        for point in points:
            features.append(
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "Point",
                        "coordinates": [point.longitude, point.latitude],
                    },
                    "properties": {
                        "timestamp": point.timestamp.isoformat() + "Z",
                        "speed_kmh": point.speed_kmh,
                        "gps_valid": point.gps_valid,
                        "ignition_status": point.ignition_status,
                        "security_status": point.security_status,
                        "simulation_status": point.simulation_status,
                    },
                }
            )
    collection = {
        "type": "FeatureCollection",
        "features": features,
    }
    return Response(
        content=json.dumps(collection),
        media_type="application/geo+json",
        headers={"Content-Disposition": f'attachment; filename="{vehicle_id}-history.geojson"'},
    )
