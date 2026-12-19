# Database Schema

The schema is defined with SQLAlchemy 2.x typed mappings (`backend/app/models`) and versioned with
Alembic (`backend/alembic/versions`). It is portable between **SQLite** (local development) and
**PostgreSQL 17** (Docker).

All datetimes are stored as **naive UTC** values and serialised as UTC ISO-8601.

## Entity relationship diagram

```
┌────────────┐          ┌─────────────────┐
│   users    │1        *│   audit_logs    │
│────────────│──────────│─────────────────│
│ id (PK)    │          │ id (PK)         │
│ email (UQ) │          │ user_id (FK)    │
│ hashed_pw  │          │ action          │
│ role       │          │ entity_type/id  │
└─────┬──────┘          └─────────────────┘
      │1
      │*
┌─────▼────────────┐
│ control_commands │      ┌──────────────┐
│ id (PK)          │      │ notifications│
│ vehicle_id (FK)  │      │ id (PK)      │
│ requested_by(FK) │      │ alert_id (FK)│
└─────┬────────────┘      │ vehicle_id   │
      │*                  └──────▲───────┘
┌─────▼──────────────┐          │*
│     vehicles       │1        ┌┴─────────────┐
│ id (PK, string)    │─────────│    alerts    │
│ plate_number (UQ)  │         │ id (PK)      │
│ security_status    │         │ vehicle_id   │
│ ignition_status    │         │ geofence_id  │
│ is_online          │         │ alert_type   │
└──┬──────┬──────┬───┘         │ severity     │
   │1     │1     │1            │ is_ack...    │
   │      │      │             └──────▲───────┘
   │*     │*     │*                   │*
┌──▼───┐ ┌▼────┐ ┌▼──────────────┐ ┌──┴─────────┐
│tele- │ │trips│ │ vehicle_status│ │ geofences  │
│metry │ │     │ │ (1:1 current) │ │ id (PK)    │
└──────┘ └─────┘ └───────────────┘ │ vehicle_id │
                                   │ center ... │
                                   └────────────┘
```

## Tables

### `users`

| Column | Type | Constraints |
|---|---|---|
| id | Integer | PK, autoincrement |
| email | String(255) | unique, indexed, not null |
| full_name | String(120) | not null |
| hashed_password | String(255) | not null (bcrypt) |
| role | String(20) | not null, default `viewer` (`admin`/`operator`/`viewer`) |
| is_active | Boolean | not null, default true |
| last_login_at | DateTime | nullable |
| created_at / updated_at | DateTime | not null, indexed `created_at` |

### `vehicles`

| Column | Type | Constraints |
|---|---|---|
| id | String(32) | PK (e.g. `VEH-001`) |
| name, make, model, color | String | not null |
| year | Integer | not null |
| plate_number | String(20) | unique, not null |
| security_status | String(16) | `LOCKED` / `UNLOCKED` |
| ignition_status | String(16) | `ON` / `OFF` / `UNKNOWN` |
| is_online | Boolean | not null, indexed |
| created_at / updated_at | DateTime | not null, indexed `created_at` |

### `vehicle_status` (one row per vehicle)

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK |
| vehicle_id | String(32) | FK → vehicles.id, **unique**, cascade delete |
| latitude / longitude | Float | nullable until first fix |
| speed_kmh / heading | Float | not null |
| gps_valid | Boolean | last fix quality |
| ignition_status / security_status | String(16) | latest reported |
| simulation_status | String(32) | `normal`, `theft`, `gps_loss`, ... |
| network_connected | Boolean | used for reconnect detection |
| gps_invalid_streak | Integer | consecutive invalid fixes |
| odometer_km | Float | accumulated Haversine distance |
| last_seen_at | DateTime | nullable |

### `telemetry`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK |
| vehicle_id | String(32) | FK → vehicles.id, cascade, indexed |
| message_id | String(64) | **unique** → idempotent ingestion |
| latitude / longitude | Float | not null, validated range |
| speed_kmh / heading | Float | not null |
| timestamp | DateTime | device time, indexed |
| gps_valid | Boolean | not null |
| ignition_status / security_status | String(16) | point-in-time state |
| simulation_status | String(32) | scenario mode |
| network_connected | Boolean | not null |
| source | String(20) | `mqtt`, `simulation` or `api` |
| created_at | DateTime | server time |

Indexes: `(vehicle_id, timestamp)`, `(vehicle_id, created_at)`, `vehicle_id`, `timestamp`.

### `geofences`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK |
| vehicle_id | String(32) | FK → vehicles.id, cascade, indexed |
| name | String(120) | not null |
| center_lat / center_lon | Float | not null |
| radius_m | Float | default **200**, > 10 |
| hysteresis_m | Float | default 25, < radius |
| cooldown_seconds | Integer | default 60 |
| is_active | Boolean | default true |
| created_at / updated_at | DateTime | not null |

### `alerts`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK |
| vehicle_id | String(32) | FK → vehicles.id, cascade, indexed |
| geofence_id | Integer | FK → geofences.id, `SET NULL` |
| alert_type | String(40) | indexed (`movement_while_locked`, `geofence_exit`, ...) |
| severity | String(16) | `info`/`low`/`medium`/`high`/`critical` |
| description | Text | human-readable |
| latitude / longitude | Float | nullable |
| is_acknowledged | Boolean | default false, indexed |
| acknowledged_by | Integer | FK → users.id, `SET NULL` |
| acknowledged_at | DateTime | nullable |
| details | JSON | rule-specific evidence |
| created_at | DateTime | indexed |

Indexes: `(vehicle_id, created_at)`, `(alert_type, created_at)`.

### `notifications`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK |
| alert_id | Integer | FK → alerts.id, cascade, indexed |
| vehicle_id | String(32) | FK → vehicles.id, cascade, indexed |
| user_id | Integer | FK → users.id, nullable = broadcast, indexed |
| title / message | String(160) / Text | not null |
| severity | String(16) | not null |
| channel | String(20) | `in_app` / `websocket` |
| is_read | Boolean | default false, indexed |
| created_at | DateTime | indexed |

### `trips`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK |
| vehicle_id | String(32) | FK → vehicles.id, cascade, indexed |
| status | String(16) | `active` / `completed` |
| started_at / ended_at | DateTime | ended nullable |
| start_lat/lon, end_lat/lon | Float | nullable |
| distance_km | Float | Haversine accumulation |
| max_speed_kmh / avg_speed_kmh | Float | derived |

### `control_commands`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK |
| vehicle_id | String(32) | FK → vehicles.id, cascade, indexed |
| command | String(16) | `LOCK` / `UNLOCK` |
| status | String(20) | `PENDING` / `ACKNOWLEDGED` / `FAILED` |
| requested_by | Integer | FK → users.id, `SET NULL` |
| reason | Text | nullable |
| created_at | DateTime | indexed |
| acknowledged_at | DateTime | nullable |

These are **simulated** commands. No hardware interface exists.

### `audit_logs`

| Column | Type | Notes |
|---|---|---|
| id | Integer | PK |
| user_id | Integer | FK → users.id, `SET NULL`, indexed |
| action | String(80) | indexed (`auth.login`, `vehicle.control.lock`, ...) |
| entity_type | String(40) | not null |
| entity_id | String(64) | nullable |
| details | JSON | nullable |
| ip_address | String(64) | nullable |
| created_at | DateTime | indexed |

## Relationships and delete behaviour

- `Vehicle` → `VehicleStatus` (1:1), `Telemetry`, `Geofence`, `Alert`, `Trip`, `ControlCommand`
  are cascaded on delete (ORM cascade + `ON DELETE CASCADE`).
- `Alert.geofence_id` and `Alert.acknowledged_by` use `SET NULL` so alert history survives.
- `Notification.alert_id` cascades with its alert.
- SQLite runs with `PRAGMA foreign_keys=ON`; PostgreSQL enforces constraints natively.

## Migrations

```powershell
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m alembic current      # c95d6502be67 (head)
..\.venv\Scripts\python.exe -m alembic downgrade -1
```

The initial migration was generated with Alembic autogenerate and has been applied successfully to
both SQLite and PostgreSQL 17. Part 2's multi-vehicle sessions are in-memory, and trip/export APIs
read the existing `trips`/`telemetry` tables, so no new migration was required.

## Operational notes

- `Telemetry` grows fastest. A retention job (e.g. delete > 90 days) is a Part 2 item.
- Analytics currently scans a vehicle's telemetry in Python; for large datasets add a per-trip
  distance column or a time-series extension.
- JSON `details` columns are supported natively by both SQLite (JSON1) and PostgreSQL.
