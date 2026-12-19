import type {
  Alert,
  ControlResult,
  FleetOverview,
  Geofence,
  HistoryResponse,
  Location,
  Notification,
  Route,
  SimulationStatus,
  TokenResponse,
  User,
  Vehicle,
  VehicleAnalytics,
} from "../types";
import { clearToken, getToken } from "./format";

const API_BASE: string = import.meta.env.VITE_API_BASE ?? "/api";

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
  history: (id: string, params: { limit?: number; offset?: number } = {}) =>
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

  fleetOverview: () => request<FleetOverview>("/analytics/overview"),

  simulationStatus: () => request<SimulationStatus>("/simulation/status"),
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
  pauseSimulation: () => request<SimulationStatus>("/simulation/pause", { method: "POST" }),
  resumeSimulation: () => request<SimulationStatus>("/simulation/resume", { method: "POST" }),
  stopSimulation: () => request<SimulationStatus>("/simulation/stop", { method: "POST" }),
  scenario: (scenario: string, durationTicks?: number) =>
    request<SimulationStatus>("/simulation/scenario", {
      method: "POST",
      body: JSON.stringify({ scenario, duration_ticks: durationTicks ?? null }),
    }),
};

export { API_BASE };
