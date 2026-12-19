from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin
from app.models.enums import IgnitionStatus, SecurityStatus


class Vehicle(TimestampMixin, Base):
    __tablename__ = "vehicles"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    make: Mapped[str] = mapped_column(String(60), nullable=False, default="Simulated")
    model: Mapped[str] = mapped_column(String(60), nullable=False, default="Virtual EV")
    year: Mapped[int] = mapped_column(Integer, nullable=False, default=2024)
    plate_number: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    color: Mapped[str] = mapped_column(String(30), nullable=False, default="Silver")
    security_status: Mapped[str] = mapped_column(
        String(16), default=SecurityStatus.UNLOCKED.value, nullable=False
    )
    ignition_status: Mapped[str] = mapped_column(
        String(16), default=IgnitionStatus.OFF.value, nullable=False
    )
    is_online: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    status = relationship(
        "VehicleStatus", back_populates="vehicle", uselist=False, cascade="all, delete-orphan"
    )
    telemetry = relationship("Telemetry", back_populates="vehicle", cascade="all, delete-orphan")
    geofences = relationship("Geofence", back_populates="vehicle", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="vehicle", cascade="all, delete-orphan")
    trips = relationship("Trip", back_populates="vehicle", cascade="all, delete-orphan")
    control_commands = relationship(
        "ControlCommand", back_populates="vehicle", cascade="all, delete-orphan"
    )


class VehicleStatus(Base):
    """Latest known state of a vehicle (one row per vehicle)."""

    __tablename__ = "vehicle_status"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vehicle_id: Mapped[str] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    speed_kmh: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    heading: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    gps_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ignition_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=IgnitionStatus.OFF.value
    )
    security_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=SecurityStatus.UNLOCKED.value
    )
    simulation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="idle")
    network_connected: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    gps_invalid_streak: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    odometer_km: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    vehicle = relationship("Vehicle", back_populates="status")
