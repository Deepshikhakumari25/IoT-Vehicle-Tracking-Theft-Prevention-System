# Final Portfolio Readiness Audit

**Project:** IoT Vehicle Tracking & Theft Prevention System ("FleetGuard")
**Repository:** https://github.com/Deepshikhakumari25/IoT-Vehicle-Tracking-Theft-Prevention-System
**Audit date:** 2026-12-19
**Audit baseline commit:** `3d33fd9`
**Auditor roles:** Senior QA Engineer, DevOps Engineer, GitHub Repository Auditor

## 1. Project overview

A fully simulated IoT vehicle-tracking and theft-prevention platform. Virtual vehicles drive
predefined San Francisco routes and publish GPS telemetry over authenticated MQTT (with an HTTP
fallback). A FastAPI backend validates and persists telemetry, runs Haversine geofencing and theft
detection, tracks trips, records audit logs and pushes live updates over WebSocket. A React +
TypeScript dashboard provides a live map, vehicle management, geofence CRUD, alerts and
notifications, analytics, trip replay/export, an admin audit viewer and a multi-vehicle simulation
console.

All vehicle operations are virtual. The codebase contains no ignition-cutoff, immobilizer or
hardware-control capability.

## 2. Implemented features

- Deterministic virtual vehicle simulator with three real SF routes, speed variation, headings,
  ignition, GPS loss, network loss, theft and stop/restart scenarios.
- Multi-vehicle simulation sessions with per-vehicle pause/resume/stop and scenario injection.
- Authenticated Mosquitto MQTT pipeline (`telemetry`, `status`, `control`, `alerts` topics),
  payload validation, QoS 1, reconnection, idempotent ingestion via unique message IDs.
- Haversine geofencing with 200 m default radius, hysteresis, cooldown, invalid/stale GPS guards
  and dashboard CRUD.
- Theft detection: movement while locked, ignition tampering, GPS signal loss, network reconnect.
- Simulated LOCK/UNLOCK with command history and audit trail.
- Trip tracking, route history, GeoJSON/CSV export, point-by-point trip replay.
- JWT authentication, bcrypt hashing, role-based access (admin/operator/viewer), admin audit log.
- WebSocket live feed and in-app notifications.
- Docker Compose stack (Mosquitto, PostgreSQL 17, FastAPI, nginx-served SPA).
- Alembic migrations verified on SQLite and PostgreSQL.

## 3. Technology stack

| Layer | Technology |
|---|---|
| Backend | Python 3.14, FastAPI 0.168, Uvicorn 0.58, SQLAlchemy 2.1, Alembic 1.20, Pydantic 2.14 |
| Auth | PyJWT 2.15, bcrypt 5.1 |
| Messaging | Eclipse Mosquitto 2, paho-mqtt 2.2 |
| Database | PostgreSQL 17 (Docker); SQLite for local development/tests |
| Frontend | React 19.3, TypeScript 7.1, Vite 7.3, Tailwind CSS 4.3, Leaflet 1.9, Recharts 3.11 |
| Testing | Pytest 9.2, Vitest 4.1, Playwright 1.66 |
| Infrastructure | Docker 29, Docker Compose, GitHub Actions |

## 4. Screenshot inventory

All screenshots were captured by `frontend/scripts/capture-screenshots.mjs` from the running Docker
stack using Playwright - no mock-ups or fabricated UI. 15 PNG files exist in `docs/screenshots/`.

| # | Required screenshot | File | Status |
|---|---|---|---|
| 1 | Dashboard Overview | `overview.png` | Present |
| 2 | Live Vehicle Tracking | `live-map.png` | Present |
| 3 | Vehicle Management | `vehicles.png` | Present |
| 4 | Security Center | `security-center.png` | Present (vehicle-control panel, LOCKED state) |
| 5 | Geofence Management | `geofence-management.png` | Present |
| 6 | Route History | `route-history.png` | Present (real telemetry table) |
| 7 | Analytics Dashboard | `analytics.png` | Present |
| 8 | Alerts and Notifications | `alerts.png` | Present |
| 9 | Simulation Control Center | `simulation-console.png` | Present (2 running sessions) |
| 10 | Theft Detection Alert | `theft-detection-alert.png` | Present (ignition tamper, movement while locked, geofence exit) |
| 11 | GPS Disconnection | `gps-disconnection.png` | Present (GPS lost, mode gps_loss) |
| 12 | Mobile Responsive Dashboard | `mobile-responsive.png` | Present (390x844 viewport) |

Additional: `login.png`, `trip-replay.png`, `audit-log.png`.

Required runtime states are visible across the set: virtual vehicles running, MQTT broker connected,
geofence violation, unauthorized movement while locked, and simulated lock/unlock.

**Missing screenshots: none.**

## 5. Testing results

| Check | Result |
|---|---|
| Backend Pytest | **92 passed** (~15 s), 1 third-party Starlette/httpx deprecation warning |
| Frontend Vitest | **9 passed** (2 files) |
| Production frontend build | **Pass** (strict `tsc` + Vite, code-split vendor chunks) |
| Playwright E2E (deployed stack, Edge) | **2 passed** |
| Docker Compose config | **Valid** (`docker compose config`) |
| Docker services | 4/4 healthy (backend, frontend, Mosquitto, PostgreSQL) |
| MQTT authentication | **Pass** - authenticated subscribe; anonymous connection refused ("Not authorized") |
| API health | **Pass** - `status=ok`, `database=ok`, `mqtt=connected` |
| Database connectivity | **Pass** - PostgreSQL direct query: 3 vehicles, 362 telemetry rows at check time |
| WebSocket | **Pass** - snapshot with 3 vehicles, `ping` → `pong` |
| Functional audit (multi-vehicle, theft, geofence, GPS loss, lock/unlock, history, analytics, GeoJSON export) | **All checks passed** |

Environment note: the host's Application Control policy blocks Chromium binaries and some native
modules, so E2E uses the allow-listed system Microsoft Edge, the frontend uses Rollup's WASM build,
and local PostgreSQL access uses the pure-Python pg8000 driver. These are documented fallbacks, not
product defects.

## 6. GitHub publication status

- Repository is **public**, default branch `main`, remote `origin` configured.
- Repository description set and 12 topics added during this audit.
- GitHub Actions **CI passed** on the previous push (backend + frontend jobs).
- MIT License present.
- All 26 local Markdown links/images resolve; no broken README image references.
- No `.env`, password file, database or key is tracked. A scan for the actual local `.env` secret
  values across all tracked files returned **zero hits**.

## 7. Security findings

| Finding | Severity | Resolution |
|---|---|---|
| SQLite `-shm`/`-wal` runtime artifacts were tracked in the baseline commit (ignore pattern only covered `*.db`) | Low | Removed from the working tree and committed as deletions; `.gitignore` now ignores `data/`, `*.db`, `*.db-shm`, `*.db-wal`. The WAL was empty and SHM holds only WAL index metadata - no plaintext credentials. Force-push is prohibited, so history retains the blobs. |
| MQTT credentials are dev defaults in the git-ignored `.env` | Info | Broker requires authentication; no credentials committed; documented for rotation. |
| JWT stored in `localStorage`, no refresh/revocation, no MFA | Medium (production) | Documented as remaining production improvement. |
| No MQTT TLS / per-device certificates in local dev | Medium (production) | Documented; broker bound locally. |
| Dependencies not yet scanned by an automated SCA tool | Low | Backlog item. |

Positive controls verified: bcrypt password hashing, JWT expiry, role checks on every mutating
endpoint, structured validation errors, CORS allow-list, audit logging, parameterised SQL via the
ORM, authenticated MQTT (anonymous denied), and simulation-only LOCK/UNLOCK with no hardware path.

## 8. Corrections made during this audit

1. Hardened `.gitignore` and removed tracked SQLite runtime artifacts.
2. Removed stray `C%3A` and root `data` directories left by an earlier development experiment.
3. Added GitHub repository topics.
4. Fixed ignition-tamper detection semantics: LOCK/UNLOCK commands now update the vehicle state
   but not the "last reported telemetry" snapshot, so the unexpected-ignition rule can fire; added
   a regression test (backend suite 91 → 92).
5. Extended and corrected the screenshot capture script (15 real screenshots, precise card
   selectors) and updated the README gallery.

## 9. Known limitations

- Simulation-only: synthetic GPS, no physical ESP32/GSM/GPS/relay/vehicle.
- In-memory geofence latches, simulation sessions and WebSocket fan-out → single backend worker.
- JWT access tokens only; no refresh/revocation/MFA; token in `localStorage`.
- MQTT without TLS in local development.
- OpenStreetMap tiles require browser internet access.
- Bundled Chromium blocked by this host's policy → E2E uses Edge.

## 10. Remaining production improvements

- Redis-backed shared state, rate limiting and horizontal scaling.
- Refresh tokens/revocation, MFA, secure cookie storage.
- MQTT over TLS with per-device certificates and ACLs; device attestation.
- Prometheus metrics, JSON logging, OpenTelemetry tracing.
- Telemetry retention/partitioning and materialised analytics.
- Automated dependency/security scanning and Docker build in CI.
- Kubernetes/Helm manifests.
- Heatmaps, clustering, notification delivery and alert detail drawer.
- Hardware-in-the-loop adapter behind the existing simulation interface.

## 11. Final completion verdict

**PASS - portfolio ready.**

The repository is a complete, running, tested and documented simulation platform. Backend, frontend,
MQTT broker and PostgreSQL were verified live; 92 backend tests, 9 frontend unit tests, 2 E2E tests
and the production build all pass; all 12 required screenshots exist and show the real application;
no secrets are tracked; and the public GitHub repository is correctly configured with a green CI
run. Remaining items are production-hardening enhancements, not blockers.
