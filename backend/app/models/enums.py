"""Domain enumerations shared by models, schemas and services.

Values are stored as plain strings so the schema stays portable between
SQLite and PostgreSQL and remains easy to extend.
"""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    ADMIN = "admin"
    OPERATOR = "operator"
    VIEWER = "viewer"


class SecurityStatus(StrEnum):
    LOCKED = "LOCKED"
    UNLOCKED = "UNLOCKED"


class IgnitionStatus(StrEnum):
    ON = "ON"
    OFF = "OFF"
    UNKNOWN = "UNKNOWN"


class SimulationMode(StrEnum):
    NORMAL = "normal"
    GPS_LOSS = "gps_loss"
    NETWORK_DISCONNECTED = "network_disconnected"
    THEFT = "theft"
    PAUSED = "paused"
    STOPPED = "stopped"


class AlertType(StrEnum):
    MOVEMENT_WHILE_LOCKED = "movement_while_locked"
    GEOFENCE_EXIT = "geofence_exit"
    IGNITION_TAMPER = "ignition_tamper"
    GPS_SIGNAL_LOSS = "gps_signal_loss"
    NETWORK_RECONNECT = "network_reconnect"


class Severity(StrEnum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class CommandType(StrEnum):
    LOCK = "LOCK"
    UNLOCK = "UNLOCK"


class CommandStatus(StrEnum):
    PENDING = "PENDING"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    FAILED = "FAILED"


class TripStatus(StrEnum):
    ACTIVE = "active"
    COMPLETED = "completed"


class NotificationChannel(StrEnum):
    IN_APP = "in_app"
    WEBSOCKET = "websocket"


class SimulationState(StrEnum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPED = "stopped"
