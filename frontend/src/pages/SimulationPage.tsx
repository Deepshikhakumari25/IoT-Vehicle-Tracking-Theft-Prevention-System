import { useMemo, useState } from "react";
import type { SimulationStatus } from "../types";
import { api } from "../lib/api";
import { useLiveEvent } from "../context/LiveContext";
import { useAsyncData, useLiveRefresh } from "../lib/hooks";
import { formatDateTime } from "../lib/format";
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
import { PlayIcon } from "../components/icons";

interface LogEntry {
  id: number;
  at: string;
  event: string;
  text: string;
}

const SCENARIOS: { name: string; label: string; duration?: number; tone: string }[] = [
  { name: "theft", label: "Theft (movement while locked)", tone: "danger" },
  { name: "ignition_tamper", label: "Ignition tamper", tone: "danger" },
  { name: "gps_loss", label: "GPS signal loss", duration: 15, tone: "warning" },
  { name: "gps_restore", label: "Restore GPS", tone: "info" },
  { name: "network_disconnect", label: "Network disconnection", duration: 15, tone: "warning" },
  { name: "network_restore", label: "Restore network", tone: "info" },
  { name: "stop_motion", label: "Stop vehicle motion", tone: "neutral" },
  { name: "normal", label: "Reset scenario", tone: "neutral" },
];

function Indicator({ label, value, ok }: { label: string; value: string; ok: boolean }) {
  return (
    <div className="flex items-center justify-between rounded-lg border border-ink-600/60 bg-ink-950/40 px-3 py-2">
      <span className="text-[11px] text-slate-500">{label}</span>
      <span
        className={`flex items-center gap-1.5 text-[11px] font-semibold ${ok ? "text-brand-300" : "text-rose-300"}`}
      >
        <span className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-brand-400" : "bg-rose-400"}`} />
        {value}
      </span>
    </div>
  );
}

export default function SimulationPage() {
  const status = useAsyncData(() => api.simulationStatus(), []);
  const routes = useAsyncData(() => api.routes(), []);
  const vehicles = useAsyncData(() => api.vehicles(), []);

  const [vehicleId, setVehicleId] = useState("VEH-001");
  const [routeId, setRouteId] = useState("sf-embarcadero");
  const [speed, setSpeed] = useState(40);
  const [simSpeed, setSimSpeed] = useState(1);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [log, setLog] = useState<LogEntry[]>([]);

  useLiveRefresh(() => void status.reload(true), ["simulation", "simulation_tick", "simulation_scenario"]);

  useLiveEvent((event) => {
    if (
      !["simulation", "simulation_tick", "simulation_scenario", "alert", "vehicle_control", "vehicle_offline"].includes(
        event.event,
      )
    ) {
      return;
    }
    const data = event.data as Record<string, unknown>;
    const text =
      event.event === "alert"
        ? `${data.severity ?? ""} ${data.alert_type ?? ""} · ${data.vehicle_id ?? ""}`
        : event.event === "simulation_tick"
          ? `tick ${data.tick ?? "?"} · mode ${data.mode ?? "?"} · ${data.speed_kmh ?? "?"} km/h`
          : event.event === "vehicle_control"
            ? `${data.command ?? ""} applied to ${data.vehicle_id ?? ""}`
            : event.event === "vehicle_offline"
              ? `${data.vehicle_id ?? ""} went offline`
              : JSON.stringify(data).slice(0, 120);
    setLog((current) =>
      [
        {
          id: Date.now() + Math.random(),
          at: new Date().toLocaleTimeString(),
          event: event.event,
          text,
        },
        ...current,
      ].slice(0, 100),
    );
  });

  const route = useMemo(() => routes.data?.find((item) => item.id === routeId), [routes.data, routeId]);
  const state = status.data?.state ?? "idle";
  const active = state === "running" || state === "paused";

  const run = async (key: string, action: () => Promise<SimulationStatus>, success: string) => {
    setBusy(key);
    setError(null);
    setMessage(null);
    try {
      const next = await action();
      status.setData(next);
      setMessage(success);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Simulation command failed");
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="fade-up">
      <PageHeader
        title="Simulation console"
        subtitle="Drive a virtual ESP32 vehicle along a real route, inject deterministic scenarios and watch detections live."
      />

      <ErrorBanner message={error ?? status.error ?? routes.error} />

      <div className="grid gap-5 xl:grid-cols-[1.1fr_1fr]">
        <Card
          title="Simulator"
          action={
            <Badge
              tone={state === "running" ? "success" : state === "paused" ? "warning" : "neutral"}
            >
              {state}
            </Badge>
          }
        >
          {status.loading && !status.data ? (
            <Spinner label="Reading simulator state" />
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-[11px] text-slate-500">Vehicle</label>
                  <select
                    className={inputClass}
                    value={vehicleId}
                    onChange={(event) => setVehicleId(event.target.value)}
                    disabled={active}
                  >
                    {vehicles.data?.map((vehicle) => (
                      <option key={vehicle.id} value={vehicle.id}>
                        {vehicle.name} ({vehicle.id})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="mb-1 block text-[11px] text-slate-500">Route</label>
                  <select
                    className={inputClass}
                    value={routeId}
                    onChange={(event) => setRouteId(event.target.value)}
                    disabled={active}
                  >
                    {routes.data?.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              {route && (
                <p className="mt-2 text-[11px] text-slate-500">
                  {route.description} · {route.distance_km.toFixed(2)} km · {route.city}
                </p>
              )}

              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 flex justify-between text-[11px] text-slate-500">
                    Cruising speed <span className="tabular-nums text-slate-300">{speed} km/h</span>
                  </label>
                  <input
                    type="range"
                    min={10}
                    max={120}
                    step={5}
                    value={speed}
                    onChange={(event) => setSpeed(Number(event.target.value))}
                    disabled={active}
                    className="w-full accent-[#14c8a6]"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] text-slate-500">Time multiplier</label>
                  <select
                    className={inputClass}
                    value={simSpeed}
                    onChange={(event) => setSimSpeed(Number(event.target.value))}
                    disabled={active}
                  >
                    {[1, 2, 5, 10].map((value) => (
                      <option key={value} value={value}>
                        {value}× speed
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="mt-5 flex flex-wrap gap-2">
                <button
                  className={buttonPrimary}
                  disabled={busy !== null || active}
                  onClick={() =>
                    void run(
                      "start",
                      () =>
                        api.startSimulation({
                          vehicle_id: vehicleId,
                          route_id: routeId,
                          speed_kmh: speed,
                          simulation_speed: simSpeed,
                        }),
                      "Simulation started",
                    )
                  }
                >
                  <PlayIcon className="h-4 w-4" /> Start
                </button>
                <button
                  className={buttonSecondary}
                  disabled={busy !== null || state !== "running"}
                  onClick={() => void run("pause", api.pauseSimulation, "Simulation paused")}
                >
                  Pause
                </button>
                <button
                  className={buttonSecondary}
                  disabled={busy !== null || state !== "paused"}
                  onClick={() => void run("resume", api.resumeSimulation, "Simulation resumed")}
                >
                  Resume
                </button>
                <button
                  className={buttonDanger}
                  disabled={busy !== null || !active}
                  onClick={() => void run("stop", api.stopSimulation, "Simulation stopped")}
                >
                  Stop
                </button>
              </div>
              {message && (
                <p className="mt-3 rounded-lg border border-brand-500/30 bg-brand-500/10 px-3 py-2 text-[11px] text-brand-300">
                  {message}
                </p>
              )}

              <div className="mt-5 grid gap-2 sm:grid-cols-2">
                <Indicator label="GPS fix" value={status.data?.gps_valid ? "valid" : "lost"} ok={status.data?.gps_valid ?? true} />
                <Indicator label="Network" value={status.data?.network_connected ? "connected" : "down"} ok={status.data?.network_connected ?? true} />
                <Indicator label="MQTT broker" value={status.data?.mqtt_connected ? "connected" : "fallback"} ok={status.data?.mqtt_connected ?? false} />
                <Indicator label="Mode" value={status.data?.mode ?? "normal"} ok={(status.data?.mode ?? "normal") === "normal"} />
                <Indicator label="Tick" value={String(status.data?.tick ?? 0)} ok />
                <Indicator label="Elapsed" value={`${status.data?.elapsed_seconds ?? 0}s`} ok />
              </div>

              <div className="mt-4 rounded-xl border border-ink-600/60 bg-ink-950/40 px-3 py-2.5 text-[11px] text-slate-400">
                <p className="font-medium text-slate-300">
                  {status.data?.route_name ?? "No route selected yet"}
                </p>
                <p className="mt-0.5">
                  Vehicle {status.data?.vehicle_id ?? "—"} · last update{" "}
                  {formatDateTime(status.data?.last_message_at)}
                </p>
                {status.data?.active_scenarios.length ? (
                  <p className="mt-1 text-amber-300">
                    Active: {status.data.active_scenarios.join(", ")}
                  </p>
                ) : null}
              </div>
            </>
          )}
        </Card>

        <div className="space-y-5">
          <Card title="Inject scenario">
            <div className="grid gap-2 sm:grid-cols-2">
              {SCENARIOS.map((scenario) => (
                <button
                  key={scenario.name}
                  disabled={busy !== null || !active}
                  onClick={() =>
                    void run(
                      scenario.name,
                      () => api.scenario(scenario.name, scenario.duration),
                      `Scenario "${scenario.label}" triggered`,
                    )
                  }
                  className={`rounded-lg border px-3 py-2 text-left text-[11px] font-medium transition disabled:cursor-not-allowed disabled:opacity-40 ${
                    scenario.tone === "danger"
                      ? "border-rose-500/40 bg-rose-500/5 text-rose-300 hover:bg-rose-500/15"
                      : scenario.tone === "warning"
                        ? "border-amber-500/40 bg-amber-500/5 text-amber-300 hover:bg-amber-500/15"
                        : "border-ink-600 bg-ink-800/40 text-slate-300 hover:border-brand-500/50"
                  }`}
                >
                  {scenario.label}
                  {scenario.duration ? ` (${scenario.duration}s)` : ""}
                </button>
              ))}
            </div>
            {!active && (
              <p className="mt-3 text-[10px] text-slate-500">
                Start the simulation to enable scenario injection.
              </p>
            )}
            <p className="mt-3 rounded-lg border border-amber-500/20 bg-amber-500/5 px-3 py-2 text-[10px] leading-relaxed text-amber-200/70">
              Theft scenarios only affect virtual state. This system never cuts ignition or
              controls a real vehicle.
            </p>
          </Card>

          <Card title="Live event stream">
            {log.length === 0 ? (
              <EmptyState
                title="Waiting for events"
                description="Start the simulation to see ticks, scenarios and alerts."
              />
            ) : (
              <ul className="max-h-80 space-y-1.5 overflow-y-auto font-mono text-[10px]">
                {log.map((entry) => (
                  <li key={entry.id} className="flex gap-2 border-b border-ink-600/30 pb-1.5">
                    <span className="shrink-0 text-slate-600">{entry.at}</span>
                    <span className="shrink-0 text-brand-400">{entry.event}</span>
                    <span className="truncate text-slate-400">{entry.text}</span>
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
