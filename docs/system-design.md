# System Design

## 1. Runtime processes

| Process | Started by | Lifetime |
|---|---|---|
| Uvicorn/FastAPI | `uvicorn app.main:app` | Until shutdown |
| paho MQTT network thread | `mqtt_service.start()` in lifespan | Until `mqtt_service.stop()` |
| Simulation worker threads | `SimulationManager.start()` (one per vehicle) | Until stop/process exit |
| Browser SPA + WebSocket | User session | Until logout/close |

FastAPI lifespan performs: logging → WebSocket loop capture → table creation (dev only) →
seed → MQTT start. Shutdown reverses it: simulation stop → MQTT stop.

## 2. Sequence: telemetry ingestion

```
Simulator        MQTT broker        Backend subscriber      DB          Detectors      WS clients
   │                  │                     │                │              │              │
   │ publish telemetry│                     │                │              │              │
   ├─────────────────▶│                     │                │              │              │
   │                  ├────────────────────▶│                │              │              │
   │                  │                     │ validate JSON  │              │              │
   │                  │                     │ dedup message  │              │              │
   │                  │                     ├───────────────▶│              │              │
   │                  │                     │ persist sample │              │              │
   │                  │                     │ update status  │              │              │
   │                  │                     ├───────────────▶│              │              │
   │                  │                     │ evaluate       │              │              │
   │                  │                     ├──────────────────────────────▶│              │
   │                  │                     │ drafts         │              │              │
   │                  │                     │ create alerts  │              │              │
   │                  │                     ├───────────────▶│              │              │
   │                  │                     │ commit         │              │              │
   │                  │                     │ broadcast telemetry/alert ──────────────────▶│
```

Failure handling:

- Invalid JSON/schema → logged warning, message dropped (no partial write).
- Unknown vehicle → `NotFoundError`, logged, dropped.
- Duplicate `message_id` → returned as duplicate, no side effects.
- Race on unique index → `IntegrityError` caught, rollback, treated as duplicate.
- Database busy (SQLite) → busy timeout waits up to 30 s; WAL allows concurrent readers.

## 3. Sequence: simulated LOCK

```
Dashboard ──POST /control/lock (JWT)──▶ Route
                                       ├─ role check (admin/operator)
                                       ├─ load vehicle (404 if missing)
                                       ├─ ControlCommand(ACKNOWLEDGED) + Vehicle.security=LOCKED
                                       ├─ AuditLog(vehicle.control.lock)
                                       ├─ commit
                                       ├─ MQTT publish vehicle/{id}/control
                                       ├─ SimulationManager.set_security_status
                                       └─ WebSocket "vehicle_control"
Dashboard ◀── ControlResult(command, security_status, mqtt_published, message)
```

The command record is written even when the broker is down (`mqtt_published=false`), because the
virtual state change is authoritative for the simulation. The API response states explicitly that
the action is simulated.

## 4. Detection rules

All rules receive the new sample plus a snapshot of the previous `VehicleStatus`. They return
`AlertDraft` objects; persistence applies a per-vehicle/per-type cooldown
(`ALERT_COOLDOWN_SECONDS`, default 60 s).

| Rule | Condition | Severity | Notes |
|---|---|---|---|
| `movement_while_locked` | security LOCKED and (speed > 5 km/h or displacement > 30 m) | critical if ignition ON, else high | Repeated at most once per cooldown |
| `ignition_tamper` | LOCKED and ignition ON and previous ignition != ON | critical | Transition-based, no spam |
| `gps_signal_loss` | `gps_valid=false` for exactly N consecutive samples (default 3) | high | One alert per loss streak |
| `network_reconnect` | new `network_connected=true` and previous false | medium | Requires an offline state to have been recorded |
| `geofence_exit` | Haversine distance > radius and latch was inside | high | Latch re-arms below radius − hysteresis |

Validation guards: coordinates must be finite and in range; GPS-invalid samples skip geofencing;
samples older than `TELEMETRY_STALE_SECONDS` skip geofencing.

## 5. Geofence state machine

```
                 distance > radius
   ┌─────────┐ ─────────────────────▶ ┌─────────┐
   │ INSIDE  │                        │ OUTSIDE │
   │ (armed) │ ◀───────────────────── │(latched)│
   └─────────┘  distance < radius-h   └─────────┘
        │                                    │
        └────────── alert once ◀─────────────┘
                (on transition)
```

State is keyed by geofence id and held in memory behind a lock. The alert itself is persisted with
the geofence id, distance and radius in `details`. Reconfiguring a fence resets its latch.

## 6. Simulation state machine (per vehicle)

```
IDLE ──start──▶ RUNNING ──pause──▶ PAUSED
                  │                 │
                  │◀────resume──────┘
                  │
                  └──stop──▶ STOPPED ──start──▶ RUNNING
```

Each vehicle has its own `SimulationSession` (`engine`, worker thread, stop/pause events, state,
error and timing fields) stored in a manager dictionary guarded by an `RLock`. Up to one session per
vehicle is active; different vehicles run concurrently. `GET /api/simulation/sessions` exposes every
session, and the existing single-status endpoint returns the most recent one.

- `start` loads the vehicle and route, creates a fresh engine with a unique `run_id`, and starts a
  daemon thread. A second start for the same vehicle returns **409 Conflict**.
- Each tick: sync security state from the DB → engine step → publish to MQTT (or ingest directly
  when the broker is unavailable) → broadcast a status event.
- Scenarios mutate one session's engine state: `normal`, `theft`, `gps_loss`, `network_disconnected`.
  `gps_loss` and `network_disconnect` accept `duration_ticks` and auto-restore; `theft` and
  `ignition_tamper` persist until `normal`.
- `stop` joins the thread, closes any active trip, marks the vehicle offline and resets ignition.
- Without a vehicle id, pause/resume act on the newest running session and stop ends all sessions.

## 7. Trip lifecycle

| Event | Action |
|---|---|
| Moving + ignition ON + no active trip | Create `Trip(status=active)` with start position |
| Each valid sample of an active trip | Add Haversine segment distance, update max speed, end position, average |
| Ignition OFF | Complete trip |
| Simulation stop | Complete trip with stop time |

The simulation engine reports ignition ON while a vehicle is moving (and while a theft scenario
forces it), so a normal simulated drive produces trips that can be replayed in the dashboard.

## 7b. Replay and export

- `GET /api/vehicles/{id}/trips` lists recorded trips (existing `trips` table).
- `GET /api/vehicles/{id}/history/export?format=geojson|csv` streams the stored history as a
  downloadable file. GeoJSON contains a LineString plus one Point feature per sample; CSV mirrors
  the telemetry columns. Both honour `since`/`until`/`limit`.
- The replay page loads history (optionally bounded by a trip's start/end), then advances an index
  with a timer; the map draws the full track dimmed, the travelled part highlighted and a marker at
  the current sample. No server-side replay state is needed.

Segments longer than 5 km are treated as GPS jumps and excluded from odometer/trip distance.

## 8. Concurrency and consistency

- Each thread uses its own SQLAlchemy `Session` (no sharing across threads).
- SQLite: `check_same_thread=False`, WAL, `foreign_keys=ON`, 30 s busy timeout.
- Simulation pause uses an event; stop uses an event plus a bounded join.
- Manager status is read under `RLock`; geofence latch under its own lock.
- WebSocket connections are guarded by a lock; sends happen on the event loop.
- Idempotency is enforced by the unique `telemetry.message_id` index, not by application locks.

## 9. WebSocket protocol

Endpoint: `/ws/live?token=<JWT>`. Invalid tokens are accepted then closed with code **4401** after an
`error` frame. The server sends a `snapshot` frame on connect, then pushes:

| Event | Payload |
|---|---|
| `telemetry` | vehicle id, position, speed, GPS, ignition, security, simulation status |
| `alert` | alert id, type, severity, description, position, timestamp |
| `alert_acknowledged` | alert id, vehicle id |
| `vehicle_control` | vehicle id, command, security status |
| `vehicle_offline` | vehicle id |
| `simulation` / `simulation_tick` / `simulation_scenario` | simulator state details |
| `pong` | Reply to a client `ping` text frame |

The client reconnects with exponential backoff (1 s → 10 s) while authenticated.

## 10. Performance and capacity notes

- Telemetry writes are O(1) with two composite indexes (`vehicle_id, timestamp` and
  `vehicle_id, created_at`) for history queries.
- Analytics computes distance in Python over a vehicle's samples. Fine for Part 1 datasets; for
  large volumes, precompute per-trip distance or use a time-series extension.
- One simulation tick per second per vehicle; paho and the DB are the limiting factors.
- WebSocket fan-out is per connection and sequential; for large audiences use a pub/sub fan-out.

## 11. Security boundaries

- Browser → API: JWT bearer, role dependency, CORS allow-list.
- Vehicle → broker: username/password (local Mosquitto), no anonymous access.
- API → vehicle: control topic payloads are advisory in this simulation; no real actuator.
- Secrets: environment only; no credentials in code, compose defaults or the database URL in git.

See [security.md](security.md) for the threat model.
