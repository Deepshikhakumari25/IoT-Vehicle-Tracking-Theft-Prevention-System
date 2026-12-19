#!/usr/bin/env python
"""Standalone virtual vehicle simulator (MQTT publisher).

This is the "virtual ESP32 + GPS module": it generates deterministic GPS
telemetry and publishes it to the local Mosquitto broker, without needing the
FastAPI backend to be running. The backend subscribes to the same topics.

Run from the repository root:

    python simulator/run_simulator.py --vehicle-id VEH-001 --route sf-embarcadero
    python simulator/run_simulator.py --scenario theft --duration 60
    python simulator/run_simulator.py --no-mqtt --duration 10   # print only

Control channel (while running):
    vehicle/<vehicle_id>/control   {"command": "LOCK" | "UNLOCK" | "PAUSE" |
                                    "RESUME" | "STOP" | "GPS_LOSS" | "GPS_RESTORE" |
                                    "NETWORK_DISCONNECT" | "NETWORK_RESTORE" |
                                    "SCENARIO", "scenario": "theft"}
"""

from __future__ import annotations

import argparse
import json
import signal
import sys
import threading
import time
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

import paho.mqtt.client as mqtt  # noqa: E402
from paho.mqtt.enums import CallbackAPIVersion  # noqa: E402

from app.core.time import utcnow  # noqa: E402
from app.models.enums import IgnitionStatus, SecurityStatus  # noqa: E402
from app.schemas.telemetry import TelemetryPayload  # noqa: E402
from app.simulation.engine import VehicleSimulator  # noqa: E402
from app.simulation.routes import get_route, list_routes  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Virtual vehicle MQTT simulator")
    parser.add_argument("--vehicle-id", default="VEH-001")
    parser.add_argument("--route", default="sf-embarcadero", choices=[r.id for r in list_routes()])
    parser.add_argument("--speed", type=float, default=45.0, help="km/h")
    parser.add_argument("--sim-speed", type=float, default=1.0, help="time multiplier")
    parser.add_argument("--tick", type=float, default=1.0, help="seconds between samples")
    parser.add_argument("--duration", type=float, default=None, help="seconds (default: until Ctrl+C)")
    parser.add_argument(
        "--scenario",
        default=None,
        choices=["theft", "gps_loss", "network_disconnect", "ignition_tamper"],
    )
    parser.add_argument("--scenario-ticks", type=int, default=None)
    parser.add_argument("--run-id", default=None, help="deterministic message id prefix")
    parser.add_argument("--mqtt-host", default="localhost")
    parser.add_argument("--mqtt-port", type=int, default=18830)
    parser.add_argument("--mqtt-username", default=None)
    parser.add_argument("--mqtt-password", default=None)
    parser.add_argument("--no-mqtt", action="store_true", help="print telemetry instead of publishing")
    parser.add_argument("--quiet", action="store_true")
    return parser.parse_args()


class SimulatorRuntime:
    def __init__(self, engine: VehicleSimulator) -> None:
        self.engine = engine
        self.paused = threading.Event()
        self.stopped = threading.Event()

    def handle_control(self, command: str, payload: dict) -> None:
        command = command.upper()
        if command == "LOCK":
            self.engine.set_security_status(SecurityStatus.LOCKED.value)
        elif command == "UNLOCK":
            self.engine.set_security_status(SecurityStatus.UNLOCKED.value)
        elif command == "PAUSE":
            self.paused.set()
        elif command == "RESUME":
            self.paused.clear()
        elif command == "STOP":
            self.stopped.set()
        elif command == "GPS_LOSS":
            self.engine.trigger_scenario("gps_loss")
        elif command == "GPS_RESTORE":
            self.engine.trigger_scenario("gps_restore")
        elif command == "NETWORK_DISCONNECT":
            self.engine.trigger_scenario("network_disconnect")
        elif command == "NETWORK_RESTORE":
            self.engine.trigger_scenario("network_restore")
        elif command == "SCENARIO":
            scenario = payload.get("scenario", "normal")
            self.engine.trigger_scenario(scenario, payload.get("duration_ticks"))
        elif command == "SPEED":
            self.engine.speed_kmh = float(payload.get("speed_kmh", self.engine.speed_kmh))
        else:
            print(f"[control] unknown command: {command}")
            return
        print(f"[control] applied {command}")


def main() -> int:
    args = parse_args()
    route = get_route(args.route)
    run_id = args.run_id or f"sim-{uuid.uuid4().hex[:8]}"
    engine = VehicleSimulator(
        vehicle_id=args.vehicle_id,
        route=route,
        speed_kmh=args.speed,
        simulation_speed=args.sim_speed,
        tick_seconds=args.tick,
        loop=True,
        run_id=run_id,
        clock=utcnow,
    )
    runtime = SimulatorRuntime(engine)
    if args.scenario:
        engine.trigger_scenario(args.scenario, args.scenario_ticks)

    client: mqtt.Client | None = None
    if not args.no_mqtt:
        client = mqtt.Client(
            CallbackAPIVersion.VERSION2,
            client_id=f"vsim-{args.vehicle_id}-{uuid.uuid4().hex[:5]}",
        )
        if args.mqtt_username:
            client.username_pw_set(args.mqtt_username, args.mqtt_password)

        def on_connect(c: mqtt.Client, _u, _f, reason_code, _p) -> None:
            if reason_code == 0:
                c.subscribe(f"vehicle/{args.vehicle_id}/control", qos=1)
                print(f"[mqtt] connected to {args.mqtt_host}:{args.mqtt_port}")
            else:
                print(f"[mqtt] connection refused: {reason_code}")

        def on_message(_c, _u, message: mqtt.MQTTMessage) -> None:
            try:
                payload = json.loads(message.payload.decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                print("[control] invalid JSON payload")
                return
            runtime.handle_control(str(payload.get("command", "")), payload)

        client.on_connect = on_connect
        client.on_message = on_message
        client.connect(args.mqtt_host, args.mqtt_port, 30)
        client.loop_start()
        time.sleep(0.5)  # let the subscription settle

    def _stop(_signum=None, _frame=None) -> None:
        runtime.stopped.set()

    signal.signal(signal.SIGINT, _stop)
    signal.signal(signal.SIGTERM, _stop)

    print(
        f"[sim] vehicle={args.vehicle_id} route='{route.name}' ({route.distance_km:.2f} km) "
        f"run_id={run_id}"
    )
    started = time.monotonic()
    try:
        while not runtime.stopped.is_set():
            if runtime.paused.is_set():
                time.sleep(0.1)
                continue
            if args.duration is not None and time.monotonic() - started >= args.duration:
                break
            frame = engine.step()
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
            if not args.quiet:
                print(
                    f"t={frame.tick:04d} lat={frame.latitude:.6f} lon={frame.longitude:.6f} "
                    f"speed={frame.speed_kmh:5.1f} km/h gps={frame.gps_valid} "
                    f"ign={frame.ignition_status} sec={frame.security_status} "
                    f"mode={frame.simulation_status}"
                )
            if client is not None and frame.network_connected:
                client.publish(
                    f"vehicle/{frame.vehicle_id}/telemetry",
                    payload.model_dump_json(),
                    qos=1,
                )
            time.sleep(args.tick)
    finally:
        if client is not None:
            client.loop_stop()
            client.disconnect()
        print("[sim] stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
