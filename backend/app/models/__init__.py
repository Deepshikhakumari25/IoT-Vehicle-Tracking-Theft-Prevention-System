"""Import every model so they are registered on ``Base.metadata``."""

from app.models.alert import Alert
from app.models.audit_log import AuditLog
from app.models.control_command import ControlCommand
from app.models.geofence import Geofence
from app.models.notification import Notification
from app.models.telemetry import Telemetry
from app.models.trip import Trip
from app.models.user import User
from app.models.vehicle import Vehicle, VehicleStatus

__all__ = [
    "Alert",
    "AuditLog",
    "ControlCommand",
    "Geofence",
    "Notification",
    "Telemetry",
    "Trip",
    "User",
    "Vehicle",
    "VehicleStatus",
]
