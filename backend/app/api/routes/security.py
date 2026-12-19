from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import require_roles
from app.core.exceptions import NotFoundError
from app.core.time import utcnow
from app.models.control_command import ControlCommand
from app.models.enums import CommandStatus, CommandType, SecurityStatus, UserRole
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.control import ControlCommandOut, ControlRequest, ControlResult
from app.services.audit_service import record_audit
from app.services.mqtt_service import mqtt_service
from app.services.simulation_manager import simulation_manager
from app.services.websocket_manager import ws_manager

router = APIRouter(prefix="/vehicles", tags=["Security controls"])


def _execute_control(
    db: Session,
    *,
    vehicle_id: str,
    command: CommandType,
    payload: ControlRequest,
    current_user: User,
    request: Request,
) -> ControlResult:
    vehicle = db.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise NotFoundError("Vehicle", vehicle_id)

    new_status = (
        SecurityStatus.LOCKED if command == CommandType.LOCK else SecurityStatus.UNLOCKED
    )
    control = ControlCommand(
        vehicle_id=vehicle.id,
        command=command.value,
        status=CommandStatus.ACKNOWLEDGED.value,
        requested_by=current_user.id,
        reason=payload.reason,
        acknowledged_at=utcnow(),
    )
    db.add(control)
    vehicle.security_status = new_status.value
    if vehicle.status is not None:
        vehicle.status.security_status = new_status.value
    record_audit(
        db,
        action=f"vehicle.control.{command.value.lower()}",
        entity_type="vehicle",
        entity_id=vehicle.id,
        user_id=current_user.id,
        details={"reason": payload.reason, "simulated": True},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(control)

    mqtt_published = mqtt_service.publish(
        f"{settings.mqtt_topic_prefix}/{vehicle.id}/control",
        {
            "command": command.value,
            "vehicle_id": vehicle.id,
            "requested_by": current_user.email,
            "reason": payload.reason,
            "timestamp": utcnow().isoformat() + "Z",
            "simulated": True,
        },
    )
    simulation_manager.set_security_status(vehicle.id, new_status.value)
    ws_manager.broadcast_threadsafe(
        {
            "event": "vehicle_control",
            "data": {
                "vehicle_id": vehicle.id,
                "command": command.value,
                "security_status": new_status.value,
                "simulated": True,
            },
        }
    )
    return ControlResult(
        command=ControlCommandOut.model_validate(control),
        vehicle_id=vehicle.id,
        security_status=new_status.value,
        mqtt_published=mqtt_published,
        message=(
            f"Simulated {command.value} command applied to virtual vehicle {vehicle.id}. "
            "No real immobilizer was involved."
        ),
    )


@router.post(
    "/{vehicle_id}/control/lock",
    response_model=ControlResult,
    summary="Simulate locking the virtual vehicle",
)
def lock_vehicle(
    vehicle_id: str,
    payload: ControlRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> ControlResult:
    return _execute_control(
        db,
        vehicle_id=vehicle_id,
        command=CommandType.LOCK,
        payload=payload,
        current_user=current_user,
        request=request,
    )


@router.post(
    "/{vehicle_id}/control/unlock",
    response_model=ControlResult,
    summary="Simulate unlocking the virtual vehicle",
)
def unlock_vehicle(
    vehicle_id: str,
    payload: ControlRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> ControlResult:
    return _execute_control(
        db,
        vehicle_id=vehicle_id,
        command=CommandType.UNLOCK,
        payload=payload,
        current_user=current_user,
        request=request,
    )


@router.get(
    "/{vehicle_id}/commands",
    response_model=list[ControlCommandOut],
    summary="History of simulated control commands",
)
def list_commands(
    vehicle_id: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR, UserRole.VIEWER)),
    limit: int = 50,
) -> list[ControlCommandOut]:
    if db.get(Vehicle, vehicle_id) is None:
        raise NotFoundError("Vehicle", vehicle_id)
    rows = db.scalars(
        select(ControlCommand)
        .where(ControlCommand.vehicle_id == vehicle_id)
        .order_by(ControlCommand.created_at.desc())
        .limit(min(max(limit, 1), 200))
    ).all()
    return [ControlCommandOut.model_validate(row) for row in rows]
