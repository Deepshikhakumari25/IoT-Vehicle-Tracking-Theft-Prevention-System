# Development Checklist

## Part 1 - Foundation (complete)

### Environment
- [x] Inspect existing directory (empty) before writing
- [x] Python 3.14.6 environment inside the project (`.venv`)
- [x] Verify every backend dependency imports on Python 3.14
- [x] Pydantic v2 only (2.14.4)
- [x] Pin tested dependency versions (`backend/requirements.txt`, `requirements-dev.txt`)
- [x] Docker daemon + Compose verified
- [x] Mosquitto via Docker (no local binary)
- [x] Document native-module policy restrictions and fallbacks (pg8000, Rollup WASM)

### Backend
- [x] Modular FastAPI app factory + lifespan
- [x] Settings via pydantic-settings / environment
- [x] SQLAlchemy models: Users, Vehicles, VehicleStatus, Telemetry, Geofences, Alerts, Notifications,
      Trips, ControlCommands, AuditLogs
- [x] Alembic migration applied to SQLite and PostgreSQL 17
- [x] JWT auth, bcrypt hashing, RBAC (admin/operator/viewer)
- [x] Structured error responses and validation
- [x] All required REST endpoints + geofences, notifications, commands, audit, analytics overview
- [x] WebSocket live feed with auth
- [x] Haversine geofencing with hysteresis, cooldown, stale/invalid GPS handling
- [x] Theft detection rules with severities and cooldowns
- [x] Simulated LOCK/UNLOCK with audit trail (no real immobilizer)
- [x] MQTT publisher/subscriber with validation, dedup, reconnect, logging
- [x] Seeded demo fleet and admin account from environment

### Simulation
- [x] Deterministic route engine (no RNG)
- [x] Three predefined routes
- [x] Start/pause/resume/stop/speed/route controls via API
- [x] Theft, ignition tamper, GPS loss/restore, network disconnect/restore, stop motion scenarios
- [x] Standalone MQTT simulator CLI with control channel
- [x] GPS loss freezes the fix; network loss suppresses publishing

### Frontend
- [x] React 19 + TypeScript + Vite
- [x] Tailwind CSS v4 dark dashboard
- [x] Login, protected routes, role-aware controls
- [x] Overview, Live Map (Leaflet/OSM), Vehicles, Alerts, Analytics (Recharts), Simulation
- [x] WebSocket live updates and notifications
- [x] No hardcoded dashboard data - every view reads the API

### Infrastructure
- [x] Dockerfiles for backend and frontend (nginx proxy)
- [x] Docker Compose: authenticated Mosquitto, PostgreSQL 17, backend, frontend, optional simulator
- [x] `.env.example` with no real secrets; `.env` git-ignored
- [x] `.gitignore`, `.dockerignore`, LICENSE

### Testing and docs
- [x] 78 backend tests passing
- [x] 9 frontend unit tests passing
- [x] Frontend production build passing
- [x] MQTT auth + full telemetry pipeline manually verified
- [x] README + 8 documents in `docs/`

## Part 2 - Completed

### Product
- [x] Multiple concurrent simulations (per vehicle) with per-session controls
- [x] Trip replay (point-by-point playback with speed control)
- [x] Route export (GeoJSON + CSV, from the backend)
- [x] Geofence CRUD UI (create at current position, edit radius, enable/disable, delete)
- [x] Audit log viewer UI (admin, filter + pagination + details)
- [x] Real screenshots captured from the running stack (`docs/screenshots/`)

### Platform
- [x] GitHub Actions CI workflow for backend and frontend jobs (Part 1, retained)

## Part 2 - Remaining backlog

### Product
- [ ] Heatmaps and map clustering
- [ ] Notification preferences and email/webhook delivery
- [ ] Alert detail drawer with evidence JSON

### Platform
- [ ] Redis for shared geofence state, rate limiting and WebSocket fan-out
- [ ] Refresh tokens, revocation, MFA
- [ ] MQTT over TLS with per-device certificates and ACLs
- [ ] Prometheus metrics, structured JSON logs, OpenTelemetry traces
- [ ] Telemetry retention/partitioning and materialised analytics
- [ ] Docker build and security scan in CI
- [ ] Kubernetes/Helm deployment manifests
- [ ] Hardware-in-the-loop adapter behind the simulation interface
