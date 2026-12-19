# API Documentation

Base URL (local): `http://localhost:8765/api`
Interactive docs: `/docs` (Swagger UI) · `/redoc` · `/openapi.json`

All request and response bodies are JSON. Datetimes are UTC ISO-8601.

## Authentication

```http
POST /api/auth/login
Content-Type: application/json

{ "email": "admin@vtp.io", "password": "<your SEED_ADMIN_PASSWORD>" }
```

```json
{
  "access_token": "eyJhbGciOi...",
  "token_type": "bearer",
  "expires_in": 43200,
  "user": { "id": 1, "email": "admin@vtp.io", "full_name": "System Administrator", "role": "admin", "is_active": true }
}
```

Send the token on every protected call:

```http
Authorization: Bearer <access_token>
```

Roles: `admin` (everything), `operator` (control, simulation, alerts), `viewer` (read-only).

## Error format

Every error uses one shape:

```json
{
  "error": {
    "code": "validation_error",
    "message": "Request validation failed",
    "details": [{ "field": "body.latitude", "message": "Input should be less than or equal to 90", "type": "less_than_equal" }]
  }
}
```

| Status | Code | When |
|---|---|---|
| 400 | `http_error` | Malformed request |
| 401 | `authentication_error` | Missing/invalid/expired token or bad credentials |
| 403 | `permission_denied` | Role not allowed |
| 404 | `not_found` | Unknown vehicle/alert/geofence |
| 409 | `conflict` | Duplicate vehicle/user, simulation already running |
| 422 | `validation_error` | Pydantic validation (body, query, path) |
| 500 | `internal_error` | Unexpected server error (details logged, not leaked) |

## Endpoint reference

### Health

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/health` | public | Liveness plus database, MQTT and simulation status |

```json
{ "status": "ok", "version": "0.1.0", "environment": "development",
  "database": "ok", "mqtt": "connected", "simulation": "idle",
  "timestamp": "2026-12-19T13:11:45.340182Z" }
```

### Authentication

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/auth/login` | public | Obtain a JWT |
| POST | `/api/auth/register` | admin | Create a user (`role`: admin/operator/viewer) |
| GET | `/api/auth/me` | any | Current user profile |

### Vehicles

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/vehicles` | any | List vehicles with status and open alert counts |
| POST | `/api/vehicles` | admin/operator | Register a virtual vehicle |
| GET | `/api/vehicles/{vehicle_id}` | any | Vehicle details |
| GET | `/api/vehicles/{vehicle_id}/location` | any | Latest position, online state, `stale` flag |
| GET | `/api/vehicles/{vehicle_id}/history` | any | GPS samples; `limit` (1-2000), `offset`, `since`, `until` |
| GET | `/api/vehicles/{vehicle_id}/analytics` | any | Distance, speeds, trips, alerts by severity |
| GET | `/api/vehicles/{vehicle_id}/trips` | any | Recorded trips (`limit`, `offset`) |
| GET | `/api/vehicles/{vehicle_id}/history/export` | any | Export as `format=geojson` (default) or `csv`, optional `since`, `until`, `limit` |

Create vehicle:

```json
{ "id": "VEH-010", "name": "Test Vehicle", "make": "Test", "model": "Sim",
  "year": 2025, "plate_number": "TEST-010", "color": "Blue" }
```

History response points are chronological:

```json
{ "vehicle_id": "VEH-001", "total": 42,
  "points": [{ "id": 42, "latitude": 37.7962, "longitude": -122.3943,
               "speed_kmh": 53.3, "heading": 71.2, "timestamp": "2026-12-19T13:15:03.072064",
               "gps_valid": true, "ignition_status": "ON",
               "security_status": "UNLOCKED", "simulation_status": "normal" }] }
```

### Security controls (simulated)

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/vehicles/{vehicle_id}/control/lock` | admin/operator | Lock the virtual vehicle |
| POST | `/api/vehicles/{vehicle_id}/control/unlock` | admin/operator | Unlock the virtual vehicle |
| GET | `/api/vehicles/{vehicle_id}/commands` | any | Command history |

Optional body: `{ "reason": "string up to 500 chars" }`.

```json
{ "command": { "id": 2, "vehicle_id": "VEH-001", "command": "LOCK",
               "status": "ACKNOWLEDGED", "requested_by": 1,
               "created_at": "2026-12-19T13:20:00", "acknowledged_at": "2026-12-19T13:20:00" },
  "vehicle_id": "VEH-001", "security_status": "LOCKED", "mqtt_published": true,
  "message": "Simulated LOCK command applied to virtual vehicle VEH-001. No real immobilizer was involved." }
```

> These endpoints only mutate virtual state. There is no ignition cutoff functionality anywhere in
> the codebase.

### Telemetry

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/telemetry` | admin/operator | Ingest a sample over HTTP (fallback/testing) |

Body is the same contract as MQTT telemetry (`vehicle_id`, `latitude`, `longitude`, `speed`,
`timestamp`, `gps_valid`, `ignition_status`, `security_status`, `simulation_status`; optional
`heading`, `network_connected`, `message_id`).

```json
{ "accepted": true, "duplicate": false, "telemetry_id": 17, "alerts_created": 1 }
```

Resubmitting the same `message_id` returns `{ "accepted": false, "duplicate": true, ... }`.

### Simulation

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/simulation/status` | any | Latest session status (optional `vehicle_id` query) |
| GET | `/api/simulation/sessions` | any | All sessions, one per simulated vehicle |
| GET | `/api/simulation/routes` | any | Three predefined routes with distance |
| POST | `/api/simulation/start` | admin/operator | Start a simulation for a vehicle |
| POST | `/api/simulation/pause` | admin/operator | Pause (body `{"vehicle_id": ...}` optional) |
| POST | `/api/simulation/resume` | admin/operator | Resume (optional target vehicle) |
| POST | `/api/simulation/stop` | admin/operator | Stop one vehicle or all when no target is given |
| POST | `/api/simulation/scenario` | admin/operator | Inject a scenario into a session |

Start body:

```json
{ "vehicle_id": "VEH-001", "route_id": "sf-embarcadero",
  "speed_kmh": 40, "simulation_speed": 1, "loop": true }
```

Scenario body:

```json
{ "scenario": "theft", "vehicle_id": "VEH-001", "duration_ticks": 15 }
```

`scenario` ∈ `normal`, `theft`, `gps_loss`, `gps_restore`, `network_disconnect`,
`network_restore`, `ignition_tamper`, `stop_motion`.

Status response:

```json
{ "state": "running", "vehicle_id": "VEH-001", "route_id": "sf-embarcadero",
  "route_name": "Embarcadero Waterfront Loop", "speed_kmh": 40, "simulation_speed": 1,
  "tick": 12, "elapsed_seconds": 12, "started_at": "2026-12-19T13:15:00",
  "mode": "theft", "gps_valid": true, "network_connected": true,
  "mqtt_connected": true, "active_scenarios": ["theft"],
  "last_error": null, "last_message_at": "2026-12-19T13:15:12" }
```

Conflicts: starting the same vehicle twice returns `409`; starting a different vehicle is allowed
and runs concurrently. With no `vehicle_id`, pause/resume target the most recently started active
session and stop targets every active session.

### Analytics

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/analytics/overview` | any | Fleet counts, distance, alerts by severity, active trips |

### Alerts

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/alerts` | any | Filters: `vehicle_id`, `severity`, `alert_type`, `acknowledged`, `limit`, `offset` |
| POST | `/api/alerts/{alert_id}/acknowledge` | admin/operator | Acknowledge (optional `note`) |

### Notifications

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/notifications` | any | `unread_only`, `limit`; returns broadcast + own notifications |
| POST | `/api/notifications/{id}/read` | any | Mark one as read |
| POST | `/api/notifications/read-all` | any | Mark all visible as read |

### Geofences

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/geofences` | any | Optional `vehicle_id` filter |
| POST | `/api/geofences` | admin/operator | Create circular fence |
| PATCH | `/api/geofences/{id}` | admin/operator | Partial update |
| DELETE | `/api/geofences/{id}` | admin/operator | Delete |

Create body:

```json
{ "vehicle_id": "VEH-001", "name": "Depot", "center_lat": 37.7955,
  "center_lon": -122.3937, "radius_m": 200, "hysteresis_m": 25,
  "cooldown_seconds": 60, "is_active": true }
```

### Audit logs

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/audit-logs` | admin | `action`, `limit`, `offset` |

## MQTT interface

Broker: `localhost:18830` (host) / `mosquitto:1883` (compose), authenticated.

| Topic | Payload |
|---|---|
| `vehicle/{id}/telemetry` | TelemetryPayload JSON (see above) |
| `vehicle/{id}/status` | Backend-published simulator state |
| `vehicle/{id}/control` | `{"command": "LOCK"|"UNLOCK", "vehicle_id": "...", ...}` |
| `vehicle/{id}/alerts` | Backend-published alert summary |

## WebSocket

`ws://localhost:8765/ws/live?token=<JWT>`

Server frames: `snapshot`, `telemetry`, `alert`, `alert_acknowledged`, `vehicle_control`,
`vehicle_offline`, `simulation`, `simulation_tick`, `simulation_scenario`, `pong`, `error`.
Client text `ping` → server `{"event":"pong"}`. Unauthorized connections receive an `error` frame
and close code `4401`.

## Pagination and limits

List endpoints use `limit`/`offset` query parameters with service-specific maxima (history 2000,
alerts 500, notifications 500, audit 500). Telemetry MQTT payloads are capped at 64 KiB.
