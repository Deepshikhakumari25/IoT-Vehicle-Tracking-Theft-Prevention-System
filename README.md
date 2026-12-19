# 🚘 IoT Vehicle Tracking & Theft Prevention System

A **fully simulated** IoT platform for vehicle tracking and theft prevention: virtual ESP32/GPS
vehicles stream telemetry over MQTT, a FastAPI backend runs geofencing and theft detection, and a
React dashboard visualises the fleet live on OpenStreetMap.

> ⚠️ **Simulation only.** This project never connects to a real vehicle, ignition or immobilizer.
> LOCK/UNLOCK commands only change virtual state in the database and publish to a local MQTT topic.

<p align="left">
  <img alt="Python 3.14" src="https://img.shields.io/badge/python-3.14-3776AB">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.168-009688">
  <img alt="React 19" src="https://img.shields.io/badge/React-19-61DAFB">
  <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-7-3178C6">
  <img alt="MQTT" src="https://img.shields.io/badge/MQTT-Mosquitto-660066">
  <img alt="PostgreSQL / SQLite" src="https://img.shields.io/badge/database-PostgreSQL%20%7C%20SQLite-336791">
</p>

---

## Project overview

**FleetGuard** demonstrates the complete software pipeline of a connected-vehicle security
product without any physical hardware:

```
Virtual vehicle simulator  ──MQTT──▶  Mosquitto broker  ──▶  FastAPI backend
      (deterministic routes,              (authenticated)         │
       theft/GPS/network scenarios)                               ├─▶ SQLAlchemy (SQLite/PostgreSQL)
                                                                 ├─▶ Geofence engine (Haversine)
                                                                 ├─▶ Theft detection engine
                                                                 ├─▶ Notification engine
                                                                 ├─▶ WebSocket fan-out
                                                                 ▼
                                                        React + TypeScript dashboard
                                                        (live map, alerts, analytics,
                                                         simulator console, controls)
```

## Features

- **Virtual vehicles** moving along three real San Francisco routes, with deterministic speed
  variation, headings and timestamps.
- **Multi-vehicle simulation**: run several virtual vehicles concurrently, each with independent
  pause/resume/stop and scenario controls.
- **MQTT telemetry** over authenticated Mosquitto topics (`vehicle/{id}/telemetry|status|control|alerts`),
  with payload validation, QoS 1, reconnection and idempotent ingestion.
- **Live OpenStreetMap tracking** with route history polylines and geofence overlays.
- **Geofencing** using the Haversine great-circle distance, 200 m default radius, hysteresis and
  alert cooldown, ignoring invalid or stale GPS fixes - with full CRUD from the dashboard.
- **Theft detection**: movement while LOCKED, unexpected ignition, GPS signal loss and network
  reconnect-after-outage, with severity levels and acknowledgements.
- **Simulated security controls**: virtual LOCK/UNLOCK with command history and audit trail.
- **Trip replay**: play recorded GPS tracks point by point, inspect recorded trips and export
  history as GeoJSON or CSV.
- **Analytics**: distance, average/max speed, trips, telemetry counts and alert breakdowns.
- **Role-based access**: `admin`, `operator`, `viewer`, JWT authentication, bcrypt password hashing,
  and an admin-only audit-log viewer.
- **Real-time dashboard** with WebSocket updates, in-app notifications and a simulator console.
- **Docker Compose** stack: Mosquitto (authenticated), PostgreSQL 17, backend, nginx-served frontend.
- **Tests**: 92 backend tests (Pytest) and 9 frontend unit tests (Vitest), plus Playwright E2E.

## Screenshots

Captured from the running Docker stack (real data, system Edge browser). All images are in
`docs/screenshots/`.

| | |
|---|---|
| ![Overview](docs/screenshots/overview.png) Overview | ![Live map](docs/screenshots/live-map.png) Live vehicle tracking |
| ![Security center](docs/screenshots/security-center.png) Security center | ![Geofences](docs/screenshots/geofence-management.png) Geofence management |
| ![Route history](docs/screenshots/route-history.png) Route history | ![Analytics](docs/screenshots/analytics.png) Analytics dashboard |
| ![Alerts](docs/screenshots/alerts.png) Alerts & notifications | ![Theft](docs/screenshots/theft-detection-alert.png) Theft detection alert |
| ![Simulation](docs/screenshots/simulation-console.png) Simulation control center | ![GPS](docs/screenshots/gps-disconnection.png) GPS disconnection |
| ![Replay](docs/screenshots/trip-replay.png) Trip replay & export | ![Audit](docs/screenshots/audit-log.png) Audit log |

Mobile responsive layout:

![Mobile responsive dashboard](docs/screenshots/mobile-responsive.png)

## Virtual Simulation Evidence

The images below are genuine captures of the running software - no mock-ups and no image
generation. Every asset is labelled **SOFTWARE / VIRTUAL SIMULATION**. The terminal frames render
the verbatim output of the actual simulator and Mosquitto subscriber; the raw logs are kept in
`social-assets/simulation/evidence/` and the uncomposited UI captures in
`social-assets/simulation/raw/`.

| | |
|---|---|
| ![Virtual vehicle running](social-assets/simulation/01-virtual-vehicle-running.png) Virtual vehicle running (terminal) | ![Live GPS](social-assets/simulation/02-live-gps-coordinates.png) Live GPS coordinates |
| ![Multi vehicle](social-assets/simulation/03-multiple-vehicles-simulation.png) Multiple vehicles simultaneously | ![MQTT telemetry](social-assets/simulation/04-mqtt-telemetry-stream.png) MQTT telemetry stream |
| ![Geofence violation](social-assets/simulation/05-geofence-violation-simulation.png) Geofence violation | ![Theft detection](social-assets/simulation/06-theft-detection-scenario.png) Theft detection scenario |
| ![Lock unlock](social-assets/simulation/07-vehicle-lock-unlock-simulation.png) Simulated lock/unlock | ![GPS disconnection](social-assets/simulation/08-gps-disconnection-scenario.png) GPS disconnection & recovery |

Promotional set (12 graphics built from the same real captures):

- **LinkedIn** (7 × 1200×627) in [`social-assets/linkedin/`](social-assets/linkedin):
  `01-project-cover.png`, `02-live-tracking.png`, `03-multiple-vehicles.png`,
  `04-mqtt-telemetry.png`, `05-geofence-alerts.png`, `06-theft-prevention.png`,
  `07-architecture-and-tech-stack.png`
- **Instagram** (5 × 1080×1350, 4:5) in [`social-assets/instagram/`](social-assets/instagram):
  `01-project-cover.png`, `02-live-tracking.png`, `03-multiple-vehicles-mqtt.png`,
  `04-geofence-and-theft-detection.png`, `05-simulation-and-github.png`

Every graphic embeds the actual simulation screenshots, carries a SOFTWARE / VIRTUAL SIMULATION
label, and states that no physical ESP32, GPS module or vehicle was tested. The GitHub URL appears
in the final graphic of each platform.

### How the software simulation works

```
Virtual vehicle (deterministic route engine, real SF waypoints)
      │  TelemetryPayload JSON
      ▼
paho-mqtt publisher ──▶ authenticated Mosquitto broker
      │
      ▼
FastAPI MQTT subscriber ──▶ validation (Pydantic) ──▶ idempotent ingest
      │
      ├─▶ SQLAlchemy (SQLite / PostgreSQL)
      ├─▶ Haversine geofence engine (hysteresis + cooldown)
      ├─▶ theft detection (locked movement, ignition, GPS loss, reconnect)
      └─▶ alerts / notifications ──▶ WebSocket ──▶ React dashboard
```

Positions are interpolated along real San Francisco street waypoints using the Haversine
great-circle distance; there is no ESP32, GPS receiver, GSM modem or vehicle. LOCK/UNLOCK only
changes virtual state in the database and publishes to a local MQTT topic - no immobilizer exists.

## Technology stack

| Layer | Technology | Version used |
|---|---|---|
| Backend | FastAPI + Uvicorn | 0.168.3 / 0.58.0 |
| ORM / DB | SQLAlchemy + Alembic | 2.1.10 / 1.20.1 |
| Validation | Pydantic v2 + pydantic-settings | 2.14.4 / 2.16.4 |
| Auth | PyJWT + bcrypt | 2.15.1 / 5.1.0 |
| Messaging | Eclipse Mosquitto + paho-mqtt | Mosquitto 2 / 2.2.0 |
| Databases | SQLite (dev) / PostgreSQL 17 (Docker) | psycopg 3.3.10, pg8000 1.31.8 |
| Frontend | React + TypeScript + Vite | 19.3 / 7.1 / 7.3.8 |
| UI | Tailwind CSS v4, Leaflet, Recharts | 4.3.5, 1.9.4, 3.11 |
| Testing | Pytest, Vitest, Playwright | 9.2.0, 4.1.12, 1.66.1 |
| Simulation | Custom deterministic Python engine | Python 3.14.6 |

> Native-module note: this Windows host has an Application Control policy that blocks some `.node`
> and DLL binaries. The project therefore uses **Rollup's official WASM build** for the frontend and
> **pg8000** (pure Python) for local PostgreSQL access; Linux/Docker uses psycopg normally. See
> [Limitations](#limitations).

## Repository layout

```
IoT-Vehicle-Tracking-Theft-Prevention-System/
├── backend/                 FastAPI service, models, services, tests, Alembic
│   ├── app/
│   │   ├── api/routes/       REST + WebSocket endpoints
│   │   ├── core/            config, DB, security, errors, logging, deps
│   │   ├── models/          SQLAlchemy models (10 domain tables)
│   │   ├── schemas/         Pydantic v2 request/response contracts
│   │   ├── services/        MQTT, telemetry, geofence, theft, analytics, simulation
│   │   ├── simulation/      deterministic engine + predefined routes
│   │   ├── main.py          app factory + lifespan
│   │   └── seed.py          idempotent demo seed
│   ├── alembic/             migrations (verified on SQLite and PostgreSQL)
│   ├── tests/               78 Pytest tests
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/                React + TypeScript dashboard
│   ├── src/pages/           Overview, Map, Vehicles, Alerts, Analytics, Simulation
│   ├── src/components/      Layout, UI primitives, icons
│   ├── src/context/         Auth + live WebSocket providers
│   ├── e2e/                 Playwright spec
│   ├── nginx.conf
│   └── Dockerfile
├── simulator/               Standalone MQTT virtual vehicle CLI
├── mqtt/                    Mosquitto config + credential entrypoint
├── docs/                    Architecture, design, schema, API, simulation, security, testing
├── docker-compose.yml
├── .env.example
└── README.md
```

## Installation

### Prerequisites

- Python **3.14+** (`py` on Windows)
- Node.js **24+** and npm
- Docker Desktop (for Mosquitto/PostgreSQL, or the full stack)

### 1. Clone / enter the project

```powershell
cd C:\projects\IoT-Vehicle-Tracking-Theft-Prevention-System
```

### 2. Create the Python environment (inside the project)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
```

### 3. Install frontend dependencies

```powershell
cd frontend
npm install
cd ..
```

### 4. Configure the environment

```powershell
Copy-Item .env.example .env
```

Edit `.env` and set at least:

| Variable | Purpose |
|---|---|
| `JWT_SECRET` | Random 48-byte secret (`python -c "import secrets;print(secrets.token_urlsafe(48))"`) |
| `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` | First dashboard login |
| `MQTT_USERNAME` / `MQTT_PASSWORD` | Local broker credentials |
| `POSTGRES_PASSWORD` | Only needed for the Docker Postgres stack |

`.env` is git-ignored. Nothing secret is committed.

## Running the project

### Option A - full Docker stack (recommended)

```powershell
docker compose up --build
```

| Service | URL |
|---|---|
| Dashboard | http://localhost:3080 |
| API + Swagger UI | http://localhost:8765/docs |
| Health check | http://localhost:8765/api/health |
| MQTT broker | `localhost:18830` (authenticated) |
| PostgreSQL | `localhost:55432` |

The backend runs `alembic upgrade head` before starting. Log in with the
`SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` from `.env`.

Optional standalone MQTT vehicle in the compose network:

```powershell
docker compose --profile simulator up simulator
```

### Option B - local development

Start the broker (and optionally Postgres) from Compose:

```powershell
docker compose up -d mosquitto
```

Run the backend on port **8765** (SQLite by default, tables auto-created, demo data seeded):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8765 --reload
```

Run the dashboard:

```powershell
cd frontend
npm run dev
```

Open http://localhost:5173.

> Port 8765 is used because 8000 may be occupied on shared machines; change it in both the
> uvicorn command and `frontend/vite.config.ts` (`VITE_PROXY_TARGET`) if needed.

### Database migrations

```powershell
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m alembic current
```

For local development the backend can also auto-create tables (`AUTO_CREATE_TABLES=true`).
Production/Docker disables that and relies on Alembic.

## Simulation instructions

Open **Simulation** in the dashboard and press **Start**, or drive it from Swagger
(`POST /api/simulation/start`):

```json
{
  "vehicle_id": "VEH-001",
  "route_id": "sf-embarcadero",
  "speed_kmh": 40,
  "simulation_speed": 1,
  "loop": true
}
```

Available scenarios (`POST /api/simulation/scenario`):

| Scenario | Effect |
|---|---|
| `theft` | Locks the vehicle and turns ignition ON while it keeps moving |
| `ignition_tamper` | Ignition ON while LOCKED |
| `gps_loss` / `gps_restore` | Drops/restores the GPS fix (position freezes while lost) |
| `network_disconnect` / `network_restore` | Simulates an outage; reconnect raises an alert |
| `stop_motion` | Vehicle stops moving |
| `normal` | Clears injected scenario state |

Predefined routes: `sf-embarcadero`, `sf-golden-gate`, `sf-mission`.

### Standalone MQTT simulator (virtual ESP32)

```powershell
.\.venv\Scripts\python.exe simulator\run_simulator.py --vehicle-id VEH-001 --route sf-embarcadero
.\.venv\Scripts\python.exe simulator\run_simulator.py --scenario theft --duration 30
.\.venv\Scripts\python.exe simulator\run_simulator.py --no-mqtt --duration 5   # print only
```

The CLI reads control messages from `vehicle/{id}/control` (LOCK, UNLOCK, PAUSE, RESUME, STOP,
GPS_LOSS, GPS_RESTORE, NETWORK_DISCONNECT, NETWORK_RESTORE, SCENARIO, SPEED).

See [docs/simulation-guide.md](docs/simulation-guide.md) for details.

## API documentation

Interactive docs are generated automatically:

- Swagger UI: http://localhost:8765/docs
- ReDoc: http://localhost:8765/redoc
- OpenAPI JSON: http://localhost:8765/openapi.json

Authentication: `POST /api/auth/login` returns a JWT; send `Authorization: Bearer <token>`.
Live updates: `ws://localhost:8765/ws/live?token=<JWT>`.

Core endpoints: `GET /api/health`, `/api/vehicles`, `/api/vehicles/{id}/location|history|trips|analytics`,
`/api/vehicles/{id}/history/export?format=geojson|csv`, `/api/alerts`, `/api/notifications`,
`/api/simulation/status|sessions`, `POST /api/simulation/start|pause|resume|stop|scenario`,
`POST /api/vehicles/{id}/control/lock|unlock`.

Full reference: [docs/api-documentation.md](docs/api-documentation.md).

## Testing

```powershell
# Backend (92 tests)
cd backend
..\.venv\Scripts\python.exe -m pytest -q

# Frontend unit tests (9 tests)
cd ..\frontend
npm test

# Frontend production build
npm run build

# Playwright E2E (backend + frontend must be running; credentials via env)
$env:E2E_EMAIL="admin@vtp.io"; $env:E2E_PASSWORD="<your seed password>"
npx playwright install chromium
npm run test:e2e
# If the Chromium build is blocked by policy on this host:
$env:E2E_CHANNEL="msedge"; npm run test:e2e
```

See [docs/testing-strategy.md](docs/testing-strategy.md) for the full strategy and actual results.

## Documentation

| Document | Contents |
|---|---|
| [docs/architecture.md](docs/architecture.md) | Components, data flow, folder structure, decisions |
| [docs/system-design.md](docs/system-design.md) | Runtime flows, state machines, concurrency, failure handling |
| [docs/database-schema.md](docs/database-schema.md) | ERD, tables, indexes, relationships, migrations |
| [docs/api-documentation.md](docs/api-documentation.md) | Endpoint reference, examples, WebSocket protocol |
| [docs/simulation-guide.md](docs/simulation-guide.md) | Routes, scenarios, standalone simulator, determinism |
| [docs/security.md](docs/security.md) | Threat model, authN/Z, secrets, MQTT security, limitations |
| [docs/testing-strategy.md](docs/testing-strategy.md) | Test pyramid, coverage areas, commands, results |
| [docs/development-checklist.md](docs/development-checklist.md) | Part 1 completion checklist and Part 2 backlog |

## Limitations

- **No physical hardware**: no ESP32, GPS, GSM, relay or real vehicle. Telemetry is synthetic.
- **Simulated controls only**: LOCK/UNLOCK change virtual state; there is no ignition cutoff.
- In-memory geofence latches, simulation sessions and WebSocket fan-out assume a single backend
  worker. Multi-worker deployments would need Redis (or sticky sessions) for shared state.
- The MQTT broker is local and dev-configured; TLS and per-device certificates are not set up.
- JWT access tokens only (no refresh tokens, revocation list or MFA yet).
- OpenStreetMap tiles need internet access in the browser; the rest works offline.
- On this Windows host an Application Control policy blocks certain native binaries:
  - psycopg's libpq DLL → local PostgreSQL access uses **pg8000**; Docker uses psycopg.
  - Rollup/Rolldown `.node` bindings → frontend uses **Vite 7 + Rollup WASM**.
- Playwright E2E requires downloading a browser and running services; it is not part of the default
  unit-test loop. On this host the bundled Chromium is blocked by the Application Control policy,
  so E2E runs use the allow-listed system Microsoft Edge (`E2E_CHANNEL=msedge`).
- Simulation sessions are kept in memory in a single backend process.

## Future improvements

- Redis-backed shared state and horizontal scaling.
- Refresh tokens, token revocation, MFA and per-vehicle API keys for device auth.
- MQTT over TLS with per-device certificates; production-grade broker ACLs.
- Alert delivery via email/webhook/Slack and notification preferences.
- Map clustering and heatmaps.
- Prometheus metrics, structured JSON logging and OpenTelemetry traces.
- Published container images and automated security scanning.
- Hardware-in-the-loop adapter (kept isolated behind the same simulation interface).

## License

MIT - see [LICENSE](LICENSE).
