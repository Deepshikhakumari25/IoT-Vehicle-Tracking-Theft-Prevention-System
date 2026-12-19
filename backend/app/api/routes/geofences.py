from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.exceptions import NotFoundError, ValidationError
from app.models.enums import UserRole
from app.models.geofence import Geofence
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.common import MessageResponse
from app.schemas.geofence import GeofenceCreate, GeofenceOut, GeofenceUpdate
from app.services import geofence_service
from app.services.audit_service import record_audit

router = APIRouter(prefix="/geofences", tags=["Geofences"])


@router.get("", response_model=list[GeofenceOut], summary="List geofences")
def list_geofences(
    vehicle_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> list[GeofenceOut]:
    query = select(Geofence).order_by(Geofence.created_at)
    if vehicle_id:
        query = query.where(Geofence.vehicle_id == vehicle_id)
    return [GeofenceOut.model_validate(row) for row in db.scalars(query).all()]


@router.post(
    "",
    response_model=GeofenceOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a circular geofence for a vehicle",
)
def create_geofence(
    payload: GeofenceCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> GeofenceOut:
    if db.get(Vehicle, payload.vehicle_id) is None:
        raise NotFoundError("Vehicle", payload.vehicle_id)
    fence = Geofence(
        vehicle_id=payload.vehicle_id,
        name=payload.name,
        center_lat=payload.center_lat,
        center_lon=payload.center_lon,
        radius_m=payload.radius_m,
        hysteresis_m=payload.hysteresis_m,
        cooldown_seconds=payload.cooldown_seconds,
        is_active=payload.is_active,
    )
    db.add(fence)
    db.flush()
    record_audit(
        db,
        action="geofence.create",
        entity_type="geofence",
        entity_id=fence.id,
        user_id=current_user.id,
        details={"vehicle_id": fence.vehicle_id, "radius_m": fence.radius_m},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(fence)
    return GeofenceOut.model_validate(fence)


@router.patch("/{geofence_id}", response_model=GeofenceOut, summary="Update a geofence")
def update_geofence(
    geofence_id: int,
    payload: GeofenceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> GeofenceOut:
    fence = db.get(Geofence, geofence_id)
    if fence is None:
        raise NotFoundError("Geofence", geofence_id)
    updates = payload.model_dump(exclude_unset=True)
    radius = updates.get("radius_m", fence.radius_m)
    hysteresis = updates.get("hysteresis_m", fence.hysteresis_m)
    if hysteresis >= radius:
        raise ValidationError("hysteresis_m must be smaller than radius_m")
    for key, value in updates.items():
        setattr(fence, key, value)
    geofence_service.reset_state(fence.id)
    record_audit(
        db,
        action="geofence.update",
        entity_type="geofence",
        entity_id=fence.id,
        user_id=current_user.id,
        details=updates,
    )
    db.commit()
    db.refresh(fence)
    return GeofenceOut.model_validate(fence)


@router.delete("/{geofence_id}", response_model=MessageResponse, summary="Delete a geofence")
def delete_geofence(
    geofence_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> MessageResponse:
    fence = db.get(Geofence, geofence_id)
    if fence is None:
        raise NotFoundError("Geofence", geofence_id)
    geofence_service.reset_state(fence.id)
    db.delete(fence)
    record_audit(
        db,
        action="geofence.delete",
        entity_type="geofence",
        entity_id=geofence_id,
        user_id=current_user.id,
    )
    db.commit()
    return MessageResponse(message=f"Geofence {geofence_id} deleted")
