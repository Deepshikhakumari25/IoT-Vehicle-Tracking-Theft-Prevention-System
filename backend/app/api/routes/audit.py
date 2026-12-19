from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models.audit_log import AuditLog
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.audit import AuditLogOut

router = APIRouter(prefix="/audit-logs", tags=["Audit logs"])


@router.get("", response_model=list[AuditLogOut], summary="Security audit trail (admin)")
def list_audit_logs(
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN)),
    action: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[AuditLogOut]:
    query = select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
    if action:
        query = query.where(AuditLog.action == action)
    rows = db.scalars(query.limit(limit).offset(offset)).all()
    return [AuditLogOut.model_validate(row) for row in rows]
