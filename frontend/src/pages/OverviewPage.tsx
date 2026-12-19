import { Link } from "react-router-dom";
import type { Alert, FleetOverview, SimulationStatus, Vehicle } from "../types";
import { api } from "../lib/api";
import { useAsyncData, useLiveRefresh } from "../lib/hooks";
import { formatDistance, formatNumber, timeAgo } from "../lib/format";
import {
  Badge,
  Card,
  EmptyState,
  ErrorBanner,
  PageHeader,
  SeverityBadge,
  Spinner,
  StatCard,
  buttonSecondary,
} from "../components/ui";
import { PlayIcon, ShieldIcon } from "../components/icons";

function VehicleRow({ vehicle }: { vehicle: Vehicle }) {
  const status = vehicle.status;
  return (
    <div className="flex items-center justify-between gap-3 rounded-xl border border-ink-600/50 bg-ink-950/40 px-3.5 py-3">
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span
            className={`h-1.5 w-1.5 shrink-0 rounded-full ${vehicle.is_online ? "bg-brand-400" : "bg-slate-600"}`}
          />
          <p className="truncate text-sm font-medium text-slate-200">{vehicle.name}</p>
          <span className="text-[10px] text-slate-600">{vehicle.id}</span>
        </div>
        <p className="mt-0.5 text-[11px] text-slate-500">
          {status?.latitude != null
            ? `${status.latitude.toFixed(4)}, ${status.longitude?.toFixed(4)}`
            : "No position yet"}{" "}
          · {timeAgo(status?.last_seen_at)}
        </p>
      </div>
      <div className="flex shrink-0 flex-col items-end gap-1">
        <Badge tone={vehicle.security_status === "LOCKED" ? "success" : "neutral"}>
          {vehicle.security_status}
        </Badge>
        <span className="text-[11px] tabular-nums text-slate-400">
          {formatNumber(status?.speed_kmh ?? 0, 0)} km/h
        </span>
      </div>
    </div>
  );
}

export default function OverviewPage() {
  const { data, error, loading, reload } = useAsyncData(
    async () => {
      const [overview, vehicles, alerts, simulation] = await Promise.all([
        api.fleetOverview(),
        api.vehicles(),
        api.alerts({ limit: 6 }),
        api.simulationStatus(),
      ]);
      return { overview, vehicles, alerts, simulation };
    },
    [],
  );

  useLiveRefresh(reload, ["telemetry", "alert", "vehicle_control", "simulation", "simulation_tick"]);

  if (loading && !data) {
    return (
      <div className="flex h-64 items-center justify-center">
        <Spinner label="Loading fleet overview" />
      </div>
    );
  }

  const overview: FleetOverview | null = data?.overview ?? null;
  const vehicles: Vehicle[] = data?.vehicles ?? [];
  const alerts: Alert[] = data?.alerts ?? [];
  const simulation: SimulationStatus | null = data?.simulation ?? null;

  return (
    <div className="fade-up">
      <PageHeader
        title="Fleet overview"
        subtitle="Live state of the simulated vehicle fleet, security posture and recent detections."
        action={
          <Link to="/simulation" className={buttonSecondary}>
            <PlayIcon className="h-4 w-4" />
            Open simulator
          </Link>
        }
      />

      <ErrorBanner message={error} />

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Vehicles"
          value={overview?.vehicle_count ?? 0}
          hint={`${overview?.online_count ?? 0} online now`}
        />
        <StatCard
          label="Locked"
          value={overview?.locked_count ?? 0}
          hint="Virtual security state"
          accent="text-brand-400"
        />
        <StatCard
          label="Open alerts"
          value={overview?.unacknowledged_alerts ?? 0}
          hint={`${overview?.total_alerts ?? 0} total detected`}
          accent={(overview?.unacknowledged_alerts ?? 0) > 0 ? "text-rose-300" : "text-slate-100"}
        />
        <StatCard
          label="Distance tracked"
          value={formatDistance(overview?.total_distance_km)}
          hint={`${formatNumber(overview?.telemetry_count ?? 0, 0)} telemetry samples`}
        />
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-[1.4fr_1fr]">
        <Card
          title="Vehicle status"
          action={
            <Link to="/vehicles" className="text-[11px] font-medium text-brand-400 hover:underline">
              Manage fleet
            </Link>
          }
        >
          <div className="space-y-2.5">
            {vehicles.length === 0 && (
              <EmptyState title="No vehicles" description="Register a virtual vehicle to begin." />
            )}
            {vehicles.map((vehicle) => (
              <VehicleRow key={vehicle.id} vehicle={vehicle} />
            ))}
          </div>
        </Card>

        <div className="space-y-5">
          <Card
            title="Simulator"
            action={
              <Badge
                tone={
                  simulation?.state === "running"
                    ? "success"
                    : simulation?.state === "paused"
                      ? "warning"
                      : "neutral"
                }
              >
                {simulation?.state ?? "idle"}
              </Badge>
            }
          >
            <dl className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <dt className="text-slate-500">Route</dt>
                <dd className="mt-0.5 font-medium text-slate-200">
                  {simulation?.route_name ?? "No active route"}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Mode</dt>
                <dd className="mt-0.5 font-medium capitalize text-slate-200">
                  {simulation?.mode ?? "normal"}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Ticks</dt>
                <dd className="mt-0.5 font-medium tabular-nums text-slate-200">
                  {simulation?.tick ?? 0}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Broker</dt>
                <dd className="mt-0.5 font-medium text-slate-200">
                  {simulation?.mqtt_connected ? "MQTT connected" : "Fallback ingest"}
                </dd>
              </div>
            </dl>
            <p className="mt-4 flex items-start gap-2 rounded-lg border border-amber-500/20 bg-amber-500/5 px-3 py-2 text-[10px] leading-relaxed text-amber-200/70">
              <ShieldIcon className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              All vehicle actions are virtual. No ignition cutoff or immobilizer exists.
            </p>
          </Card>

          <Card
            title="Recent alerts"
            action={
              <Link to="/alerts" className="text-[11px] font-medium text-brand-400 hover:underline">
                View all
              </Link>
            }
          >
            {alerts.length === 0 ? (
              <EmptyState
                title="No alerts yet"
                description="Trigger a scenario from the simulator to see detections."
              />
            ) : (
              <ul className="space-y-3">
                {alerts.map((alert) => (
                  <li key={alert.id} className="border-b border-ink-600/40 pb-3 last:border-0 last:pb-0">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-xs font-semibold capitalize text-slate-200">
                        {alert.alert_type.replaceAll("_", " ")}
                      </p>
                      <SeverityBadge severity={alert.severity} />
                    </div>
                    <p className="mt-1 line-clamp-2 text-[11px] text-slate-400">
                      {alert.description}
                    </p>
                    <p className="mt-1 text-[10px] text-slate-600">
                      {alert.vehicle_id} · {timeAgo(alert.created_at)}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
