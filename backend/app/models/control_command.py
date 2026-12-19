from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.time import utcnow
from app.models.enums import CommandStatus, CommandType


class ControlCommand(Base):
    """Audit record of a simulated LOCK/UNLOCK command.

    This platform never talks to a real immobilizer; commands only mutate the
    virtual vehicle state.
    """

    __tablename__ = "control_commands"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    vehicle_id: Mapped[str] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True
    )
    command: Mapped[str] = mapped_column(String(16), nullable=False, default=CommandType.LOCK.value)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default=CommandStatus.PENDING.value
    )
    requested_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False, index=True
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    vehicle = relationship("Vehicle", back_populates="control_commands")
    requested_by_user = relationship("User", back_populates="control_commands")
