"""Owns virtual vehicle simulation sessions and bridges them to MQTT, the
database and WebSocket clients.

Part 2 supports multiple concurrent simulations (one per vehicle). The
single-vehicle API remains backward compatible: when no ``vehicle_id`` is
given, status/pause/resume target the most recently started active session
and stop targets every active session.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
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
from app.services.mqtt_bus import mqtt_bus
from app.services.mqtt_service import MqttService, mqtt_service
from app.services.telemetry_service import finalize_active_trip, ingest_telemetry
from app.services.websocket_manager import ws_manager
from app.simulation.engine import TelemetryFrame, VehicleSimulator
from app.simulation.routes import get_route

logger = get_logger(__name__)


@dataclass
class SimulationSession:
    engine: VehicleSimulator
    thread: threading.Thread | None = None
    stop_event: threading.Event = field(default_factory=threading.Event)
    pause_event: threading.Event = field(default_factory=threading.Event)
    state: str = "running"
    started_at: datetime = field(default_factory=utcnow)
    last_error: str | None = None
    last_message_at: datetime | None = None
    last_network_connected: bool = True

    @property
    def vehicle_id(self) -> str:
        return self.engine.vehicle_id

    @property
    def alive(self) -> bool:
        return self.thread is not None and self.thread.is_alive()


class SimulationManager:
    def __init__(self, mqtt: MqttService, tick_seconds: float | None = None) -> None:
        self._mqtt = mqtt
        self._tick_seconds = tick_seconds or settings.simulation_tick_seconds
        self._lock = threading.RLock()
        self._sessions: dict[str, SimulationSession] = {}
        self._order: list[str] = []  # start order, oldest first

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def start(self, request: SimulationStartRequest) -> SimulationStatusOut:
        with self._lock:
            vehicle_id = request.vehicle_id or "VEH-001"
            existing = self._sessions.get(vehicle_id)
            if existing is not None and existing.alive:
                raise ConflictError(
                    f"A simulation is already running for {vehicle_id}; stop it first"
                )
            try:
                route = get_route(request.route_id)
            except KeyError as exc:
                raise ValidationError(str(exc.args[0])) from None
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

            session = SimulationSession(engine=engine)
            session.thread = threading.Thread(
                target=self._run, args=(session,), name=f"simulation-{vehicle_id}", daemon=True
            )
            self._sessions[vehicle_id] = session
            self._order = [v for v in self._order if v != vehicle_id] + [vehicle_id]
            session.thread.start()
        logger.info("Simulation started for %s on route %s", vehicle_id, route.id)
        return self._status_for(session)

    def pause(self, vehicle_id: str | None = None) -> SimulationStatusOut:
        with self._lock:
            session = self._resolve_active(vehicle_id, required_state="running")
            session.pause_event.set()
            session.state = "paused"
        ws_manager.broadcast_threadsafe(
            {"event": "simulation", "data": {"state": "paused", "vehicle_id": session.vehicle_id}}
        )
        return self._status_for(session)

    def resume(self, vehicle_id: str | None = None) -> SimulationStatusOut:
        with self._lock:
            session = self._resolve_active(vehicle_id, required_state="paused")
            session.pause_event.clear()
            session.state = "running"
        ws_manager.broadcast_threadsafe(
            {"event": "simulation", "data": {"state": "running", "vehicle_id": session.vehicle_id}}
        )
        return self._status_for(session)

    def stop(self, vehicle_id: str | None = None) -> SimulationStatusOut:
        with self._lock:
            targets = self._resolve_targets(vehicle_id)
            for session in targets:
                session.stop_event.set()
                session.pause_event.clear()
        for session in targets:
            if session.thread is not None:
                session.thread.join(timeout=max(5.0, self._tick_seconds * 3))
            with SessionLocal() as db:
                finalize_active_trip(db, session.vehicle_id)
                vehicle = db.get(Vehicle, session.vehicle_id)
                if vehicle is not None:
                    vehicle.is_online = False
                    vehicle.ignition_status = "OFF"
                    if vehicle.status is not None:
                        vehicle.status.network_connected = True
                        vehicle.status.simulation_status = "stopped"
                        vehicle.status.speed_kmh = 0.0
                        vehicle.status.ignition_status = "OFF"
                    db.commit()
            with self._lock:
                session.state = "stopped"
            ws_manager.broadcast_threadsafe(
                {
                    "event": "simulation",
                    "data": {"state": "stopped", "vehicle_id": session.vehicle_id},
                }
            )
            logger.info("Simulation stopped for %s", session.vehicle_id)
        return self.status()

    # ------------------------------------------------------------------
    # Worker
    # ------------------------------------------------------------------
    def _run(self, session: SimulationSession) -> None:
        engine = session.engine
        while not session.stop_event.is_set():
            if session.pause_event.is_set():
                session.stop_event.wait(0.1)
                continue
            try:
                self._sync_security_status(engine)
                frame = engine.step()
                self._process_frame(session, frame)
            except Exception as exc:  # keep the thread alive for transient errors
                session.last_error = str(exc)
                logger.exception("Simulation tick failed for %s", engine.vehicle_id)
            session.stop_event.wait(engine.tick_seconds)

    def _sync_security_status(self, engine: VehicleSimulator) -> None:
        with SessionLocal() as db:
            vehicle = db.get(Vehicle, engine.vehicle_id)
            if vehicle is not None:
                engine.set_security_status(vehicle.security_status)

    def _process_frame(self, session: SimulationSession, frame: TelemetryFrame) -> None:
        session.last_message_at = utcnow()

        if not frame.network_connected and session.last_network_connected:
            self._mark_offline(session.vehicle_id)
        session.last_network_connected = frame.network_connected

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
            session = self._resolve_active(request.vehicle_id)
            session.engine.trigger_scenario(request.scenario, request.duration_ticks)
        ws_manager.broadcast_threadsafe(
            {
                "event": "simulation_scenario",
                "data": {"scenario": request.scenario, "vehicle_id": session.vehicle_id},
            }
        )
        return self._status_for(session)

    def set_security_status(self, vehicle_id: str, security_status: str) -> None:
        with self._lock:
            session = self._sessions.get(vehicle_id)
        if session is not None:
            session.engine.set_security_status(security_status)

    @property
    def active_vehicle_id(self) -> str | None:
        with self._lock:
            for vehicle_id in reversed(self._order):
                session = self._sessions[vehicle_id]
                if session.alive and session.state != "stopped":
                    return vehicle_id
        return None

    @property
    def state(self) -> str:
        return self.status().state

    @property
    def active_count(self) -> int:
        with self._lock:
            return sum(1 for s in self._sessions.values() if s.alive and s.state != "stopped")

    def status(self, vehicle_id: str | None = None) -> SimulationStatusOut:
        with self._lock:
            if vehicle_id is not None:
                session = self._sessions.get(vehicle_id)
                if session is None:
                    return SimulationStatusOut(state="idle")
                return self._status_for(session)
            if not self._order:
                return SimulationStatusOut(state="idle")
            return self._status_for(self._sessions[self._order[-1]])

    def sessions(self) -> list[SimulationStatusOut]:
        with self._lock:
            return [self._status_for(self._sessions[v]) for v in self._order]

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _resolve_active(
        self, vehicle_id: str | None, required_state: str | None = None
    ) -> SimulationSession:
        if vehicle_id is not None:
            session = self._sessions.get(vehicle_id)
            if session is None:
                raise NotFoundError("Simulation", vehicle_id)
            if required_state and session.state != required_state:
                raise ConflictError(
                    f"Simulation for {vehicle_id} is '{session.state}', expected '{required_state}'"
                )
            return session
        for vid in reversed(self._order):
            session = self._sessions[vid]
            if session.alive and (required_state is None or session.state == required_state):
                return session
        expected = f" in state '{required_state}'" if required_state else ""
        raise ConflictError(f"No active simulation{expected}")

    def _resolve_targets(self, vehicle_id: str | None) -> list[SimulationSession]:
        if vehicle_id is not None:
            session = self._sessions.get(vehicle_id)
            if session is None:
                raise NotFoundError("Simulation", vehicle_id)
            return [session] if session.state != "stopped" else []
        return [
            self._sessions[vid]
            for vid in self._order
            if self._sessions[vid].state in ("running", "paused")
        ]

    def _status_for(self, session: SimulationSession) -> SimulationStatusOut:
        engine = session.engine
        return SimulationStatusOut(
            state=session.state,  # type: ignore[arg-type]
            vehicle_id=engine.vehicle_id,
            route_id=engine.route.id,
            route_name=engine.route.name,
            speed_kmh=engine.speed_kmh,
            simulation_speed=engine.simulation_speed,
            tick=engine.tick,
            elapsed_seconds=round(engine.tick * engine.tick_seconds, 1),
            started_at=session.started_at,
            mode=engine.mode,
            gps_valid=engine.gps_valid,
            network_connected=engine.network_connected,
            mqtt_connected=self._mqtt.is_connected,
            active_scenarios=engine.active_scenarios,
            last_error=session.last_error,
            last_message_at=session.last_message_at,
        )


simulation_manager = SimulationManager(mqtt_service)
