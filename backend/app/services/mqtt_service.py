"""MQTT integration: publisher, subscriber, validation and reconnection.

Topics
------
vehicle/{vehicle_id}/telemetry   vehicle -> backend (GPS + status)
vehicle/{vehicle_id}/status      backend -> dashboard clients
vehicle/{vehicle_id}/control     dashboard -> vehicle (LOCK/UNLOCK)
vehicle/{vehicle_id}/alerts      backend -> notification consumers

The local broker requires authentication; anonymous access is disabled.
"""

from __future__ import annotations

import json
import threading
import uuid
from typing import Any

import paho.mqtt.client as mqtt
from paho.mqtt.enums import CallbackAPIVersion
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.core.database import SessionLocal
from app.core.logging import get_logger
from app.schemas.telemetry import TelemetryPayload
from app.services.mqtt_bus import mqtt_bus
from app.services.telemetry_service import ingest_telemetry

logger = get_logger(__name__)

MAX_PAYLOAD_BYTES = 64 * 1024


class MqttService:
    def __init__(self, config: Settings | None = None) -> None:
        self._settings = config or settings
        self._client: mqtt.Client | None = None
        self._connected = threading.Event()
        self._publish_lock = threading.Lock()
        self._start_error: str | None = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def start(self) -> None:
        if not self._settings.mqtt_enabled:
            logger.info("MQTT integration disabled (MQTT_ENABLED=false)")
            return
        try:
            client = mqtt.Client(
                CallbackAPIVersion.VERSION2,
                client_id=f"{self._settings.mqtt_client_id}-{uuid.uuid4().hex[:6]}",
                protocol=mqtt.MQTTv311,
            )
            if self._settings.mqtt_username:
                client.username_pw_set(
                    self._settings.mqtt_username, self._settings.mqtt_password or None
                )
            client.reconnect_delay_set(min_delay=1, max_delay=self._settings.mqtt_reconnect_seconds)
            client.on_connect = self._on_connect
            client.on_disconnect = self._on_disconnect
            client.on_message = self._on_message
            self._client = client
            client.connect_async(self._settings.mqtt_host, self._settings.mqtt_port, self._settings.mqtt_keepalive)
            client.loop_start()
            mqtt_bus.register(self.publish)
            logger.info(
                "MQTT client started (broker=%s:%s)",
                self._settings.mqtt_host,
                self._settings.mqtt_port,
            )
        except Exception as exc:  # pragma: no cover - depends on environment
            self._start_error = str(exc)
            logger.warning("MQTT client could not start: %s", exc)

    def stop(self) -> None:
        mqtt_bus.unregister()
        client = self._client
        if client is None:
            return
        try:
            client.disconnect()
            client.loop_stop()
        finally:
            self._connected.clear()
            self._client = None
        logger.info("MQTT client stopped")

    # ------------------------------------------------------------------
    # Callbacks
    # ------------------------------------------------------------------
    def _on_connect(self, client: mqtt.Client, _userdata: Any, _flags: Any, reason_code: Any, _properties: Any) -> None:
        if reason_code == 0:
            self._connected.set()
            prefix = self._settings.mqtt_topic_prefix
            client.subscribe(f"{prefix}/+/telemetry", qos=self._settings.mqtt_qos)
            client.subscribe(f"{prefix}/+/status", qos=self._settings.mqtt_qos)
            logger.info("MQTT connected to %s:%s", self._settings.mqtt_host, self._settings.mqtt_port)
        else:
            self._connected.clear()
            logger.warning("MQTT connection refused: %s", reason_code)

    def _on_disconnect(self, _client: mqtt.Client, _userdata: Any, _flags: Any, reason_code: Any, _properties: Any) -> None:
        self._connected.clear()
        if int(getattr(reason_code, "value", reason_code) or 0) != 0:
            logger.warning("MQTT disconnected unexpectedly (%s); reconnecting", reason_code)

    def _on_message(self, _client: mqtt.Client, _userdata: Any, message: mqtt.MQTTMessage) -> None:
        if len(message.payload) > MAX_PAYLOAD_BYTES:
            logger.warning("Rejected oversized MQTT payload on %s", message.topic)
            return
        parts = message.topic.split("/")
        if len(parts) != 3 or parts[0] != self._settings.mqtt_topic_prefix:
            logger.debug("Ignoring MQTT message on unexpected topic %s", message.topic)
            return
        _, topic_vehicle_id, channel = parts
        if channel == "status":
            logger.debug("Vehicle status message on %s: %s", message.topic, message.payload[:200])
            return
        if channel != "telemetry":
            return
        try:
            payload = TelemetryPayload.model_validate_json(message.payload)
        except ValidationError as exc:
            logger.warning("Invalid telemetry payload on %s: %s", message.topic, exc.errors())
            return
        if payload.vehicle_id != topic_vehicle_id:
            logger.warning(
                "Telemetry vehicle_id mismatch: topic=%s payload=%s",
                topic_vehicle_id,
                payload.vehicle_id,
            )
            return
        try:
            with SessionLocal() as db:
                result = ingest_telemetry(db, payload, source="mqtt")
            if result.duplicate:
                logger.debug("Duplicate telemetry ignored (%s)", payload.message_id)
        except Exception:
            logger.exception("Failed to ingest MQTT telemetry on %s", message.topic)

    # ------------------------------------------------------------------
    # Publishing
    # ------------------------------------------------------------------
    @property
    def is_connected(self) -> bool:
        return self._connected.is_set()

    @property
    def enabled(self) -> bool:
        return self._settings.mqtt_enabled

    @property
    def start_error(self) -> str | None:
        return self._start_error

    def publish(self, topic: str, payload: Any, qos: int | None = None) -> bool:
        """Publish JSON to the broker. Returns False when not connected."""
        client = self._client
        if client is None or not self._connected.is_set():
            return False
        if hasattr(payload, "model_dump"):
            data = json.dumps(payload.model_dump(mode="json"), default=str)
        elif isinstance(payload, str):
            data = payload
        else:
            data = json.dumps(payload, default=str)
        with self._publish_lock:
            info = client.publish(topic, data, qos=self._settings.mqtt_qos if qos is None else qos)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            logger.warning("MQTT publish to %s failed: %s", topic, mqtt.error_string(info.rc))
            return False
        return True


mqtt_service = MqttService()
