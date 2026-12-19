import type {
  Alert,
  AuditLog,
  ControlResult,
  FleetOverview,
  Geofence,
  HistoryResponse,
  Location,
  Notification,
  Route,
  SimulationStatus,
  TokenResponse,
  Trip,
  User,
  Vehicle,
  VehicleAnalytics,
} from "../types";
import { clearToken, getToken } from "./format";

const API_BASE: string = import.meta.env.VITE_API_BASE || "/api";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getToken();
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the backend API");
  }

  if (!response.ok) {
    let code = "http_error";
    let message = `Request failed with status ${response.status}`;
    let details: unknown;
    try {
      const body = await response.json();
      if (body?.error) {
        code = body.error.code ?? code;
        message = body.error.message ?? message;
        details = body.error.details;
      } else if (typeof body?.detail === "string") {
        message = body.detail;
      }
    } catch {
      // non-JSON error body
    }
    if (response.status === 401) clearToken();
    throw new ApiError(response.status, code, message, details);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function query(params: Record<string, string | number | boolean | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const encoded = search.toString();
  return encoded ? `?${encoded}` : "";
}

async function downloadFile(path: string, filename: string): Promise<void> {
  const headers = new Headers();
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`${API_BASE}${path}`, { headers });
  if (!response.ok) {
    throw new ApiError(response.status, "download_error", `Export failed (${response.status})`);
  }
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

export const api = {
  login: (email: string, password: string) =>
    request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),
  me: () => request<User>("/auth/me"),

  vehicles: () => request<Vehicle[]>("/vehicles"),
  vehicle: (id: string) => request<Vehicle>(`/vehicles/${id}`),
  location: (id: string) => request<Location>(`/vehicles/${id}/location`),
  history: (id: string, params: { limit?: number; offset?: number; since?: string; until?: string } = {}) =>
    request<HistoryResponse>(`/vehicles/${id}/history${query(params)}`),
  vehicleAnalytics: (id: string) => request<VehicleAnalytics>(`/vehicles/${id}/analytics`),
  commands: (id: string) => request<ControlResult["command"][]>(`/vehicles/${id}/commands`),
  lock: (id: string, reason?: string) =>
    request<ControlResult>(`/vehicles/${id}/control/lock`, {
      method: "POST",
      body: JSON.stringify({ reason: reason ?? null }),
    }),
  unlock: (id: string, reason?: string) =>
    request<ControlResult>(`/vehicles/${id}/control/unlock`, {
      method: "POST",
      body: JSON.stringify({ reason: reason ?? null }),
    }),

  alerts: (params: { vehicle_id?: string; severity?: string; acknowledged?: boolean; limit?: number } = {}) =>
    request<Alert[]>(`/alerts${query(params)}`),
  acknowledgeAlert: (id: number, note?: string) =>
    request<Alert>(`/alerts/${id}/acknowledge`, {
      method: "POST",
      body: JSON.stringify({ note: note ?? null }),
    }),

  notifications: (params: { unread_only?: boolean; limit?: number } = {}) =>
    request<Notification[]>(`/notifications${query(params)}`),
  readNotification: (id: number) =>
    request<Notification>(`/notifications/${id}/read`, { method: "POST" }),
  readAllNotifications: () =>
    request<{ message: string }>("/notifications/read-all", { method: "POST" }),

  geofences: (vehicleId?: string) =>
    request<Geofence[]>(`/geofences${query({ vehicle_id: vehicleId })}`),
  createGeofence: (payload: {
    vehicle_id: string;
    name: string;
    center_lat: number;
    center_lon: number;
    radius_m: number;
    hysteresis_m?: number;
    cooldown_seconds?: number;
    is_active?: boolean;
  }) =>
    request<Geofence>("/geofences", { method: "POST", body: JSON.stringify(payload) }),
  updateGeofence: (
    id: number,
    payload: Partial<{
      name: string;
      center_lat: number;
      center_lon: number;
      radius_m: number;
      hysteresis_m: number;
      cooldown_seconds: number;
      is_active: boolean;
    }>,
  ) =>
    request<Geofence>(`/geofences/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteGeofence: (id: number) =>
    request<{ message: string }>(`/geofences/${id}`, { method: "DELETE" }),

  trips: (vehicleId: string, params: { limit?: number; offset?: number } = {}) =>
    request<Trip[]>(`/vehicles/${vehicleId}/trips${query(params)}`),
  exportHistory: (vehicleId: string, format: "geojson" | "csv") =>
    downloadFile(
      `/vehicles/${vehicleId}/history/export?format=${format}`,
      `${vehicleId}-history.${format === "geojson" ? "geojson" : "csv"}`,
    ),

  auditLogs: (params: { action?: string; limit?: number; offset?: number } = {}) =>
    request<AuditLog[]>(`/audit-logs${query(params)}`),

  fleetOverview: () => request<FleetOverview>("/analytics/overview"),

  simulationStatus: () => request<SimulationStatus>("/simulation/status"),
  simulationSessions: () => request<SimulationStatus[]>("/simulation/sessions"),
  routes: () => request<Route[]>("/simulation/routes"),
  startSimulation: (payload: {
    vehicle_id?: string;
    route_id: string;
    speed_kmh: number;
    simulation_speed: number;
  }) =>
    request<SimulationStatus>("/simulation/start", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  pauseSimulation: (vehicleId?: string) =>
    request<SimulationStatus>("/simulation/pause", {
      method: "POST",
      ...(vehicleId ? { body: JSON.stringify({ vehicle_id: vehicleId }) } : {}),
    }),
  resumeSimulation: (vehicleId?: string) =>
    request<SimulationStatus>("/simulation/resume", {
      method: "POST",
      ...(vehicleId ? { body: JSON.stringify({ vehicle_id: vehicleId }) } : {}),
    }),
  stopSimulation: (vehicleId?: string) =>
    request<SimulationStatus>("/simulation/stop", {
      method: "POST",
      ...(vehicleId ? { body: JSON.stringify({ vehicle_id: vehicleId }) } : {}),
    }),
  scenario: (scenario: string, durationTicks?: number, vehicleId?: string) =>
    request<SimulationStatus>("/simulation/scenario", {
      method: "POST",
      body: JSON.stringify({
        scenario,
        duration_ticks: durationTicks ?? null,
        vehicle_id: vehicleId ?? null,
      }),
    }),
};

export { API_BASE };
