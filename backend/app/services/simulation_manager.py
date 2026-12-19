"""Owns the background simulation thread and bridges it to MQTT, the
database and WebSocket clients."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.exceptions import ConflictError, NotFoundError, ValidationError
from app.core.logging import get_logger
from app.core.time import utcnow
from app.models.vehicle import Vehicle
from app.schemas.simulation import (
    ScenarioRequest,
    SimulationStartRequest,
    SimulationStatusOut,
)
from app.schemas.telemetry import TelemetryPayload
from app.services.mqtt_service import MqttService, mqtt_service
from app.services.mqtt_bus import mqtt_bus
from app.services.telemetry_service import finalize_active_trip, ingest_telemetry
from app.services.websocket_manager import ws_manager
from app.simulation.engine import TelemetryFrame, VehicleSimulator
from app.simulation.routes import get_route

logger = get_logger(__name__)


class SimulationManager:
    def __init__(self, mqtt: MqttService, tick_seconds: float | None = None) -> None:
        self._mqtt = mqtt
        self._tick_seconds = tick_seconds or settings.simulation_tick_seconds
        self._lock = threading.RLock()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._engine: VehicleSimulator | None = None
        self._state: str = "idle"
        self._started_at: datetime | None = None
        self._last_error: str | None = None
        self._last_message_at: datetime | None = None
        self._last_network_connected = True

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def start(self, request: SimulationStartRequest) -> SimulationStatusOut:
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                raise ConflictError("A simulation is already running; stop it first")
            try:
                route = get_route(request.route_id)
            except KeyError as exc:
                raise ValidationError(str(exc.args[0])) from None
            vehicle_id = request.vehicle_id or "VEH-001"
            with SessionLocal() as db:
                vehicle = db.get(Vehicle, vehicle_id)
                if vehicle is None:
                    raise NotFoundError("Vehicle", vehicle_id)
                initial_security = vehicle.security_status

            engine = VehicleSimulator(
                vehicle_id=vehicle_id,
                route=route,
                speed_kmh=request.speed_kmh,
                simulation_speed=request.simulation_speed,
                tick_seconds=self._tick_seconds,
                loop=request.loop,
                run_id=f"sim-{uuid.uuid4().hex[:8]}",
                clock=utcnow,
            )
            engine.set_security_status(initial_security)

            self._engine = engine
            self._state = "running"
            self._started_at = utcnow()
            self._last_error = None
            self._last_message_at = None
            self._last_network_connected = True
            self._stop_event.clear()
            self._pause_event.clear()
            self._thread = threading.Thread(
                target=self._run, name=f"simulation-{vehicle_id}", daemon=True
            )
            self._thread.start()
        logger.info("Simulation started for %s on route %s", vehicle_id, route.id)
        return self.status()

    def pause(self) -> SimulationStatusOut:
        with self._lock:
            if self._state != "running":
                raise ConflictError("Only a running simulation can be paused")
            self._pause_event.set()
            self._state = "paused"
        ws_manager.broadcast_threadsafe({"event": "simulation", "data": {"state": "paused"}})
        return self.status()

    def resume(self) -> SimulationStatusOut:
        with self._lock:
            if self._state != "paused":
                raise ConflictError("Only a paused simulation can be resumed")
            self._pause_event.clear()
            self._state = "running"
        ws_manager.broadcast_threadsafe({"event": "simulation", "data": {"state": "running"}})
        return self.status()

    def stop(self) -> SimulationStatusOut:
        with self._lock:
            thread = self._thread
            engine = self._engine
            if thread is None or not thread.is_alive():
                if self._state in ("stopped", "idle"):
                    return self.status()
                self._state = "stopped"
                return self.status()
            self._stop_event.set()
            self._pause_event.clear()
        thread.join(timeout=max(5.0, self._tick_seconds * 3))
        if engine is not None:
            with SessionLocal() as db:
                finalize_active_trip(db, engine.vehicle_id)
                vehicle = db.get(Vehicle, engine.vehicle_id)
                if vehicle is not None:
                    vehicle.is_online = False
                    if vehicle.status is not None:
                        vehicle.status.network_connected = True
                        vehicle.status.simulation_status = "stopped"
                        vehicle.status.speed_kmh = 0.0
                    db.commit()
        with self._lock:
            self._state = "stopped"
        ws_manager.broadcast_threadsafe({"event": "simulation", "data": {"state": "stopped"}})
        logger.info("Simulation stopped")
        return self.status()

    # ------------------------------------------------------------------
    # Worker
    # ------------------------------------------------------------------
    def _run(self) -> None:
        engine = self._engine
        assert engine is not None
        while not self._stop_event.is_set():
            if self._pause_event.is_set():
                self._stop_event.wait(0.1)
                continue
            try:
                self._sync_security_status(engine)
                frame = engine.step()
                self._process_frame(engine, frame)
            except Exception as exc:  # keep the thread alive for transient errors
                self._last_error = str(exc)
                logger.exception("Simulation tick failed")
            self._stop_event.wait(engine.tick_seconds)

    def _sync_security_status(self, engine: VehicleSimulator) -> None:
        with SessionLocal() as db:
            vehicle = db.get(Vehicle, engine.vehicle_id)
            if vehicle is not None:
                engine.set_security_status(vehicle.security_status)

    def _process_frame(self, engine: VehicleSimulator, frame: TelemetryFrame) -> None:
        self._last_message_at = utcnow()

        if not frame.network_connected and self._last_network_connected:
            self._mark_offline(engine.vehicle_id)
        self._last_network_connected = frame.network_connected

        payload = TelemetryPayload(
            vehicle_id=frame.vehicle_id,
            latitude=frame.latitude,
            longitude=frame.longitude,
            speed=frame.speed_kmh,
            timestamp=frame.timestamp,
            gps_valid=frame.gps_valid,
            ignition_status=frame.ignition_status,
            security_status=frame.security_status,
            simulation_status=frame.simulation_status,
            heading=frame.heading,
            network_connected=frame.network_connected,
            message_id=frame.message_id,
        )

        if frame.network_connected:
            topic = f"{settings.mqtt_topic_prefix}/{frame.vehicle_id}/telemetry"
            published = self._mqtt.publish(topic, payload)
            if not published:
                # Local fallback when no broker is available: ingest directly
                # so the dashboard still works in SQLite-only dev mode.
                with SessionLocal() as db:
                    ingest_telemetry(db, payload, source="simulation")
            mqtt_bus.publish(
                f"{settings.mqtt_topic_prefix}/{frame.vehicle_id}/status",
                {
                    "vehicle_id": frame.vehicle_id,
                    "simulation_status": frame.simulation_status,
                    "gps_valid": frame.gps_valid,
                    "network_connected": frame.network_connected,
                    "security_status": frame.security_status,
                    "ignition_status": frame.ignition_status,
                    "timestamp": frame.timestamp.isoformat() + "Z",
                    "tick": frame.tick,
                },
            )

        if frame.tick % 5 == 0 or frame.simulation_status != "normal":
            ws_manager.broadcast_threadsafe(
                {
                    "event": "simulation_tick",
                    "data": {
                        "vehicle_id": frame.vehicle_id,
                        "tick": frame.tick,
                        "mode": frame.simulation_status,
                        "gps_valid": frame.gps_valid,
                        "network_connected": frame.network_connected,
                        "security_status": frame.security_status,
                        "speed_kmh": frame.speed_kmh,
                        "distance_travelled_m": frame.distance_travelled_m,
                    },
                }
            )

    def _mark_offline(self, vehicle_id: str) -> None:
        with SessionLocal() as db:
            vehicle = db.get(Vehicle, vehicle_id)
            if vehicle is None:
                return
            vehicle.is_online = False
            if vehicle.status is not None:
                vehicle.status.network_connected = False
            db.commit()
        ws_manager.broadcast_threadsafe(
            {"event": "vehicle_offline", "data": {"vehicle_id": vehicle_id}}
        )

    # ------------------------------------------------------------------
    # Controls / status
    # ------------------------------------------------------------------
    def trigger_scenario(self, request: ScenarioRequest) -> SimulationStatusOut:
        with self._lock:
            engine = self._engine
            if engine is None:
                raise ConflictError("No simulation is active; start one first")
            if request.vehicle_id and request.vehicle_id != engine.vehicle_id:
                raise ValidationError("Scenario vehicle does not match the active simulation")
            engine.trigger_scenario(request.scenario, request.duration_ticks)
        ws_manager.broadcast_threadsafe(
            {
                "event": "simulation_scenario",
                "data": {"scenario": request.scenario, "vehicle_id": engine.vehicle_id},
            }
        )
        return self.status()

    def set_security_status(self, vehicle_id: str, security_status: str) -> None:
        with self._lock:
            if self._engine is not None and self._engine.vehicle_id == vehicle_id:
                self._engine.set_security_status(security_status)

    @property
    def active_vehicle_id(self) -> str | None:
        with self._lock:
            return self._engine.vehicle_id if self._engine else None

    @property
    def state(self) -> str:
        with self._lock:
            return self._state

    def status(self) -> SimulationStatusOut:
        with self._lock:
            engine = self._engine
            return SimulationStatusOut(
                state=self._state,  # type: ignore[arg-type]
                vehicle_id=engine.vehicle_id if engine else None,
                route_id=engine.route.id if engine else None,
                route_name=engine.route.name if engine else None,
                speed_kmh=engine.speed_kmh if engine else None,
                simulation_speed=engine.simulation_speed if engine else None,
                tick=engine.tick if engine else 0,
                elapsed_seconds=round(engine.tick * engine.tick_seconds, 1) if engine else 0.0,
                started_at=self._started_at,
                mode=engine.mode if engine else "normal",
                gps_valid=engine.gps_valid if engine else True,
                network_connected=engine.network_connected if engine else True,
                mqtt_connected=self._mqtt.is_connected,
                active_scenarios=engine.active_scenarios if engine else [],
                last_error=self._last_error,
                last_message_at=self._last_message_at,
            )


simulation_manager = SimulationManager(mqtt_service)
