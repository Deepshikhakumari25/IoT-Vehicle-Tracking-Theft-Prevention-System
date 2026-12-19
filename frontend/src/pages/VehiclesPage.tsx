import { useState } from "react";
import { Link } from "react-router-dom";
import type { Vehicle } from "../types";
import { api } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { useAsyncData, useLiveRefresh } from "../lib/hooks";
import { formatNumber, timeAgo } from "../lib/format";
import {
  Badge,
  Card,
  ErrorBanner,
  PageHeader,
  Spinner,
  buttonDanger,
  buttonPrimary,
  buttonSecondary,
} from "../components/ui";
import { LockIcon, UnlockIcon } from "../components/icons";

function VehicleCard({
  vehicle,
  canControl,
  onChanged,
}: {
  vehicle: Vehicle;
  canControl: boolean;
  onChanged: () => void;
}) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const status = vehicle.status;

  const control = async (action: "lock" | "unlock") => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const result = action === "lock" ? await api.lock(vehicle.id) : await api.unlock(vehicle.id);
      setMessage(result.message);
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Command failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span
              className={`h-2 w-2 rounded-full ${vehicle.is_online ? "bg-brand-400 live-dot" : "bg-slate-600"}`}
            />
            <h3 className="text-sm font-semibold text-slate-100">{vehicle.name}</h3>
          </div>
          <p className="mt-0.5 text-[11px] text-slate-500">
            {vehicle.id} · {vehicle.plate_number}
          </p>
        </div>
        <Badge tone={vehicle.security_status === "LOCKED" ? "success" : "neutral"}>
          {vehicle.security_status}
        </Badge>
      </div>

      <p className="mt-2 text-[11px] text-slate-500">
        {vehicle.make} {vehicle.model} · {vehicle.year} · {vehicle.color}
      </p>

      <dl className="mt-4 grid grid-cols-2 gap-3 text-xs">
        <div>
          <dt className="text-slate-500">Speed</dt>
          <dd className="mt-0.5 font-semibold tabular-nums text-slate-200">
            {formatNumber(status?.speed_kmh ?? 0, 1)} km/h
          </dd>
        </div>
        <div>
          <dt className="text-slate-500">Ignition</dt>
          <dd className="mt-0.5 font-semibold text-slate-200">{vehicle.ignition_status}</dd>
        </div>
        <div>
          <dt className="text-slate-500">GPS</dt>
          <dd className="mt-0.5 font-semibold text-slate-200">
            {status?.gps_valid === false ? "Lost" : "Valid"}
          </dd>
        </div>
        <div>
          <dt className="text-slate-500">Open alerts</dt>
          <dd className="mt-0.5 font-semibold text-slate-200">{vehicle.open_alert_count}</dd>
        </div>
        <div className="col-span-2">
          <dt className="text-slate-500">Last seen</dt>
          <dd className="mt-0.5 text-slate-300">{timeAgo(status?.last_seen_at)}</dd>
        </div>
      </dl>

      <div className="mt-4 flex flex-wrap gap-2">
        <button
          className={buttonPrimary}
          disabled={!canControl || busy || vehicle.security_status === "LOCKED"}
          onClick={() => control("lock")}
        >
          <LockIcon className="h-4 w-4" /> Lock
        </button>
        <button
          className={buttonDanger}
          disabled={!canControl || busy || vehicle.security_status === "UNLOCKED"}
          onClick={() => control("unlock")}
        >
          <UnlockIcon className="h-4 w-4" /> Unlock
        </button>
        <Link to={`/map?vehicle=${vehicle.id}`} className={buttonSecondary}>
          Open map
        </Link>
      </div>

      {message && (
        <p className="mt-3 rounded-lg border border-brand-500/30 bg-brand-500/10 px-3 py-2 text-[11px] text-brand-300">
          {message}
        </p>
      )}
      <ErrorBanner message={error} />
    </Card>
  );
}

export default function VehiclesPage() {
  const { user } = useAuth();
  const canControl = user?.role === "admin" || user?.role === "operator";
  const { data: vehicles, error, loading, reload } = useAsyncData(() => api.vehicles(), []);
  useLiveRefresh(() => void reload(true), ["telemetry", "vehicle_control", "alert"]);

  return (
    <div className="fade-up">
      <PageHeader
        title="Vehicles"
        subtitle="Registered virtual vehicles, current state and simulated security controls."
        action={
          <button className={buttonSecondary} onClick={() => void reload()}>
            Refresh
          </button>
        }
      />
      <ErrorBanner message={error} />
      {loading && !vehicles ? (
        <div className="flex h-64 items-center justify-center">
          <Spinner label="Loading vehicles" />
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 2xl:grid-cols-3">
          {vehicles?.map((vehicle) => (
            <VehicleCard
              key={vehicle.id}
              vehicle={vehicle}
              canControl={canControl}
              onChanged={() => void reload(true)}
            />
          ))}
        </div>
      )}
      {!canControl && (
        <p className="mt-4 text-[11px] text-slate-500">
          Your role can view vehicles but not issue LOCK/UNLOCK commands.
        </p>
      )}
    </div>
  );
}
