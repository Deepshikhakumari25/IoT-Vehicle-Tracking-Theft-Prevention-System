"""FastAPI application factory and lifespan management."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.api.routes import ws as ws_routes
from app.core.config import settings
from app.core.database import init_db
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.seed import seed_database
from app.services.mqtt_service import mqtt_service
from app.services.simulation_manager import simulation_manager
from app.services.websocket_manager import ws_manager

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    ws_manager.set_loop(asyncio.get_running_loop())
    if settings.auto_create_tables:
        init_db()
    seed_database()
    mqtt_service.start()
    logger.info("%s v%s started", settings.app_name, settings.app_version)
    try:
        yield
    finally:
        simulation_manager.stop()
        mqtt_service.stop()
        logger.info("Application shutdown complete")


DESCRIPTION = """
Simulated IoT platform for vehicle tracking and theft prevention.

* Virtual vehicles publish GPS telemetry over MQTT (or HTTP fallback).
* Geofencing uses the Haversine formula; theft rules detect movement while
  locked, ignition tampering, GPS loss and network reconnects.
* All LOCK/UNLOCK commands affect **virtual state only** - this system never
  connects to a real vehicle immobilizer.

Authenticate with `POST /api/auth/login`, then use the returned JWT as a
Bearer token. Live updates: `ws://<host>/ws/live?token=<JWT>`.
"""


def create_app() -> FastAPI:
    configure_logging()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=DESCRIPTION,
        lifespan=lifespan,
        docs_url=settings.docs_url,
        redoc_url="/redoc",
        openapi_url=settings.openapi_url,
        contact={"name": "Vehicle Tracking Platform"},
        openapi_tags=[
            {"name": "Health", "description": "Service, database, MQTT and simulation status"},
            {"name": "Authentication", "description": "JWT login and user management"},
            {"name": "Vehicles", "description": "Vehicle registry, location, history and analytics"},
            {"name": "Security controls", "description": "Simulated LOCK/UNLOCK commands"},
            {"name": "Telemetry", "description": "Telemetry ingestion"},
            {"name": "Simulation", "description": "Virtual vehicle simulator controls"},
            {"name": "Analytics", "description": "Fleet analytics"},
            {"name": "Alerts", "description": "Theft and security alerts"},
            {"name": "Notifications", "description": "In-app notifications"},
            {"name": "Geofences", "description": "Geofence configuration"},
            {"name": "Audit logs", "description": "Security audit trail"},
        ],
    )

    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
        )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)
    app.include_router(ws_routes.router)

    @app.get("/", include_in_schema=False)
    def root() -> dict:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "docs": settings.docs_url,
            "health": f"{settings.api_prefix}/health",
        }

    return app


app = create_app()
