import { useEffect, useMemo, useState } from "react";
import { MapContainer, Marker, Polyline, TileLayer, useMap } from "react-leaflet";
import L from "leaflet";
import type { HistoryPoint, Trip } from "../types";
import { api } from "../lib/api";
import { useAsyncData } from "../lib/hooks";
import { formatDateTime, formatDistance, formatNumber, timeAgo } from "../lib/format";
import {
  Badge,
  Card,
  EmptyState,
  ErrorBanner,
  PageHeader,
  Spinner,
  buttonPrimary,
  buttonSecondary,
  inputClass,
} from "../components/ui";

const DEFAULT_CENTER: [number, number] = [37.7749, -122.4194];

function replayIcon() {
  return L.divIcon({
    className: "",
    html: '<div style="width:26px;height:26px;border-radius:9999px;background:#38e1c0;border:3px solid #0b1424;box-shadow:0 0 0 3px rgba(56,225,192,0.35),0 0 18px rgba(56,225,192,0.8);"></div>',
    iconSize: [26, 26],
    iconAnchor: [13, 13],
  });
}

function FollowReplay({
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
      map.panTo([latitude, longitude], { animate: true });
    }
  }, [enabled, latitude, longitude, map]);
  return null;
}

interface ReplayRange {
  since?: string;
  until?: string;
  label: string;
}

export default function ReplayPage() {
  const vehicles = useAsyncData(() => api.vehicles(), []);
  const [vehicleId, setVehicleId] = useState("");

  useEffect(() => {
    if (!vehicleId && vehicles.data && vehicles.data.length > 0) setVehicleId(vehicles.data[0].id);
  }, [vehicles.data, vehicleId]);

  const [range, setRange] = useState<ReplayRange>({ label: "Latest history" });
  const history = useAsyncData(
    () =>
      vehicleId
        ? api.history(vehicleId, { limit: 2000, since: range.since, until: range.until })
        : Promise.resolve({ vehicle_id: "", points: [], total: 0 }),
    [vehicleId, range.since, range.until],
  );
  const trips = useAsyncData(
    () => (vehicleId ? api.trips(vehicleId, { limit: 25 }) : Promise.resolve([])),
    [vehicleId],
  );

  const points = useMemo<HistoryPoint[]>(() => history.data?.points ?? [], [history.data]);
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(2);
  const [follow, setFollow] = useState(true);
  const [autoPlay, setAutoPlay] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  useEffect(() => {
    setIndex(0);
    setPlaying(autoPlay);
    setAutoPlay(false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [history.data]);

  useEffect(() => {
    if (!playing || points.length < 2) return;
    const timer = setInterval(() => {
      setIndex((current) => {
        if (current >= points.length - 1) {
          setPlaying(false);
          return current;
        }
        return current + 1;
      });
    }, 300 / speed);
    return () => clearInterval(timer);
  }, [playing, speed, points.length]);

  const current = points.length > 0 ? points[Math.min(index, points.length - 1)] : null;
  const traveled = points.slice(0, index + 1);
  const fullTrack = points.map((point) => [point.latitude, point.longitude] as [number, number]);

  const startTrip = (trip: Trip) => {
    setRange({
      since: trip.started_at,
      until: trip.ended_at ?? undefined,
      label: `Trip #${trip.id}`,
    });
    setAutoPlay(true);
  };

  const exportTrack = async (format: "geojson" | "csv") => {
    if (!vehicleId) return;
    setExportError(null);
    try {
      await api.exportHistory(vehicleId, format);
    } catch (err) {
      setExportError(err instanceof Error ? err.message : "Export failed");
    }
  };

  return (
    <div className="fade-up">
      <PageHeader
        title="Trip replay"
        subtitle="Replay recorded GPS tracks point by point, inspect trips and export the route."
        action={
          <div className="flex gap-2">
            <button className={buttonSecondary} disabled={!vehicleId} onClick={() => void exportTrack("geojson")}>
              Export GeoJSON
            </button>
            <button className={buttonSecondary} disabled={!vehicleId} onClick={() => void exportTrack("csv")}>
              Export CSV
            </button>
          </div>
        }
      />
      <ErrorBanner message={history.error ?? trips.error ?? exportError} />

      <div className="grid gap-5 xl:grid-cols-[1.6fr_1fr]">
        <div className="space-y-4">
          <Card
            title={`Replay · ${range.label}`}
            action={
              <Badge tone={playing ? "success" : "neutral"}>{playing ? "playing" : "paused"}</Badge>
            }
          >
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <select
                className={`${inputClass} max-w-xs`}
                value={vehicleId}
                onChange={(event) => {
                  setVehicleId(event.target.value);
                  setRange({ label: "Latest history" });
                }}
              >
                {vehicles.data?.map((vehicle) => (
                  <option key={vehicle.id} value={vehicle.id}>
                    {vehicle.name} ({vehicle.id})
                  </option>
                ))}
              </select>
              <button
                className={buttonSecondary}
                onClick={() => setRange({ label: "Latest history" })}
              >
                Full history
              </button>
              <label className="flex items-center gap-2 text-[11px] text-slate-400">
                <input
                  type="checkbox"
                  checked={follow}
                  onChange={(event) => setFollow(event.target.checked)}
                  className="h-4 w-4 accent-[#14c8a6]"
                />
                Follow
              </label>
            </div>

            <div className="h-[430px] overflow-hidden rounded-xl">
              <MapContainer
                center={
                  current ? [current.latitude, current.longitude] : DEFAULT_CENTER
                }
                zoom={14}
                scrollWheelZoom
                className="h-full w-full"
              >
                <TileLayer
                  attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
                  url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                />
                {fullTrack.length > 1 && (
                  <Polyline
                    positions={fullTrack}
                    pathOptions={{ color: "#64748b", weight: 2, opacity: 0.45 }}
                  />
                )}
                {traveled.length > 1 && (
                  <Polyline
                    positions={traveled.map((point) => [point.latitude, point.longitude])}
                    pathOptions={{ color: "#38e1c0", weight: 4, opacity: 0.9 }}
                  />
                )}
                {current && (
                  <Marker
                    position={[current.latitude, current.longitude]}
                    icon={replayIcon()}
                  />
                )}
                <FollowReplay
                  latitude={current?.latitude ?? null}
                  longitude={current?.longitude ?? null}
                  enabled={follow && playing}
                />
              </MapContainer>
            </div>

            {points.length === 0 ? (
              <div className="mt-4">
                <EmptyState
                  title="No recorded points"
                  description="Start a simulation or ingest telemetry, then replay the track here."
                />
              </div>
            ) : (
              <div className="mt-4 space-y-3">
                <div className="flex items-center gap-3">
                  <button
                    className={buttonPrimary}
                    onClick={() => {
                      if (index >= points.length - 1) setIndex(0);
                      setPlaying((value) => !value);
                    }}
                  >
                    {playing ? "Pause" : index >= points.length - 1 ? "Restart" : "Play"}
                  </button>
                  <button
                    className={buttonSecondary}
                    onClick={() => {
                      setPlaying(false);
                      setIndex(0);
                    }}
                  >
                    Reset
                  </button>
                  <select
                    className={`${inputClass} max-w-[110px]`}
                    value={speed}
                    onChange={(event) => setSpeed(Number(event.target.value))}
                  >
                    {[1, 2, 5, 10].map((value) => (
                      <option key={value} value={value}>
                        {value}× speed
                      </option>
                    ))}
                  </select>
                  <span className="text-[11px] tabular-nums text-slate-400">
                    {index + 1} / {points.length}
                  </span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={Math.max(points.length - 1, 0)}
                  value={index}
                  onChange={(event) => setIndex(Number(event.target.value))}
                  className="w-full accent-[#14c8a6]"
                />
                {current && (
                  <div className="grid grid-cols-2 gap-2 rounded-lg border border-ink-600/60 bg-ink-950/40 px-3 py-2 text-[11px] sm:grid-cols-4">
                    <span className="text-slate-400">
                      <span className="block text-[9px] uppercase text-slate-600">Time</span>
                      {formatDateTime(current.timestamp)}
                    </span>
                    <span className="text-slate-300">
                      <span className="block text-[9px] uppercase text-slate-600">Speed</span>
                      {formatNumber(current.speed_kmh, 1)} km/h
                    </span>
                    <span className="font-mono text-slate-300">
                      <span className="block text-[9px] uppercase text-slate-600">Position</span>
                      {current.latitude.toFixed(5)}, {current.longitude.toFixed(5)}
                    </span>
                    <span className="text-slate-300">
                      <span className="block text-[9px] uppercase text-slate-600">GPS</span>
                      {current.gps_valid ? "valid" : "lost"}
                    </span>
                  </div>
                )}
              </div>
            )}
          </Card>
        </div>

        <div className="space-y-4">
          <Card title="Recorded trips">
            {trips.loading && !trips.data ? (
              <Spinner label="Loading trips" />
            ) : !trips.data || trips.data.length === 0 ? (
              <EmptyState
                title="No trips yet"
                description="Trips are created automatically when a vehicle moves with ignition on."
              />
            ) : (
              <ul className="max-h-[540px] space-y-2 overflow-y-auto">
                {trips.data.map((trip) => (
                  <li
                    key={trip.id}
                    className="rounded-lg border border-ink-600/50 bg-ink-950/40 px-3 py-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-slate-200">Trip #{trip.id}</span>
                      <Badge tone={trip.status === "completed" ? "success" : "warning"}>
                        {trip.status}
                      </Badge>
                    </div>
                    <p className="mt-1 text-[10px] text-slate-500">
                      {formatDateTime(trip.started_at)} → {trip.ended_at ? formatDateTime(trip.ended_at) : "in progress"}
                    </p>
                    <div className="mt-1.5 flex items-center justify-between">
                      <p className="text-[10px] text-slate-400">
                        {formatDistance(trip.distance_km)} · max {formatNumber(trip.max_speed_kmh, 0)} km/h ·{" "}
                        {timeAgo(trip.started_at)}
                      </p>
                      <button
                        className="text-[10px] font-semibold text-brand-400 hover:underline"
                        onClick={() => startTrip(trip)}
                      >
                        Replay
                      </button>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="How replay works">
            <p className="text-[11px] leading-relaxed text-slate-400">
              The track is loaded from the telemetry history API (optionally bounded by a trip's
              start/end time), then played back point by point on the map. Export produces
              GeoJSON (LineString + points) or CSV from the backend, so the file contains exactly
              what is stored in the database.
            </p>
          </Card>
        </div>
      </div>
    </div>
  );
}
