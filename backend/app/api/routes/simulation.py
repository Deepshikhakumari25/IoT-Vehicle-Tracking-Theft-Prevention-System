from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.exceptions import ConflictError, NotFoundError
from app.models.enums import SecurityStatus, UserRole
from app.models.user import User
from app.models.vehicle import Vehicle
from app.schemas.simulation import (
    RouteOut,
    ScenarioRequest,
    SimulationControlRequest,
    SimulationStartRequest,
    SimulationStatusOut,
)
from app.services.audit_service import record_audit
from app.services.simulation_manager import simulation_manager
from app.simulation.routes import list_routes

router = APIRouter(prefix="/simulation", tags=["Simulation"])


@router.get("/status", response_model=SimulationStatusOut, summary="Simulation status (latest session)")
def get_status(
    vehicle_id: str | None = Query(default=None),
    _user: User = Depends(get_current_user),
) -> SimulationStatusOut:
    return simulation_manager.status(vehicle_id)


@router.get(
    "/sessions",
    response_model=list[SimulationStatusOut],
    summary="All simulation sessions (multi-vehicle)",
)
def get_sessions(_user: User = Depends(get_current_user)) -> list[SimulationStatusOut]:
    return simulation_manager.sessions()


@router.get("/routes", response_model=list[RouteOut], summary="Available virtual routes")
def get_routes(_user: User = Depends(get_current_user)) -> list[RouteOut]:
    return [
        RouteOut(
            id=route.id,
            name=route.name,
            description=route.description,
            city=route.city,
            distance_km=round(route.distance_km, 3),
            waypoint_count=len(route.waypoints),
        )
        for route in list_routes()
    ]


@router.post("/start", response_model=SimulationStatusOut, summary="Start the virtual vehicle")
def start_simulation(
    payload: SimulationStartRequest,
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> SimulationStatusOut:
    return simulation_manager.start(payload)


@router.post("/pause", response_model=SimulationStatusOut, summary="Pause a simulation")
def pause_simulation(
    payload: SimulationControlRequest | None = None,
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> SimulationStatusOut:
    return simulation_manager.pause(payload.vehicle_id if payload else None)


@router.post("/resume", response_model=SimulationStatusOut, summary="Resume a simulation")
def resume_simulation(
    payload: SimulationControlRequest | None = None,
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> SimulationStatusOut:
    return simulation_manager.resume(payload.vehicle_id if payload else None)


@router.post("/stop", response_model=SimulationStatusOut, summary="Stop one or all simulations")
def stop_simulation(
    payload: SimulationControlRequest | None = None,
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> SimulationStatusOut:
    return simulation_manager.stop(payload.vehicle_id if payload else None)


@router.post(
    "/scenario",
    response_model=SimulationStatusOut,
    summary="Trigger a deterministic simulation scenario",
)
def trigger_scenario(
    payload: ScenarioRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> SimulationStatusOut:
    if simulation_manager.state not in ("running", "paused"):
        raise ConflictError("No active simulation; start one before triggering a scenario")

    vehicle_id = payload.vehicle_id or simulation_manager.active_vehicle_id
    if payload.scenario in ("theft", "ignition_tamper") and vehicle_id:
        vehicle = db.get(Vehicle, vehicle_id)
        if vehicle is None:
            raise NotFoundError("Vehicle", vehicle_id)
        vehicle.security_status = SecurityStatus.LOCKED.value
        if vehicle.status is not None:
            vehicle.status.security_status = SecurityStatus.LOCKED.value
        record_audit(
            db,
            action="simulation.scenario",
            entity_type="vehicle",
            entity_id=vehicle.id,
            user_id=current_user.id,
            details={"scenario": payload.scenario, "simulated": True},
            ip_address=request.client.host if request.client else None,
        )
        db.commit()
        simulation_manager.set_security_status(vehicle.id, SecurityStatus.LOCKED.value)

    return simulation_manager.trigger_scenario(payload)
