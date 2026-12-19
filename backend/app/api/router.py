"""Aggregates all HTTP routers."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import (
    alerts,
    analytics,
    audit,
    auth,
    geofences,
    health,
    notifications,
    security,
    simulation,
    telemetry,
    vehicles,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(vehicles.router)
api_router.include_router(security.router)
api_router.include_router(telemetry.router)
api_router.include_router(simulation.router)
api_router.include_router(analytics.router)
api_router.include_router(alerts.router)
api_router.include_router(notifications.router)
api_router.include_router(geofences.router)
api_router.include_router(audit.router)
