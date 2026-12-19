# Simulation Guide

Everything in this project is virtual: no ESP32, GPS module, GSM modem, relay, sensor or vehicle is
required. The simulator produces realistic GPS telemetry that flows through the same MQTT and
backend pipeline a real device would use.

## 1. Predefined routes

| Route id | Name | Start | Length |
|---|---|---|---|
| `sf-embarcadero` | Embarcadero Waterfront Loop | 37.7955, -122.3937 (Ferry Building) | 5.94 km |
| `sf-golden-gate` | Golden Gate Park to Ocean Beach | 37.7694, -122.4862 (Panhandle) | 14.10 km |
| `sf-mission` | Mission District Circuit | 37.7599, -122.4148 | 7.02 km |

Routes are polylines of real street-level waypoints. The engine interpolates along them using
Haversine cumulative distances; a full lap wraps around when `loop=true`.

## 2. Backend-managed simulation (dashboard / API)

Dashboard: **Simulation** page. API equivalent:

```http
POST /api/simulation/start
{ "vehicle_id": "VEH-001", "route_id": "sf-embarcadero",
  "speed_kmh": 40, "simulation_speed": 1, "loop": true }
```

Then:

| Action | Endpoint |
|---|---|
| Pause | `POST /api/simulation/pause` |
| Resume | `POST /api/simulation/resume` |
| Stop | `POST /api/simulation/stop` |
| Status | `GET /api/simulation/status` |
| Change speed / route | Stop, then start with new parameters |
| Inject scenario | `POST /api/simulation/scenario` |

Speed (`speed_kmh`) is the vehicle's speed; `simulation_speed` is a time multiplier that advances
more route distance per tick (useful for quick demos).

Only one session per vehicle can be active, but several vehicles can run concurrently. Pause,
resume and stop accept an optional target:

```http
POST /api/simulation/pause      { "vehicle_id": "VEH-002" }
POST /api/simulation/stop       { "vehicle_id": "VEH-002" }
GET  /api/simulation/sessions
```

Without a `vehicle_id`, pause/resume target the most recently started active session and stop ends
all sessions.

## 3. Scenarios

| Scenario | Behaviour | How it clears |
|---|---|---|
| `theft` | Vehicle is locked, ignition ON, keeps moving | `normal` or stop |
| `ignition_tamper` | Ignition ON while locked | `normal` |
| `gps_loss` | `gps_valid=false`; last fix frozen; geofencing skipped | `gps_restore`, `duration_ticks`, or auto |
| `gps_restore` | GPS valid again | — |
| `network_disconnect` | Frames are not published; vehicle marked offline | `network_restore` or duration |
| `network_restore` | Publishing resumes; reconnect alert if status was offline | — |
| `stop_motion` | Speed drops to 0 | `normal` |
| `normal` | Clears GPS/network/motion/mode scenario state | — |

Expected detections:

- `theft` → `movement_while_locked` (critical with ignition ON) and `ignition_tamper`.
- Continuing the route past 200 m from the seeded geofence → `geofence_exit`.
- `gps_loss` for 3+ samples → `gps_signal_loss`.
- `network_disconnect` then `network_restore` → `network_reconnect`.

## 4. Standalone MQTT simulator (virtual ESP32)

`simulator/run_simulator.py` is an independent process that publishes to the broker; it does not
need the FastAPI backend. The backend (if running) consumes the same messages.

```powershell
# 10 minutes of a vehicle on the Mission route
.\.venv\Scripts\python.exe simulator\run_simulator.py `
  --vehicle-id VEH-003 --route sf-mission --speed 35 --duration 600

# Theft scenario, faster time
.\.venv\Scripts\python.exe simulator\run_simulator.py --scenario theft --sim-speed 5 --duration 30

# Print telemetry without a broker
.\.venv\Scripts\python.exe simulator\run_simulator.py --no-mqtt --duration 5
```

Options: `--vehicle-id`, `--route`, `--speed`, `--sim-speed`, `--tick`, `--duration`, `--scenario`,
`--scenario-ticks`, `--run-id`, `--mqtt-host`, `--mqtt-port`, `--mqtt-username`, `--mqtt-password`,
`--no-mqtt`, `--quiet`.

## 5. MQTT control channel

While the standalone simulator runs it subscribes to `vehicle/{vehicle_id}/control`:

```powershell
# Requires a mosquitto client (inside the broker container):
docker exec -it iot-vtp-mosquitto mosquitto_pub -h localhost -u vtp -P <password> `
  -t vehicle/VEH-001/control -m '{\"command\":\"LOCK\"}'
```

Supported commands: `LOCK`, `UNLOCK`, `PAUSE`, `RESUME`, `STOP`, `GPS_LOSS`, `GPS_RESTORE`,
`NETWORK_DISCONNECT`, `NETWORK_RESTORE`, `SCENARIO` (with `scenario` field), `SPEED` (with
`speed_kmh`). The backend publishes LOCK/UNLOCK control messages when you use the security control
API.

## 6. Determinism

The engine deliberately avoids randomness:

- Speed variation is `speed * (1 + 0.08 * sin(tick / 7))`.
- Route position is a pure function of accumulated distance.
- Message IDs are `{run_id}-{tick}`; pass a fixed `--run-id` to reproduce an identical stream.
- Tests instantiate two engines with identical parameters and assert identical frames.

## 7. GPS loss and network loss semantics

- **GPS loss**: the vehicle keeps moving internally but reports the last known fix with
  `gps_valid=false`. Geofencing ignores it; theft detection counts consecutive invalid fixes.
- **Network loss**: the simulator suppresses publishing and the backend records the vehicle as
  offline (via the simulation manager). On restore, the next frame carries
  `network_connected=true`, which triggers `network_reconnect` because the stored status was
  offline.

## 8. Troubleshooting

| Symptom | Check |
|---|---|
| `mqtt_connected: false` in status | Broker container running? `docker ps --filter name=iot-vtp-mosquitto` |
| MQTT auth failure | `MQTT_USERNAME` / `MQTT_PASSWORD` match the broker container env |
| No telemetry in history | Start simulation; check backend logs; verify `VEH-001` exists |
| Map is grey | Browser needs internet access for OpenStreetMap tiles |
| Vehicle does not move on map | `Follow selected vehicle` enabled? Is the simulation running? |
| Port already in use | Backend default here is 8765; Vite is 5173 |

## 9. Simulation limitations

- Roads are approximated by straight segments between waypoints (no turn-by-turn routing).
- No sensor noise beyond deterministic speed variation; no multipath or satellite geometry.
- One backend-managed vehicle at a time; multiple standalone simulator processes are possible.
- The control channel is advisory and local - there is no physical actuator.
