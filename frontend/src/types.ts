export type Role = "admin" | "operator" | "viewer";
export type SecurityStatus = "LOCKED" | "UNLOCKED";
export type IgnitionStatus = "ON" | "OFF" | "UNKNOWN";
export type Severity = "info" | "low" | "medium" | "high" | "critical";
export type SimulationState = "idle" | "running" | "paused" | "stopped";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface VehicleStatus {
  latitude: number | null;
  longitude: number | null;
  speed_kmh: number;
  heading: number;
  gps_valid: boolean;
  ignition_status: IgnitionStatus;
  security_status: SecurityStatus;
  simulation_status: string;
  network_connected: boolean;
  odometer_km: number;
  last_seen_at: string | null;
}

export interface Vehicle {
  id: string;
  name: string;
  make: string;
  model: string;
  year: number;
  plate_number: string;
  color: string;
  security_status: SecurityStatus;
  ignition_status: IgnitionStatus;
  is_online: boolean;
  created_at: string;
  updated_at: string;
  status: VehicleStatus | null;
  open_alert_count: number;
}

export interface Location {
  vehicle_id: string;
  latitude: number | null;
  longitude: number | null;
  speed_kmh: number;
  heading: number;
  gps_valid: boolean;
  ignition_status: IgnitionStatus;
  security_status: SecurityStatus;
  is_online: boolean;
  last_seen_at: string | null;
  stale: boolean;
}

export interface HistoryPoint {
  id: number;
  latitude: number;
  longitude: number;
  speed_kmh: number;
  heading: number;
  timestamp: string;
  gps_valid: boolean;
  ignition_status: IgnitionStatus;
  security_status: SecurityStatus;
  simulation_status: string;
}

export interface HistoryResponse {
  vehicle_id: string;
  points: HistoryPoint[];
  total: number;
}

export interface VehicleAnalytics {
  vehicle_id: string;
  telemetry_count: number;
  distance_km: number;
  avg_speed_kmh: number;
  max_speed_kmh: number;
  trip_count: number;
  total_alerts: number;
  open_alerts: number;
  alerts_by_severity: Record<string, number>;
  first_seen_at: string | null;
  last_seen_at: string | null;
}

export interface Alert {
  id: number;
  vehicle_id: string;
  geofence_id: number | null;
  alert_type: string;
  severity: Severity;
  description: string;
  latitude: number | null;
  longitude: number | null;
  is_acknowledged: boolean;
  acknowledged_by: number | null;
  acknowledged_at: string | null;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface Notification {
  id: number;
  alert_id: number | null;
  vehicle_id: string;
  user_id: number | null;
  title: string;
  message: string;
  severity: Severity;
  channel: "in_app" | "websocket";
  is_read: boolean;
  created_at: string;
}

export interface Geofence {
  id: number;
  vehicle_id: string;
  name: string;
  center_lat: number;
  center_lon: number;
  radius_m: number;
  hysteresis_m: number;
  cooldown_seconds: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ControlCommand {
  id: number;
  vehicle_id: string;
  command: "LOCK" | "UNLOCK";
  status: string;
  requested_by: number | null;
  reason: string | null;
  created_at: string;
  acknowledged_at: string | null;
}

export interface ControlResult {
  command: ControlCommand;
  vehicle_id: string;
  security_status: SecurityStatus;
  mqtt_published: boolean;
  message: string;
}

export interface SimulationStatus {
  state: SimulationState;
  vehicle_id: string | null;
  route_id: string | null;
  route_name: string | null;
  speed_kmh: number | null;
  simulation_speed: number | null;
  tick: number;
  elapsed_seconds: number;
  started_at: string | null;
  mode: string;
  gps_valid: boolean;
  network_connected: boolean;
  mqtt_connected: boolean;
  active_scenarios: string[];
  last_error: string | null;
  last_message_at: string | null;
}

export interface Route {
  id: string;
  name: string;
  description: string;
  city: string;
  distance_km: number;
  waypoint_count: number;
}

export interface FleetOverview {
  vehicle_count: number;
  online_count: number;
  locked_count: number;
  telemetry_count: number;
  total_distance_km: number;
  total_alerts: number;
  unacknowledged_alerts: number;
  alerts_by_severity: Record<string, number>;
  active_trips: number;
}

export interface Trip {
  id: number;
  vehicle_id: string;
  status: "active" | "completed";
  started_at: string;
  ended_at: string | null;
  start_lat: number | null;
  start_lon: number | null;
  end_lat: number | null;
  end_lon: number | null;
  distance_km: number;
  max_speed_kmh: number;
  avg_speed_kmh: number;
}

export interface AuditLog {
  id: number;
  user_id: number | null;
  action: string;
  entity_type: string;
  entity_id: string | null;
  details: Record<string, unknown> | null;
  ip_address: string | null;
  created_at: string;
}

export interface LiveEvent {
  event: string;
  data: Record<string, unknown>;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}
