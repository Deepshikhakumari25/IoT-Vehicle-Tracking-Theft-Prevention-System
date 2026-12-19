import { useState } from "react";
import { api } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { useAsyncData, useLiveRefresh } from "../lib/hooks";
import { formatDateTime, timeAgo } from "../lib/format";
import {
  Badge,
  Card,
  EmptyState,
  ErrorBanner,
  PageHeader,
  SeverityBadge,
  Spinner,
  buttonSecondary,
  inputClass,
} from "../components/ui";

const SEVERITIES = ["", "critical", "high", "medium", "low", "info"];

export default function AlertsPage() {
  const { user } = useAuth();
  const canAcknowledge = user?.role === "admin" || user?.role === "operator";
  const [severity, setSeverity] = useState("");
  const [acknowledged, setAcknowledged] = useState("");
  const [vehicleId, setVehicleId] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);

  const vehicles = useAsyncData(() => api.vehicles(), []);
  const alerts = useAsyncData(
    () =>
      api.alerts({
        severity: severity || undefined,
        acknowledged: acknowledged === "" ? undefined : acknowledged === "true",
        vehicle_id: vehicleId || undefined,
        limit: 200,
      }),
    [severity, acknowledged, vehicleId],
  );
  const notifications = useAsyncData(() => api.notifications({ limit: 50 }), []);

  useLiveRefresh(() => void alerts.reload(true), ["alert", "alert_acknowledged"]);
  useLiveRefresh(() => void notifications.reload(true), ["alert"]);

  const acknowledge = async (id: number) => {
    setBusyId(id);
    try {
      await api.acknowledgeAlert(id, "Acknowledged from dashboard");
      await alerts.reload(true);
    } finally {
      setBusyId(null);
    }
  };

  const unread = notifications.data?.filter((item) => !item.is_read).length ?? 0;

  return (
    <div className="fade-up">
      <PageHeader
        title="Alerts & notifications"
        subtitle="Theft, geofence, GPS and reconnect detections with acknowledgement workflow."
        action={
          <button className={buttonSecondary} onClick={() => void alerts.reload()}>
            Refresh
          </button>
        }
      />

      <div className="grid gap-5 xl:grid-cols-[1.6fr_1fr]">
        <div className="space-y-4">
          <Card title="Filters">
            <div className="grid gap-3 sm:grid-cols-3">
              <div>
                <label className="mb-1 block text-[11px] text-slate-500">Severity</label>
                <select
                  className={inputClass}
                  value={severity}
                  onChange={(event) => setSeverity(event.target.value)}
                >
                  {SEVERITIES.map((value) => (
                    <option key={value} value={value}>
                      {value === "" ? "All severities" : value}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-[11px] text-slate-500">Acknowledged</label>
                <select
                  className={inputClass}
                  value={acknowledged}
                  onChange={(event) => setAcknowledged(event.target.value)}
                >
                  <option value="">Any</option>
                  <option value="false">Open only</option>
                  <option value="true">Acknowledged</option>
                </select>
              </div>
              <div>
                <label className="mb-1 block text-[11px] text-slate-500">Vehicle</label>
                <select
                  className={inputClass}
                  value={vehicleId}
                  onChange={(event) => setVehicleId(event.target.value)}
                >
                  <option value="">All vehicles</option>
                  {vehicles.data?.map((vehicle) => (
                    <option key={vehicle.id} value={vehicle.id}>
                      {vehicle.id}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </Card>

          <ErrorBanner message={alerts.error} />
          {alerts.loading && !alerts.data ? (
            <div className="flex h-40 items-center justify-center">
              <Spinner label="Loading alerts" />
            </div>
          ) : (
            <div className="space-y-2">
              {alerts.data?.length === 0 && (
                <EmptyState
                  title="No alerts match the filters"
                  description="Trigger a scenario in the simulator to generate detections."
                />
              )}
              {alerts.data?.map((alert) => (
                <div
                  key={alert.id}
                  className="rounded-xl border border-ink-600/60 bg-ink-900/70 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <SeverityBadge severity={alert.severity} />
                      <span className="text-sm font-semibold capitalize text-slate-200">
                        {alert.alert_type.replaceAll("_", " ")}
                      </span>
                    </div>
                    {alert.is_acknowledged ? (
                      <Badge tone="success">Acknowledged</Badge>
                    ) : canAcknowledge ? (
                      <button
                        className="rounded-lg border border-brand-500/40 bg-brand-500/10 px-3 py-1.5 text-[11px] font-semibold text-brand-300 transition hover:bg-brand-500/20 disabled:opacity-40"
                        disabled={busyId === alert.id}
                        onClick={() => void acknowledge(alert.id)}
                      >
                        {busyId === alert.id ? "Acknowledging…" : "Acknowledge"}
                      </button>
                    ) : (
                      <Badge tone="warning">Open</Badge>
                    )}
                  </div>
                  <p className="mt-2 text-xs text-slate-400">{alert.description}</p>
                  <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[10px] text-slate-600">
                    <span>Vehicle {alert.vehicle_id}</span>
                    <span>{formatDateTime(alert.created_at)}</span>
                    {alert.latitude != null && (
                      <span className="font-mono">
                        {alert.latitude.toFixed(5)}, {alert.longitude?.toFixed(5)}
                      </span>
                    )}
                    {alert.acknowledged_at && (
                      <span>acknowledged {timeAgo(alert.acknowledged_at)}</span>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-4">
          <Card
            title={`Notifications${unread ? ` (${unread} unread)` : ""}`}
            action={
              unread > 0 ? (
                <button
                  className="text-[11px] font-medium text-brand-400 hover:underline"
                  onClick={async () => {
                    await api.readAllNotifications();
                    await notifications.reload(true);
                  }}
                >
                  Mark all read
                </button>
              ) : undefined
            }
          >
            <ErrorBanner message={notifications.error} />
            {notifications.data?.length === 0 && (
              <p className="py-6 text-center text-xs text-slate-500">No notifications</p>
            )}
            <ul className="max-h-[560px] space-y-2 overflow-y-auto">
              {notifications.data?.map((notification) => (
                <li
                  key={notification.id}
                  className={`rounded-lg border px-3 py-2.5 ${
                    notification.is_read
                      ? "border-ink-600/40 bg-ink-950/30 opacity-60"
                      : "border-ink-600/70 bg-ink-950/60"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-[11px] font-semibold text-slate-200">
                      {notification.title}
                    </p>
                    {!notification.is_read && (
                      <button
                        className="text-[10px] font-medium text-brand-400 hover:underline"
                        onClick={async () => {
                          await api.readNotification(notification.id);
                          await notifications.reload(true);
                        }}
                      >
                        Read
                      </button>
                    )}
                  </div>
                  <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
                    {notification.message}
                  </p>
                  <p className="mt-1 text-[10px] text-slate-600">
                    {timeAgo(notification.created_at)}
                  </p>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </div>
  );
}
