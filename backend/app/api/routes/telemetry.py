from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.core.time import utcnow
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.telemetry import IngestResponse, TelemetryPayload
from app.services.telemetry_service import ingest_telemetry

router = APIRouter(prefix="/telemetry", tags=["Telemetry"])


@router.post(
    "",
    response_model=IngestResponse,
    summary="Ingest a telemetry sample over HTTP (simulator fallback / integration tests)",
)
def ingest(
    payload: TelemetryPayload,
    db: Session = Depends(get_db),
    _user: User = Depends(require_roles(UserRole.ADMIN, UserRole.OPERATOR)),
) -> IngestResponse:
    return ingest_telemetry(db, payload, source="api", now=utcnow())
