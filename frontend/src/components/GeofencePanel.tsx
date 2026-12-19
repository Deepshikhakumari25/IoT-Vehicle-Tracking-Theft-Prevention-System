import { useState } from "react";
import type { Geofence } from "../types";
import { api } from "../lib/api";
import { formatNumber } from "../lib/format";
import { Card, ErrorBanner, buttonPrimary, inputClass } from "./ui";

function FenceRow({
  fence,
  canEdit,
  onChanged,
}: {
  fence: Geofence;
  canEdit: boolean;
  onChanged: () => Promise<void> | void;
}) {
  const [radius, setRadius] = useState(fence.radius_m);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const update = async (payload: Parameters<typeof api.updateGeofence>[1]) => {
    setBusy(true);
    setError(null);
    try {
      await api.updateGeofence(fence.id, payload);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Update failed");
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    setBusy(true);
    setError(null);
    try {
      await api.deleteGeofence(fence.id);
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Delete failed");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="rounded-lg border border-ink-600/50 bg-ink-950/40 px-3 py-2.5">
      <div className="flex items-center justify-between gap-2">
        <p className="truncate text-xs font-medium text-slate-200">{fence.name}</p>
        <span
          className={`h-2 w-2 shrink-0 rounded-full ${fence.is_active ? "bg-brand-400" : "bg-slate-600"}`}
        />
      </div>
      <p className="mt-0.5 font-mono text-[10px] text-slate-500">
        {fence.center_lat.toFixed(5)}, {fence.center_lon.toFixed(5)}
      </p>
      {canEdit ? (
        <>
          <div className="mt-2 flex items-center gap-2">
            <input
              type="number"
              min={11}
              max={50000}
              value={radius}
              onChange={(event) => setRadius(Number(event.target.value))}
              className="w-24 rounded-md border border-ink-600 bg-ink-950 px-2 py-1 text-[11px] text-slate-200"
              aria-label={`Radius for ${fence.name}`}
            />
            <span className="text-[10px] text-slate-500">m</span>
            <button
              className="rounded-md border border-ink-600 px-2 py-1 text-[10px] text-slate-300 hover:border-brand-500/50 disabled:opacity-40"
              disabled={busy || radius === fence.radius_m}
              onClick={() => void update({ radius_m: radius })}
            >
              Save
            </button>
            <button
              className="rounded-md border border-ink-600 px-2 py-1 text-[10px] text-slate-300 hover:border-brand-500/50 disabled:opacity-40"
              disabled={busy}
              onClick={() => void update({ is_active: !fence.is_active })}
            >
              {fence.is_active ? "Disable" : "Enable"}
            </button>
            <button
              className="ml-auto rounded-md border border-rose-500/40 px-2 py-1 text-[10px] text-rose-300 hover:bg-rose-500/10 disabled:opacity-40"
              disabled={busy}
              onClick={() => void remove()}
            >
              Delete
            </button>
          </div>
          <ErrorBanner message={error} />
        </>
      ) : (
        <p className="mt-1 text-[10px] text-slate-500">
          Radius {formatNumber(fence.radius_m, 0)} m · {fence.is_active ? "active" : "disabled"}
        </p>
      )}
    </div>
  );
}

export default function GeofencePanel({
  vehicleId,
  position,
  fences,
  canEdit,
  onChanged,
}: {
  vehicleId: string;
  position: [number, number] | null;
  fences: Geofence[];
  canEdit: boolean;
  onChanged: () => Promise<void> | void;
}) {
  const [name, setName] = useState("Vehicle geofence");
  const [radius, setRadius] = useState(200);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const create = async () => {
    if (!position) return;
    setBusy(true);
    setError(null);
    try {
      await api.createGeofence({
        vehicle_id: vehicleId,
        name: name.trim() || "Vehicle geofence",
        center_lat: position[0],
        center_lon: position[1],
        radius_m: radius,
      });
      await onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create geofence");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title={`Geofences · ${vehicleId || "no vehicle"}`}>
      <div className="space-y-2">
        {fences.length === 0 && (
          <p className="text-[11px] text-slate-500">No geofences configured.</p>
        )}
        {fences.map((fence) => (
          <FenceRow key={fence.id} fence={fence} canEdit={canEdit} onChanged={onChanged} />
        ))}
      </div>

      {canEdit && (
        <div className="mt-4 border-t border-ink-600/50 pt-3">
          <p className="mb-2 text-[10px] uppercase tracking-wide text-slate-500">
            New geofence at current position
          </p>
          <div className="flex flex-wrap gap-2">
            <input
              className={`${inputClass} min-w-0 flex-1`}
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Geofence name"
              aria-label="Geofence name"
            />
            <input
              type="number"
              min={11}
              max={50000}
              value={radius}
              onChange={(event) => setRadius(Number(event.target.value))}
              className="w-24 rounded-lg border border-ink-600 bg-ink-950/70 px-2 py-2 text-xs text-slate-200"
              aria-label="New geofence radius"
            />
            <button
              className={buttonPrimary}
              disabled={busy || !position}
              onClick={() => void create()}
              title={!position ? "Vehicle position unknown" : undefined}
            >
              Add
            </button>
          </div>
          {!position && (
            <p className="mt-1 text-[10px] text-slate-500">
              Waiting for a vehicle position before creating a fence.
            </p>
          )}
          <ErrorBanner message={error} />
        </div>
      )}
    </Card>
  );
}
