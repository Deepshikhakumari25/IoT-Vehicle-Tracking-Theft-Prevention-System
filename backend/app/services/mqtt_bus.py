"""Tiny indirection so services can publish MQTT messages without importing
the MQTT client (which itself imports the telemetry pipeline)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class MqttBus:
    def __init__(self) -> None:
        self._publisher: Callable[[str, Any], bool] | None = None

    def register(self, publisher: Callable[[str, Any], bool]) -> None:
        self._publisher = publisher

    def unregister(self) -> None:
        self._publisher = None

    @property
    def available(self) -> bool:
        return self._publisher is not None

    def publish(self, topic: str, payload: Any) -> bool:
        if self._publisher is None:
            return False
        try:
            return bool(self._publisher(topic, payload))
        except Exception:  # pragma: no cover - defensive, never break ingestion
            return False


mqtt_bus = MqttBus()
