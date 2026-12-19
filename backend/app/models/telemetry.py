from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.time import utcnow
from app.models.enums import IgnitionStatus, SecurityStatus


class Telemetry(Base):
    """One validated GPS/telemetry sample. ``message_id`` enforces idempotency."""

    __tablename__ = "telemetry"
    __table_args__ = (
        Index("ix_telemetry_vehicle_timestamp", "vehicle_id", "timestamp"),
        Index("ix_telemetry_vehicle_created", "vehicle_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vehicle_id: Mapped[str] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    message_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    speed_kmh: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    heading: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False, index=True)
    gps_valid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    ignition_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=IgnitionStatus.OFF.value
    )
    security_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=SecurityStatus.UNLOCKED.value
    )
    simulation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="normal")
    network_connected: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="mqtt")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)

    vehicle = relationship("Vehicle", back_populates="telemetry")
