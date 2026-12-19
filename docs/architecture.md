# Architecture

## 1. Goals and non-goals

**Goals**

- Demonstrate a complete connected-vehicle security pipeline using only software.
- Keep every layer swappable: a real telemetry source could replace the simulator without
  changing the ingestion, detection or dashboard layers.
- Be reproducible: deterministic routes, seeded scenarios and idempotent ingestion.
- Be safe: no code path can touch a real ignition or immobilizer.

**Non-goals (Part 1)**

- Physical hardware integration (ESP32, GPS, GSM, relays).
- Production multi-tenant deployment or horizontal scaling.
- Real-time video, OTA firmware updates or CAN-bus analysis.

## 2. System context

```
┌──────────────────────┐        MQTT (auth, QoS 1)        ┌──────────────────────┐
│  Virtual vehicle     │ ──────────────────────────────▶ │  Mosquitto broker    │
│  simulator           │                                 │  port 1883 (host     │
│  · route engine      │ ◀────────────────────────────── │  18830)              │
│  · scenario injector │        control topic            └──────────┬───────────┘
└──────────────────────┘                                            │
                                                                    │ telemetry
                                                                    ▼
┌───────────────────────────────────────────────────────────────────────────────────┐
│ FastAPI backend                                                                   │
│                                                                                   │
│  MQTT subscriber ─▶ TelemetryService ─▶ SQLAlchemy ─▶ SQLite / PostgreSQL          │
│                         │                                                         │
│                         ├─▶ GeofenceService (Haversine, hysteresis, cooldown)    │
│                         ├─▶ TheftDetection (locked movement, ignition, GPS loss)  │
│                         ├─▶ Alerting (alerts + notifications + MQTT alerts topic) │
│                         ├─▶ TripTracker                                          │
│                         └─▶ WebSocket manager ─────────────────┐                  │
│                                                                 │                  │
│  REST API (JWT, RBAC) ◀──── React dashboard ◀───────────────────┘                  │
│  SimulationManager ──▶ VehicleSimulator ──▶ MQTT publisher                        │
└───────────────────────────────────────────────────────────────────────────────────┘
```

## 3. Components

| Component | Code | Responsibility |
|---|---|---|
| Simulation engine | `backend/app/simulation/engine.py` | Deterministic movement along a polyline, GPS/network/ignition/scenario state |
| Route catalogue | `backend/app/simulation/routes.py` | Three real SF routes with Haversine distances |
| Simulation manager | `backend/app/services/simulation_manager.py` | One background thread per vehicle, MQTT publishing, fallback ingestion, per-session controls |
| MQTT integration | `backend/app/services/mqtt_service.py` | Connect/subscribe/publish, validation, reconnect, logging |
| MQTT bus | `backend/app/services/mqtt_bus.py` | Decouples services from the MQTT client to avoid import cycles |
| Telemetry pipeline | `backend/app/services/telemetry_service.py` | Idempotent persistence, state updates, detectors, trips, WS fan-out |
| Geofence engine | `backend/app/services/geofence_service.py` | Haversine distance, latch + hysteresis, stale/invalid GPS guards |
| Theft detection | `backend/app/services/theft_detection.py` | Rule evaluation producing alert drafts |
| Alerting | `backend/app/services/alerting.py` | Cooldown, alert + notification persistence, MQTT/WS broadcast |
| Analytics | `backend/app/services/analytics_service.py` | Distance, speed, trips and alert aggregates |
| WebSocket manager | `backend/app/services/websocket_manager.py` | Thread-safe broadcast to browser clients |
| REST API | `backend/app/api/routes/*` | Auth, vehicles, telemetry, simulation, alerts, notifications, geofences, audit |
| Dashboard | `frontend/src` | React SPA: overview, live map with geofence CRUD, vehicles, alerts, analytics, replay, audit, multi-session simulator |

## 4. Layering

```
API routes (HTTP/WS boundary, auth dependencies, status codes)
        │
Services (business rules, detection, simulation, MQTT)
        │
Models / Schemas (SQLAlchemy persistence, Pydantic contracts)
        │
Core (settings, database session, JWT/bcrypt, errors, time, logging)
```

Rules:

- Routes never contain detection logic; services never depend on FastAPI.
- Every external input is validated by a Pydantic schema before persistence.
- All database access goes through a `Session`; background threads create their own sessions.
- Cross-cutting errors use `AppError` subclasses mapped to one structured JSON shape.

## 5. Data flow

### Telemetry (normal path)

1. Simulator advances the route engine and emits a frame.
2. `SimulationManager` builds a `TelemetryPayload` and publishes to
   `vehicle/{id}/telemetry` (QoS 1).
3. Mosquitto delivers to the backend subscriber.
4. Payload JSON is validated (coordinate ranges, speed, timestamp, enums, size limit).
5. `message_id` is checked against the unique index → duplicates are dropped.
6. The sample is persisted; `Vehicle` and `VehicleStatus` are updated.
7. Geofence and theft detectors propose alert drafts.
8. Alerts are persisted with cooldown, notifications created, MQTT alert topics published.
9. Trips are started/updated/closed.
10. A WebSocket event pushes the sample to connected dashboards.

### Fallback path

If the broker is unavailable, the simulation manager ingests frames directly through the same
`ingest_telemetry` service. The dashboard keeps working with identical detection behaviour; only
the MQTT hop is skipped (visible as "fallback" in the UI).

## 6. MQTT topic design

| Topic | Direction | Producer | Consumer |
|---|---|---|---|
| `vehicle/{vehicle_id}/telemetry` | vehicle → backend | simulator | backend subscriber |
| `vehicle/{vehicle_id}/status` | backend → clients | backend | external consumers / logs |
| `vehicle/{vehicle_id}/control` | dashboard → vehicle | backend control API | standalone simulator |
| `vehicle/{vehicle_id}/alerts` | backend → clients | backend alerting | external consumers |

Telemetry payload (validated by `TelemetryPayload`):

```json
{
  "vehicle_id": "VEH-001",
  "latitude": 37.7955,
  "longitude": -122.3937,
  "speed": 42.5,
  "heading": 90.0,
  "timestamp": "2026-12-19T13:15:01.047885Z",
  "gps_valid": true,
  "ignition_status": "ON",
  "security_status": "UNLOCKED",
  "simulation_status": "normal",
  "network_connected": true,
  "message_id": "sim-1a2b3c4d-42"
}
```

`message_id` provides idempotency across QoS 1 redelivery and the HTTP fallback.

## 7. Runtime topology

Single backend process, three concurrency domains:

| Domain | Mechanism | Shared state |
|---|---|---|
| HTTP/WebSocket requests | asyncio (Uvicorn) | SQLAlchemy sessions per request |
| MQTT callbacks | paho network thread | Own DB session per message |
| Simulation ticks | one daemon thread per simulated vehicle | Own DB session per tick |

SQLite runs in WAL mode with a 30 s busy timeout and `foreign_keys=ON`; PostgreSQL uses MVCC.
WebSocket broadcasts from worker threads are marshalled onto the asyncio loop with
`run_coroutine_threadsafe`.

## 8. Key design decisions

| Decision | Rationale | Trade-off |
|---|---|---|
| Deterministic simulation (sine speed variation, no RNG) | Reproducible demos and tests | Less "noisy" than real GPS |
| Haversine everywhere | Correct metre-scale distances at city scale | Ignores road network routing |
| Shared ingestion for MQTT and fallback | One code path for detection | Requires idempotent message IDs |
| In-memory geofence latches | Simple, fast, no extra infra | Not shared across workers |
| String enums stored as VARCHAR | Portable between SQLite/Postgres, easy to extend | No DB-level enum constraint |
| Naive UTC datetimes | Consistent comparisons on SQLite and Postgres | API clients must treat values as UTC |
| JWT bearer + bcrypt | Stateless, standard, no server session store | No revocation until expiry |
| Simulation inside the backend | One-command demo, API-controllable, multiple vehicles concurrently | Sessions are in-memory and limited to one backend process |
| Standalone simulator reuses the engine | No duplicate movement logic | Imports backend package via path shim |

## 9. Deployment view

```
docker compose
├── mosquitto      eclipse-mosquitto:2, credentials generated at start
├── postgres       postgres:17-alpine, volume postgres_data
├── backend        Python 3.14-slim, Alembic upgrade + Uvicorn :8000
├── frontend       nginx :80 (host 3000), proxies /api and /ws to backend
└── simulator      optional profile, runs the MQTT vehicle CLI
```

The frontend container is static after build; nginx handles SPA fallback and API/WS proxying, so the
browser uses one origin and no CORS configuration is needed in the Docker stack.

## 10. Extension points

- `TelemetryPayload` → add fields (e.g., fuel level, door state) and extend detectors.
- `VehicleSimulator` → add route sources (GPX import, road-network routing).
- `simulator/run_simulator.py` → swap MQTT publishing for a physical gateway without touching
  backend ingest.
- `MqttBus` → replace with another message backbone (Kafka, NATS) behind the same function.
- `analytics_service` → move aggregates to materialised views or a time-series store.
