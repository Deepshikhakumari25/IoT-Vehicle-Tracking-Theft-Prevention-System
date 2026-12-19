"""Idempotent database seeding for local development and demos."""

from __future__ import annotations

import sys

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.core.logging import configure_logging, get_logger
from app.core.security import hash_password
from app.models.enums import IgnitionStatus, SecurityStatus, UserRole
from app.models.geofence import Geofence
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleStatus
from app.simulation.routes import ROUTES, get_route

logger = get_logger(__name__)

DEMO_VEHICLES = (
    {
        "id": "VEH-001",
        "name": "Embarcadero Sedan",
        "make": "Tesla",
        "model": "Model 3",
        "year": 2024,
        "plate_number": "SF-4821",
        "color": "Midnight Silver",
        "route_id": "sf-embarcadero",
    },
    {
        "id": "VEH-002",
        "name": "Golden Gate SUV",
        "make": "Rivian",
        "model": "R1S",
        "year": 2025,
        "plate_number": "SF-9930",
        "color": "Forest Green",
        "route_id": "sf-golden-gate",
    },
    {
        "id": "VEH-003",
        "name": "Mission Delivery Van",
        "make": "Ford",
        "model": "E-Transit",
        "year": 2023,
        "plate_number": "SF-1177",
        "color": "Arctic White",
        "route_id": "sf-mission",
    },
)


def seed_database(*, strict: bool = False) -> None:
    init_db()
    with SessionLocal() as db:
        admin = db.scalar(select(User).where(User.role == UserRole.ADMIN.value).limit(1))
        if admin is None:
            if not settings.seed_admin_password:
                message = "SEED_ADMIN_PASSWORD is empty - cannot create the initial admin user"
                if strict:
                    raise RuntimeError(message)
                logger.warning("%s; skipping seed", message)
                return
            admin = User(
                email=settings.seed_admin_email.lower(),
                full_name=settings.seed_admin_name,
                hashed_password=hash_password(settings.seed_admin_password),
                role=UserRole.ADMIN.value,
            )
            db.add(admin)
            logger.info("Created seed admin user %s", admin.email)

        if settings.seed_demo_data:
            for definition in DEMO_VEHICLES:
                if db.get(Vehicle, definition["id"]) is not None:
                    continue
                route = get_route(definition["route_id"])
                start_lat, start_lon = route.start_point
                vehicle = Vehicle(
                    id=definition["id"],
                    name=definition["name"],
                    make=definition["make"],
                    model=definition["model"],
                    year=definition["year"],
                    plate_number=definition["plate_number"],
                    color=definition["color"],
                    security_status=SecurityStatus.UNLOCKED.value,
                    ignition_status=IgnitionStatus.OFF.value,
                    is_online=False,
                )
                vehicle.status = VehicleStatus(
                    latitude=start_lat,
                    longitude=start_lon,
                    gps_valid=True,
                    ignition_status=IgnitionStatus.OFF.value,
                    security_status=SecurityStatus.UNLOCKED.value,
                    simulation_status="idle",
                )
                db.add(vehicle)
                db.flush()
                db.add(
                    Geofence(
                        vehicle_id=vehicle.id,
                        name=f"{route.name} geofence",
                        center_lat=start_lat,
                        center_lon=start_lon,
                        radius_m=200.0,
                        hysteresis_m=25.0,
                        cooldown_seconds=60,
                        is_active=True,
                    )
                )
                logger.info("Seeded demo vehicle %s (%s)", vehicle.id, vehicle.name)
        db.commit()
    logger.info("Database seed complete")


if __name__ == "__main__":
    configure_logging()
    try:
        seed_database(strict=True)
    except RuntimeError as exc:
        print(f"Seed failed: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
