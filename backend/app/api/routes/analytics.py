from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.analytics import FleetOverview
from app.services.analytics_service import fleet_overview

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/overview", response_model=FleetOverview, summary="Fleet-wide analytics")
def overview(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
) -> FleetOverview:
    return fleet_overview(db)
