import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../lib/api";
import { useAsyncData, useLiveRefresh } from "../lib/hooks";
import { formatDistance, formatNumber } from "../lib/format";
import {
  Card,
  EmptyState,
  ErrorBanner,
  PageHeader,
  Spinner,
  StatCard,
  inputClass,
} from "../components/ui";

const SEVERITY_COLORS: Record<string, string> = {
  critical: "#fb7185",
  high: "#fb923c",
  medium: "#fbbf24",
  low: "#38bdf8",
  info: "#94a3b8",
};

const tooltipStyle = {
  backgroundColor: "#111d33",
  border: "1px solid #213356",
  borderRadius: 10,
  color: "#e2e8f0",
  fontSize: 12,
};

function timestampLabel(value: string): string {
  const normalized = /Z$|[+-]\d{2}:\d{2}$/.test(value) ? value : `${value}Z`;
  return new Date(normalized).toLocaleTimeString(undefined, {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export default function AnalyticsPage() {
  const [selectedId, setSelectedId] = useState("");
  const vehicles = useAsyncData(() => api.vehicles(), []);
  const fleet = useAsyncData(() => api.fleetOverview(), []);

  useEffect(() => {
    if (!selectedId && vehicles.data && vehicles.data.length > 0) {
      setSelectedId(vehicles.data[0].id);
    }
  }, [vehicles.data, selectedId]);

  const analytics = useAsyncData(
    () => (selectedId ? api.vehicleAnalytics(selectedId) : Promise.resolve(null)),
    [selectedId],
  );
  const history = useAsyncData(
    () =>
      selectedId
        ? api.history(selectedId, { limit: 300 })
        : Promise.resolve({ vehicle_id: "", points: [], total: 0 }),
    [selectedId],
  );

  useLiveRefresh(() => {
    void fleet.reload(true);
    void analytics.reload(true);
    void history.reload(true);
  }, ["telemetry", "alert"]);

  const speedSeries = useMemo(
    () =>
      (history.data?.points ?? []).map((point) => ({
        time: timestampLabel(point.timestamp),
        speed: point.speed_kmh,
      })),
    [history.data],
  );

  const severitySeries = useMemo(() => {
    const counts = analytics.data?.alerts_by_severity ?? {};
    return ["critical", "high", "medium", "low", "info"].map((severity) => ({
      severity,
      count: counts[severity] ?? 0,
    }));
  }, [analytics.data]);

  return (
    <div className="fade-up">
      <PageHeader
        title="Analytics"
        subtitle="Distance, speed and security metrics derived from persisted telemetry."
      />

      <ErrorBanner message={fleet.error ?? analytics.error ?? history.error} />

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Fleet distance"
          value={formatDistance(fleet.data?.total_distance_km)}
          hint="Odometer total across vehicles"
        />
        <StatCard
          label="Telemetry samples"
          value={formatNumber(fleet.data?.telemetry_count ?? 0, 0)}
          hint="Persisted GPS readings"
        />
        <StatCard
          label="Alerts"
          value={fleet.data?.total_alerts ?? 0}
          hint={`${fleet.data?.unacknowledged_alerts ?? 0} unacknowledged`}
          accent="text-amber-300"
        />
        <StatCard
          label="Active trips"
          value={fleet.data?.active_trips ?? 0}
          hint="Ignition on and moving"
          accent="text-brand-400"
        />
      </div>

      <div className="mt-5 grid gap-5 xl:grid-cols-[1fr_1.7fr]">
        <Card title="Vehicle analytics">
          <label className="mb-1.5 block text-xs font-medium text-slate-400">Vehicle</label>
          <select
            className={inputClass}
            value={selectedId}
            onChange={(event) => setSelectedId(event.target.value)}
          >
            {vehicles.data?.map((vehicle) => (
              <option key={vehicle.id} value={vehicle.id}>
                {vehicle.name} ({vehicle.id})
              </option>
            ))}
          </select>

          {analytics.loading && !analytics.data ? (
            <div className="mt-6">
              <Spinner label="Computing analytics" />
            </div>
          ) : analytics.data ? (
            <dl className="mt-5 grid grid-cols-2 gap-4 text-xs">
              <div>
                <dt className="text-slate-500">Distance</dt>
                <dd className="mt-0.5 text-lg font-semibold tabular-nums text-slate-100">
                  {formatDistance(analytics.data.distance_km)}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Average speed</dt>
                <dd className="mt-0.5 text-lg font-semibold tabular-nums text-slate-100">
                  {formatNumber(analytics.data.avg_speed_kmh, 1)}{" "}
                  <span className="text-[10px] text-slate-500">km/h</span>
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Max speed</dt>
                <dd className="mt-0.5 text-lg font-semibold tabular-nums text-slate-100">
                  {formatNumber(analytics.data.max_speed_kmh, 1)}{" "}
                  <span className="text-[10px] text-slate-500">km/h</span>
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Trips</dt>
                <dd className="mt-0.5 text-lg font-semibold tabular-nums text-slate-100">
                  {analytics.data.trip_count}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Telemetry</dt>
                <dd className="mt-0.5 text-lg font-semibold tabular-nums text-slate-100">
                  {analytics.data.telemetry_count}
                </dd>
              </div>
              <div>
                <dt className="text-slate-500">Open alerts</dt>
                <dd className="mt-0.5 text-lg font-semibold tabular-nums text-amber-300">
                  {analytics.data.open_alerts}
                </dd>
              </div>
            </dl>
          ) : null}
        </Card>

        <Card title="Speed over time">
          {speedSeries.length === 0 ? (
            <EmptyState
              title="No telemetry recorded"
              description="Start a simulation or ingest telemetry to populate this chart."
            />
          ) : (
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={speedSeries}>
                  <CartesianGrid stroke="#1e293b" strokeDasharray="3 4" />
                  <XAxis dataKey="time" tick={{ fill: "#64748b", fontSize: 10 }} minTickGap={40} />
                  <YAxis
                    tick={{ fill: "#64748b", fontSize: 10 }}
                    unit=" km/h"
                    width={60}
                  />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Line
                    type="monotone"
                    dataKey="speed"
                    name="Speed (km/h)"
                    stroke="#38e1c0"
                    strokeWidth={2}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </Card>
      </div>

      <Card className="mt-5" title="Alerts by severity">
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={severitySeries}>
              <CartesianGrid stroke="#1e293b" strokeDasharray="3 4" vertical={false} />
              <XAxis dataKey="severity" tick={{ fill: "#64748b", fontSize: 11 }} />
              <YAxis allowDecimals={false} tick={{ fill: "#64748b", fontSize: 10 }} width={30} />
              <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "#17264255" }} />
              <Bar dataKey="count" name="Alerts" radius={[6, 6, 0, 0]}>
                {severitySeries.map((entry) => (
                  <Cell key={entry.severity} fill={SEVERITY_COLORS[entry.severity]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
    </div>
  );
}
