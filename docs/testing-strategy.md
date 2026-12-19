# Testing Strategy

## 1. Goals

- Prove the backend pipeline (validation → persistence → detection → API) with real database
  transactions, not mocks.
- Prove the simulator is deterministic and scenario effects are observable.
- Keep tests fast enough to run locally in seconds.
- Verify infrastructure paths (MQTT broker auth, PostgreSQL migration) separately, because they
  depend on Docker services.

## 2. Test pyramid

```
                 ┌──────────────────────┐
                 │ Playwright E2E (SPA) │   login → overview → map → simulation
                 └──────────▲───────────┘
            ┌───────────────┴────────────────┐
            │ API integration (78 Pytest)    │
            │ TestClient + SQLite + seeds    │
            └───────────────▲────────────────┘
      ┌─────────────────────┴──────────────────────┐
      │ Unit tests: engine determinism, Haversine, │
      │ payload validation, formatters, UI atoms   │
      └────────────────────────────────────────────┘
```

## 3. Backend tests (Pytest)

Location `backend/tests`. Configuration in `backend/pyproject.toml`; `conftest.py` sets an isolated
temporary SQLite database, fast bcrypt rounds, MQTT disabled and per-test schema recreation.

| File | Focus |
|---|---|
| `test_health.py` | Health payload, OpenAPI contains all required endpoints |
| `test_auth.py` | Login, wrong password, invalid email, `/me`, invalid JWT, registration + duplicate, RBAC, password policy |
| `test_vehicles.py` | Seeded fleet, detail/404, location, empty history, create + role checks, auth required |
| `test_telemetry.py` | Persistence, location update, idempotent duplicates, coordinate/timestamp validation, unknown vehicle, RBAC, ordering/pagination, analytics |
| `test_geofence.py` | Haversine known distances + symmetry + invalid input, geofence exit latch/hysteresis, stale and invalid GPS ignored |
| `test_theft_detection.py` | Movement while locked, ignition transition, GPS-loss streak, network reconnect, cooldown, acknowledgement |
| `test_security_controls.py` | Lock/unlock flow, command history, viewer 403, 404, audit log, admin-only audit access |
| `test_simulation.py` | Routes, full lifecycle (start/pause/resume/stop), telemetry via fallback, theft scenario alerts, GPS/network scenarios, validation/conflicts |
| `test_multi_simulation.py` | Two vehicles concurrently, per-vehicle pause/resume/stop, same-vehicle conflict, status filter, scenario targeting |
| `test_trips_export.py` | Trip creation/completion, GeoJSON export (line + points, lon/lat order), CSV export, time filters, invalid format, 404, auth |
| `test_engine.py` | Determinism, route progress/loop, GPS freeze/restore, timers, network flags, theft state, stop motion, time multiplier |
| `test_mqtt_payload.py` | Payload validation matrix, JSON roundtrip, extra fields, publish without broker |
| `test_websocket.py` | Snapshot + ping/pong, invalid token error |
| `test_analytics.py` | Fleet overview counters, auth required |

Run:

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest -q
```

## 4. Frontend tests (Vitest + Testing Library)

Location `frontend/src/**/*.test.ts(x)`.

| File | Focus |
|---|---|
| `lib/format.test.ts` | Number/distance/time formatting, severity/security classes, relative time with fake timers |
| `components/ui.test.tsx` | Badge, severity badge, stat card and empty-state rendering |

Run:

```powershell
cd frontend
npm test
```

The Playwright folder is excluded from Vitest via `test.include`.

## 5. Frontend build verification

```powershell
cd frontend
npm run build      # tsc -b (strict) + vite build
```

This catches type errors across every page and component, which unit tests do not.

## 6. End-to-end tests (Playwright)

`frontend/e2e/dashboard.spec.ts`:

1. Admin logs in, sees the fleet overview, navigates to the live map (Leaflet container and
   geofence panel visible), the simulation console, the trip replay page and the admin audit log.
2. Invalid credentials show the API error message.

Screenshots are captured by `frontend/scripts/capture-screenshots.mjs` against the running stack
(see `docs/screenshots/`). It starts two simulations, exercises lock/unlock for audit entries, and
saves every page.

Credentials are provided via environment variables and are never committed:

```powershell
$env:E2E_EMAIL="admin@vtp.io"; $env:E2E_PASSWORD="<seed password>"
cd frontend
npx playwright install chromium
npm run test:e2e
```

Prerequisites: backend on 8765 (Vite proxy target) and Playwright Chromium. The Playwright config
starts the Vite dev server on a dedicated strict port **5190** (`reuseExistingServer: true`), so it
never collides with other projects on this machine. To test the deployed Docker build instead:

```powershell
$env:E2E_BASE_URL="http://localhost:3080"
npm run test:e2e
```

On hosts where the Chromium build is blocked by an Application Control policy, use an
allow-listed system browser instead:

```powershell
$env:E2E_CHANNEL="msedge"
npm run test:e2e
```

## 7. Infrastructure / manual integration tests

These need Docker services or a broker and are verified manually (commands and results in the
Part 1 completion report):

1. **MQTT broker auth**: publish/subscribe with credentials succeeds; anonymous connect is refused
   with "Not authorized".
2. **Live telemetry**: backend + Mosquitto + simulation → history API returns the published samples
   (proving the MQTT subscriber path, not the fallback).
3. **Theft pipeline**: theft scenario → `movement_while_locked`, `ignition_tamper`, `geofence_exit`
   alerts and notifications.
4. **Controls**: lock/unlock API → MQTT publish confirmed and status persisted.
5. **PostgreSQL**: Docker Postgres 17 → `alembic upgrade head` → `alembic current` reports head.
6. **Compose validation**: `docker compose config`.

## 8. Actual results (Part 1)

| Check | Result |
|---|---|
| Backend Pytest | **92 passed**, 1 third-party deprecation warning (~15 s) |
| Frontend Vitest | **9 passed** (2 files) |
| Frontend production build | **Success** (Vite 7.3.8, Rollup WASM, ~937 kB split into vendor chunks) |
| MQTT authenticated pub/sub | **PASS**; anonymous connection rejected |
| MQTT telemetry end-to-end | **PASS** - 7 samples persisted in 6 s |
| Theft scenario | **PASS** - 3 alerts (critical ignition tamper, critical movement, high geofence exit) |
| Lock/unlock via MQTT | **PASS** - `mqtt_published=true` |
| PostgreSQL 17 migration | **PASS** - `c95d6502be67 (head)` |
| Docker Compose config | **PASS** |
| Playwright E2E | **2 passed** against the deployed Docker stack using system Edge (`E2E_CHANNEL=msedge`); bundled Chromium is blocked by the host Application Control policy |
| WebSocket through nginx | **PASS** - snapshot with 3 vehicles, `ping` → `pong` |
| Screenshots | **8 pages captured** from the running stack into `docs/screenshots/` |

## 9. Coverage gaps / next steps

- No coverage measurement yet (`pytest-cov` / `vitest --coverage`).
- MQTT ingestion is covered via the fallback in unit tests; the broker path is verified manually.
- No load/performance tests, chaos tests or multi-worker race tests.
- Frontend page components are covered indirectly by the strict type check and E2E, not unit tests.
- Security scanning (dependency audit, SAST) should be added to CI.
