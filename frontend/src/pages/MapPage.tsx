import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Circle, MapContainer, Marker, Polyline, TileLayer, useMap } from "react-leaflet";
import L from "leaflet";
import type { Geofence, HistoryPoint, Vehicle } from "../types";
import { api } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { useLiveEvent } from "../context/LiveContext";
import { formatDateTime, formatNumber, securityClasses, timeAgo } from "../lib/format";
import { useAsyncData } from "../lib/hooks";
import {
  Badge,
  Card,
  EmptyState,
  ErrorBanner,
  PageHeader,
  Spinner,
  buttonDanger,
  buttonPrimary,
  buttonSecondary,
  inputClass,
} from "../components/ui";
import { LockIcon, UnlockIcon } from "../components/icons";
import GeofencePanel from "../components/GeofencePanel";

const DEFAULT_CENTER: [number, number] = [37.7749, -122.4194];

function vehicleIcon(selected: boolean, locked: boolean, online: boolean) {
  const color = locked ? "#38e1c0" : online ? "#60a5fa" : "#64748b";
  const size = selected ? 30 : 22;
  return L.divIcon({
    className: "",
    html: `<div style="width:${size}px;height:${size}px;border-radius:9999px;background:${color};border:3px solid #0b1424;box-shadow:0 0 0 2px ${color}66, 0 0 14px ${color}88;"></div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}

function FollowVehicle({
  latitude,
  longitude,
  enabled,
}: {
  latitude: number | null;
  longitude: number | null;
  enabled: boolean;
}) {
  const map = useMap();
  useEffect(() => {
    if (enabled && latitude != null && longitude != null) {
      map.flyTo([latitude, longitude], Math.max(map.getZoom(), 15), { duration: 1 });
    }
  }, [enabled, latitude, longitude, map]);
  return null;
}

interface LivePosition {
  latitude: number;
  longitude: number;
  speed_kmh: number;
  gps_valid: boolean;
  security_status: string;
  ignition_status: string;
  timestamp: string;
}

export default function MapPage() {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const canControl = user?.role === "admin" || user?.role === "operator";
  const [selectedId, setSelectedId] = useState<string>(searchParams.get("vehicle") ?? "");
  const [history, setHistory] = useState<HistoryPoint[]>([]);
  const [geofences, setGeofences] = useState<Geofence[]>([]);
  const [live, setLive] = useState<Record<string, LivePosition>>({});
  const [follow, setFollow] = useState(true);
  const [showHistory, setShowHistory] = useState(true);
  const [actionMessage, setActionMessage] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);

  const { data: vehicles, error, loading, reload } = useAsyncData(() => api.vehicles(), []);

  useEffect(() => {
    if (!selectedId && vehicles && vehicles.length > 0) setSelectedId(vehicles[0].id);
  }, [vehicles, selectedId]);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    Promise.all([api.history(selectedId, { limit: 400 }), api.geofences(selectedId)])
      .then(([historyResponse, fences]) => {
        if (cancelled) return;
        setHistory(historyResponse.points);
        setGeofences(fences);
      })
      .catch(() => {
        if (!cancelled) {
          setHistory([]);
          setGeofences([]);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId, refreshKey]);

  useLiveEvent((event) => {
    if (event.event !== "telemetry") return;
    const data = event.data as unknown as LivePosition & { vehicle_id: string };
    setLive((current) => ({ ...current, [data.vehicle_id]: data }));
    if (data.vehicle_id === selectedId && showHistory) {
      setHistory((current) => [
        ...current.slice(-499),
        {
          id: Date.now(),
          latitude: data.latitude,
          longitude: data.longitude,
          speed_kmh: data.speed_kmh,
          heading: 0,
          timestamp: data.timestamp,
          gps_valid: data.gps_valid,
          ignition_status: data.ignition_status as HistoryPoint["ignition_status"],
          security_status: data.security_status as HistoryPoint["security_status"],
          simulation_status: "live",
        },
      ]);
    }
  });

  const selected: Vehicle | undefined = useMemo(
    () => vehicles?.find((vehicle) => vehicle.id === selectedId),
    [vehicles, selectedId],
  );

  const selectedLive = selectedId ? live[selectedId] : undefined;
  const latitude = selectedLive?.latitude ?? selected?.status?.latitude ?? null;
  const longitude = selectedLive?.longitude ?? selected?.status?.longitude ?? null;
  const position: [number, number] | null =
    latitude != null && longitude != null ? [latitude, longitude] : null;
  const securityStatus = selectedLive?.security_status ?? selected?.security_status ?? "UNLOCKED";
  const speed = selectedLive?.speed_kmh ?? selected?.status?.speed_kmh ?? 0;
  const gpsValid = selectedLive?.gps_valid ?? selected?.status?.gps_valid ?? true;

  const runControl = async (action: "lock" | "unlock") => {
    if (!selectedId) return;
    setBusy(true);
    setActionError(null);
    setActionMessage(null);
    try {
      const result = action === "lock" ? await api.lock(selectedId) : await api.unlock(selectedId);
      setActionMessage(result.message);
      await reload(true);
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Control command failed");
    } finally {
      setBusy(false);
    }
  };

  const reloadFences = useCallback(async () => {
    if (!selectedId) return;
    try {
      setGeofences(await api.geofences(selectedId));
    } catch {
      setGeofences([]);
    }
  }, [selectedId]);

  return (
    <div className="fade-up">
      <PageHeader
        title="Live map"
        subtitle="Real-time vehicle positions on OpenStreetMap with geofences and recorded route history."
        action={
          <button className={buttonSecondary} onClick={() => setRefreshKey((value) => value + 1)}>
            Refresh history
          </button>
        }
      />

      <ErrorBanner message={error} />

      <div className="grid gap-5 xl:grid-cols-[1.7fr_1fr]">
        <Card className="overflow-hidden" title="Vehicle positions">
          {loading && !vehicles ? (
            <div className="flex h-80 items-center justify-center">
              <Spinner label="Loading vehicles" />
            </div>
          ) : (
            <div className="h-[480px] overflow-hidden rounded-xl">
              <MapContainer
                center={position ?? DEFAULT_CENTER}
                zoom={14}
                scrollWheelZoom
                className="h-full w-full"
              >
                <TileLayer
                  attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />
                {vehicles?.map((vehicle) => {
                  const liveVehicle = live[vehicle.id];
                  const lat = liveVehicle?.latitude ?? vehicle.status?.latitude;
                  const lon = liveVehicle?.longitude ?? vehicle.status?.longitude;
                  if (lat == null || lon == null) return null;
                  return (
                    <Marker
                      key={vehicle.id}
                      position={[lat, lon]}
                      icon={vehicleIcon(
                        vehicle.id === selectedId,
                        (liveVehicle?.security_status ?? vehicle.security_status) === "LOCKED",
                        vehicle.is_online,
                      )}
                      eventHandlers={{ click: () => setSelectedId(vehicle.id) }}
                    />
                  );
                })}
                {showHistory && history.length > 1 && (
                  <Polyline
                    positions={history.map((point) => [point.latitude, point.longitude])}
                    pathOptions={{ color: "#38e1c0", weight: 3, opacity: 0.75 }}
                  />
                )}
                {geofences
                  .filter((fence) => fence.is_active)
                  .map((fence) => (
                    <Circle
                      key={fence.id}
                      center={[fence.center_lat, fence.center_lon]}
                      radius={fence.radius_m}
                      pathOptions={{
                        color: "#f59e0b",
                        fillColor: "#f59e0b",
                        fillOpacity: 0.06,
                        weight: 1.5,
                        dashArray: "6 5",
                      }}
                    />
                  ))}
                <FollowVehicle
                  latitude={latitude}
                  longitude={longitude}
                  enabled={follow}
                />
              </MapContainer>
            </div>
          )}
        </Card>

        <div className="space-y-5">
          <Card title="Vehicle control">
            <label className="mb-1.5 block text-xs font-medium text-slate-400">Selected vehicle</label>
            <select
              className={inputClass}
              value={selectedId}
              onChange={(event) => setSelectedId(event.target.value)}
            >
              {vehicles?.map((vehicle) => (
                <option key={vehicle.id} value={vehicle.id}>
                  {vehicle.name} ({vehicle.id})
                </option>
              ))}
            </select>

            {selected && (
              <div className="mt-4 space-y-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase ${securityClasses(securityStatus)}`}
                  >
                    {securityStatus}
                  </span>
                  <Badge tone={selected.is_online ? "success" : "neutral"}>
                    {selected.is_online ? "online" : "offline"}
                  </Badge>
                  <Badge tone={gpsValid ? "info" : "danger"}>
                    {gpsValid ? "GPS fix" : "GPS lost"}
                  </Badge>
                </div>

                <dl className="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <dt className="text-slate-500">Speed</dt>
                    <dd className="mt-0.5 font-semibold tabular-nums text-slate-200">
                      {formatNumber(speed, 1)} km/h
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Ignition</dt>
                    <dd className="mt-0.5 font-semibold text-slate-200">
                      {selectedLive?.ignition_status ?? selected.ignition_status}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Position</dt>
                    <dd className="mt-0.5 font-mono text-[11px] text-slate-300">
                      {position ? `${position[0].toFixed(5)}, ${position[1].toFixed(5)}` : "unknown"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Last seen</dt>
                    <dd className="mt-0.5 text-slate-300">
                      {timeAgo(selected.status?.last_seen_at)}
                    </dd>
                  </div>
                </dl>

                <div className="flex gap-2 pt-1">
                  <button
                    className={buttonPrimary}
                    disabled={!canControl || busy || securityStatus === "LOCKED"}
                    onClick={() => runControl("lock")}
                    title={!canControl ? "Requires operator or admin role" : undefined}
                  >
                    <LockIcon className="h-4 w-4" /> Lock
                  </button>
                  <button
                    className={buttonDanger}
                    disabled={!canControl || busy || securityStatus === "UNLOCKED"}
                    onClick={() => runControl("unlock")}
                    title={!canControl ? "Requires operator or admin role" : undefined}
                  >
                    <UnlockIcon className="h-4 w-4" /> Unlock
                  </button>
                </div>
                {actionMessage && (
                  <p className="rounded-lg border border-brand-500/30 bg-brand-500/10 px-3 py-2 text-[11px] text-brand-300">
                    {actionMessage}
                  </p>
                )}
                <ErrorBanner message={actionError} />
                <p className="text-[10px] leading-relaxed text-slate-600">
                  Commands only change the virtual vehicle state and publish to the local MQTT
                  control topic. No immobilizer is involved.
                </p>
              </div>
            )}
          </Card>

          <Card title="Map options">
            <label className="flex items-center justify-between rounded-lg border border-ink-600/60 px-3 py-2 text-xs text-slate-300">
              Follow selected vehicle
              <input
                type="checkbox"
                checked={follow}
                onChange={(event) => setFollow(event.target.checked)}
                className="h-4 w-4 accent-[#14c8a6]"
              />
            </label>
            <label className="mt-2 flex items-center justify-between rounded-lg border border-ink-600/60 px-3 py-2 text-xs text-slate-300">
              Show route history
              <input
                type="checkbox"
                checked={showHistory}
                onChange={(event) => setShowHistory(event.target.checked)}
                className="h-4 w-4 accent-[#14c8a6]"
              />
            </label>
            <div className="mt-3 text-[11px] text-slate-500">
              {geofences.length === 0
                ? "No geofence configured for this vehicle."
                : `${geofences.length} geofence(s) drawn on the map.`}
            </div>
          </Card>

          <GeofencePanel
            vehicleId={selectedId}
            position={position}
            fences={geofences}
            canEdit={canControl}
            onChanged={reloadFences}
          />
        </div>
      </div>

      <Card className="mt-5" title={`Route history${selected ? ` · ${selected.id}` : ""}`}>
        {history.length === 0 ? (
          <EmptyState
            title="No route history yet"
            description="Start the simulator or ingest telemetry to populate the recorded track."
          />
        ) : (
          <div className="max-h-72 overflow-auto rounded-lg border border-ink-600/50">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-ink-800 text-[10px] uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-3 py-2">Timestamp</th>
                  <th className="px-3 py-2">Latitude</th>
                  <th className="px-3 py-2">Longitude</th>
                  <th className="px-3 py-2">Speed</th>
                  <th className="px-3 py-2">GPS</th>
                  <th className="px-3 py-2">Security</th>
                </tr>
              </thead>
              <tbody>
                {[...history].reverse().slice(0, 100).map((point) => (
                  <tr key={`${point.id}-${point.timestamp}`} className="border-t border-ink-600/30">
                    <td className="px-3 py-2 text-slate-400">{formatDateTime(point.timestamp)}</td>
                    <td className="px-3 py-2 font-mono text-slate-300">
                      {point.latitude.toFixed(6)}
                    </td>
                    <td className="px-3 py-2 font-mono text-slate-300">
                      {point.longitude.toFixed(6)}
                    </td>
                    <td className="px-3 py-2 tabular-nums text-slate-300">
                      {formatNumber(point.speed_kmh, 1)} km/h
                    </td>
                    <td className="px-3 py-2">{point.gps_valid ? "valid" : "lost"}</td>
                    <td className="px-3 py-2">{point.security_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
