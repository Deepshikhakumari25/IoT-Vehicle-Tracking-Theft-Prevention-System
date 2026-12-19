from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.core.exceptions import NotFoundError
from app.core.time import utcnow
from app.models.alert import Alert
from app.models.enums import Severity, UserRole
from app.models.user import User
from app.schemas.alert import AlertAcknowledgeRequest, AlertOut
from app.services.audit_service import record_audit
from app.services.websocket_manager import ws_manager

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("", response_model=list[AlertOut], summary="List security alerts")
def list_alerts(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
    vehicle_id: str | None = Query(default=None),
    severity: Severity | None = Query(default=None),
    alert_type: str | None = Query(default=None),
    acknowledged: bool | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[AlertOut]:
    query = select(Alert).order_by(Alert.created_at.desc(), Alert.id.desc())
    if vehicle_id:
        query = query.where(Alert.vehicle_id == vehicle_id)
    if severity:
        query = query.where(Alert.severity == severity.value)
    if alert_type:
        query = query.where(Alert.alert_type == alert_type)
    if acknowledged is not None:
        query = query.where(Alert.is_acknowledged.is_(acknowledged))
    rows = db.scalars(query.limit(limit).offset(offset)).all()
    return [AlertOut.model_validate(row) for row in rows]


@router.post(
    "/{alert_id}/acknowledge",
    response_model=AlertOut,
    summary="Acknowledge an alert (operator/admin)",
)
def acknowledge_alert(
    alert_id: int,
    payload: AlertAcknowledgeRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> AlertOut:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise NotFoundError("Alert", alert_id)
    if not alert.is_acknowledged:
        alert.is_acknowledged = True
        alert.acknowledged_by = current_user.id
        alert.acknowledged_at = utcnow()
        details = dict(alert.details or {})
        if payload.note:
            details["acknowledgement_note"] = payload.note
        alert.details = details or None
        record_audit(
            db,
            action="alert.acknowledge",
            entity_type="alert",
            entity_id=alert.id,
            user_id=current_user.id,
            details={"note": payload.note},
            ip_address=request.client.host if request.client else None,
        )
        db.commit()
        db.refresh(alert)
        ws_manager.broadcast_threadsafe(
            {
                "event": "alert_acknowledged",
                "data": {"id": alert.id, "vehicle_id": alert.vehicle_id},
            }
        )
    return AlertOut.model_validate(alert)
