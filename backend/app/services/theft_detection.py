"""Simulation-only theft detection rules.

The engine never interacts with a real immobilizer. It evaluates telemetry
against the previous vehicle state and proposes alerts, which the ingestion
pipeline persists with cooldown protection.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings, settings
from app.models.enums import AlertType, IgnitionStatus, SecurityStatus, Severity
from app.models.telemetry import Telemetry
from app.services.alerting import AlertDraft
from app.services.geo import haversine_m, validate_coordinates


@dataclass
class StatusSnapshot:
    """Previous state needed by the detectors.

    Kept separate from the ORM row because ingestion mutates the row in place.
    """

    latitude: float | None = None
    longitude: float | None = None
    gps_valid: bool = True
    ignition_status: str = IgnitionStatus.OFF.value
    security_status: str = SecurityStatus.UNLOCKED.value
    network_connected: bool = True
    gps_invalid_streak: int = 0


def evaluate_theft_indicators(
    telemetry: Telemetry,
    previous: StatusSnapshot | None,
    *,
    config: Settings | None = None,
) -> list[AlertDraft]:
    cfg = config or settings
    drafts: list[AlertDraft] = []
    locked = telemetry.security_status == SecurityStatus.LOCKED.value

    moved_m = 0.0
    if (
        previous is not None
        and previous.latitude is not None
        and previous.longitude is not None
        and validate_coordinates(previous.latitude, previous.longitude)
        and validate_coordinates(telemetry.latitude, telemetry.longitude)
    ):
        moved_m = haversine_m(
            previous.latitude,
            previous.longitude,
            telemetry.latitude,
            telemetry.longitude,
        )

    # 1) Vehicle moving while the security system is LOCKED.
    if locked and (
        telemetry.speed_kmh > cfg.movement_threshold_kmh
        or moved_m > cfg.movement_threshold_meters
    ):
        ignition_on = telemetry.ignition_status == IgnitionStatus.ON.value
        drafts.append(
            AlertDraft(
                alert_type=AlertType.MOVEMENT_WHILE_LOCKED.value,
                severity=Severity.CRITICAL if ignition_on else Severity.HIGH,
                description=(
                    f"Vehicle {telemetry.vehicle_id} moved while LOCKED "
                    f"(speed {telemetry.speed_kmh:.1f} km/h, displacement {moved_m:.0f} m)"
                ),
                latitude=telemetry.latitude,
                longitude=telemetry.longitude,
                details={
                    "speed_kmh": telemetry.speed_kmh,
                    "displacement_m": round(moved_m, 1),
                    "ignition_status": telemetry.ignition_status,
                },
            )
        )

    # 2) Unexpected ignition activity while LOCKED: ignition turned ON, or the
    #    vehicle was just LOCKED while its ignition is already running.
    if (
        locked
        and telemetry.ignition_status == IgnitionStatus.ON.value
        and (
            previous is None
            or previous.ignition_status != IgnitionStatus.ON.value
            or previous.security_status != SecurityStatus.LOCKED.value
        )
    ):
        drafts.append(
            AlertDraft(
                alert_type=AlertType.IGNITION_TAMPER.value,
                severity=Severity.CRITICAL,
                description=f"Ignition turned ON while vehicle {telemetry.vehicle_id} is LOCKED",
                latitude=telemetry.latitude,
                longitude=telemetry.longitude,
                details={"ignition_status": telemetry.ignition_status},
            )
        )

    # 3) GPS signal disappeared for N consecutive samples.
    if not telemetry.gps_valid:
        streak = (previous.gps_invalid_streak if previous else 0) + 1
        if streak == cfg.gps_loss_alert_after:
            drafts.append(
                AlertDraft(
                    alert_type=AlertType.GPS_SIGNAL_LOSS.value,
                    severity=Severity.HIGH,
                    description=(
                        f"GPS signal lost for vehicle {telemetry.vehicle_id} "
                        f"({streak} consecutive invalid fixes)"
                    ),
                    latitude=telemetry.latitude if validate_coordinates(
                        telemetry.latitude, telemetry.longitude
                    ) else None,
                    longitude=telemetry.longitude if validate_coordinates(
                        telemetry.latitude, telemetry.longitude
                    ) else None,
                    details={"invalid_streak": streak},
                )
            )

    # 4) Vehicle reconnected after a network interruption.
    if (
        previous is not None
        and telemetry.network_connected
        and not previous.network_connected
    ):
        drafts.append(
            AlertDraft(
                alert_type=AlertType.NETWORK_RECONNECT.value,
                severity=Severity.MEDIUM,
                description=(
                    f"Vehicle {telemetry.vehicle_id} reconnected after a network interruption"
                ),
                latitude=telemetry.latitude,
                longitude=telemetry.longitude,
                details={"reconnected_at": telemetry.timestamp.isoformat()},
            )
        )

    return drafts
