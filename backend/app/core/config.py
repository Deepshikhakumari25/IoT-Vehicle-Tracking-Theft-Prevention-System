"""Application configuration loaded from environment variables / .env files."""

from __future__ import annotations

import logging
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime settings.

    Values come from environment variables first, then from ``.env`` files.
    The database URL, MQTT credentials and JWT secret must never be committed.
    """

    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "IoT Vehicle Tracking & Theft Prevention System"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"
    api_prefix: str = "/api"

    # Database
    database_url: str = "sqlite:///./data/vehicle_tracker.db"
    auto_create_tables: bool = True
    sql_echo: bool = False

    # Security
    jwt_secret: str = ""
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 12
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    password_min_length: int = 8
    bcrypt_rounds: int = 12

    # Seed / demo data
    seed_admin_email: str = "admin@vtp.io"
    seed_admin_password: str = ""
    seed_admin_name: str = "System Administrator"
    seed_demo_data: bool = True

    # MQTT
    mqtt_enabled: bool = True
    mqtt_host: str = "localhost"
    mqtt_port: int = 18830
    mqtt_username: str = ""
    mqtt_password: str = ""
    mqtt_client_id: str = "vtp-backend"
    mqtt_keepalive: int = 30
    mqtt_qos: int = 1
    mqtt_reconnect_seconds: int = 5
    mqtt_topic_prefix: str = "vehicle"

    # Detection tuning
    telemetry_stale_seconds: int = 30
    geofence_cooldown_seconds: int = 60
    geofence_hysteresis_meters: float = 25.0
    alert_cooldown_seconds: int = 60
    gps_loss_alert_after: int = 3
    movement_threshold_kmh: float = 5.0
    movement_threshold_meters: float = 30.0

    # Simulation
    simulation_tick_seconds: float = 1.0

    # FastAPI docs
    docs_url: str = "/docs"
    openapi_url: str = "/openapi.json"

    @field_validator("mqtt_qos")
    @classmethod
    def _validate_qos(cls, value: int) -> int:
        if value not in (0, 1, 2):
            raise ValueError("mqtt_qos must be 0, 1 or 2")
        return value

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = value.upper()
        if upper not in allowed:
            raise ValueError(f"log_level must be one of {sorted(allowed)}")
        return upper

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_database_url(self) -> str:
        """Database URL with relative SQLite paths anchored to ``backend/``.

        This keeps ``sqlite:///./data/dev.db`` stable regardless of the working
        directory the app or Alembic is launched from.
        """
        prefix = "sqlite:///"
        if self.database_url.startswith(prefix) and not self.database_url.startswith("sqlite:////"):
            path_part = self.database_url[len(prefix):]
            if path_part and path_part != ":memory:":
                db_path = Path(path_part)
                if not db_path.is_absolute():
                    db_path = (BACKEND_DIR / db_path).resolve()
                return prefix + db_path.as_posix()
        return self.database_url

    def resolve_jwt_secret(self) -> str:
        """Return the configured secret or generate an ephemeral one for dev.

        Production must always configure JWT_SECRET explicitly; otherwise all
        issued tokens silently become invalid on restart.
        """
        if self.jwt_secret:
            return self.jwt_secret
        if self.environment.lower() == "production":
            raise RuntimeError("JWT_SECRET must be configured in production")
        logger.warning(
            "JWT_SECRET is not configured - using an ephemeral development secret. "
            "Tokens will be invalidated when the process restarts."
        )
        self.jwt_secret = secrets.token_urlsafe(48)
        return self.jwt_secret


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
