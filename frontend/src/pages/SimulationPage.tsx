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

function stateTone(state: string): "success" | "warning" | "neutral" {
  if (state === "running") return "success";
  if (state === "paused") return "warning";
  return "neutral";
}

export default function SimulationPage() {
  const sessions = useAsyncData(() => api.simulationSessions(), []);
  const routes = useAsyncData(() => api.routes(), []);
  const vehicles = useAsyncData(() => api.vehicles(), []);

  const [vehicleId, setVehicleId] = useState("VEH-001");
  const [routeId, setRouteId] = useState("sf-embarcadero");
  const [speed, setSpeed] = useState(40);
  const [simSpeed, setSimSpeed] = useState(1);
  const [selectedVehicleId, setSelectedVehicleId] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [log, setLog] = useState<LogEntry[]>([]);

  useLiveRefresh(
    () => void sessions.reload(true),
    ["simulation", "simulation_tick", "simulation_scenario"],
  );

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
          ? `tick ${data.tick ?? "?"} · mode ${data.mode ?? "?"} · ${data.speed_kmh ?? "?"} km/h · ${data.vehicle_id ?? ""}`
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
  const sessionList: SimulationStatus[] = sessions.data ?? [];
  const selected =
    sessionList.find((session) => session.vehicle_id === selectedVehicleId) ?? sessionList[0] ?? null;
  const targetVehicle = selected?.vehicle_id;
  const active = selected !== null && selected.state !== "stopped";
  const vehicleBusy = sessionList.some(
    (session) => session.vehicle_id === vehicleId && session.state !== "stopped",
  );

  const run = async (key: string, action: () => Promise<SimulationStatus>, success: string) => {
    setBusy(key);
    setError(null);
    setMessage(null);
    try {
      await action();
      setMessage(success);
      await sessions.reload(true);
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
        subtitle="Run multiple virtual vehicles concurrently, inject deterministic scenarios and watch detections live."
        action={
          <button className={buttonSecondary} onClick={() => void sessions.reload()}>
            Refresh sessions
          </button>
        }
      />

      <ErrorBanner message={error ?? sessions.error ?? routes.error} />

      <div className="grid gap-5 xl:grid-cols-[1.1fr_1fr]">
        <Card
          title="Start a simulation"
          action={<Badge tone="neutral">{sessionList.length} session(s)</Badge>}
        >
          {sessions.loading && !sessions.data ? (
            <Spinner label="Reading simulator sessions" />
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-[11px] text-slate-500">Vehicle</label>
                  <select
                    className={inputClass}
                    value={vehicleId}
                    onChange={(event) => setVehicleId(event.target.value)}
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
                    className="w-full accent-[#14c8a6]"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] text-slate-500">Time multiplier</label>
                  <select
                    className={inputClass}
                    value={simSpeed}
                    onChange={(event) => setSimSpeed(Number(event.target.value))}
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
                  disabled={busy !== null || vehicleBusy}
                  title={vehicleBusy ? "This vehicle already has an active session" : undefined}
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
                      `Simulation started for ${vehicleId}`,
                    )
                  }
                >
                  <PlayIcon className="h-4 w-4" /> Start
                </button>
                <button
                  className={buttonDanger}
                  disabled={busy !== null || sessionList.length === 0}
                  onClick={() => void run("stop-all", () => api.stopSimulation(), "All simulations stopped")}
                >
                  Stop all
                </button>
              </div>
              {vehicleBusy && (
                <p className="mt-2 text-[10px] text-amber-300/80">
                  {vehicleId} already has an active session - stop it first or pick another vehicle.
                </p>
              )}
              {message && (
                <p className="mt-3 rounded-lg border border-brand-500/30 bg-brand-500/10 px-3 py-2 text-[11px] text-brand-300">
                  {message}
                </p>
              )}

              <div className="mt-5 border-t border-ink-600/50 pt-4">
                <p className="mb-2 text-[10px] uppercase tracking-wide text-slate-500">
                  Selected session
                </p>
                {selected ? (
                  <>
                    <div className="mb-2 flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-slate-200">{selected.vehicle_id}</span>
                      <Badge tone={stateTone(selected.state)}>{selected.state}</Badge>
                      <span className="text-[10px] text-slate-500">{selected.route_name}</span>
                    </div>
                    <div className="mb-3 flex flex-wrap gap-2">
                      <button
                        className={buttonSecondary}
                        disabled={busy !== null || selected.state !== "running"}
                        onClick={() =>
                          void run(
                            "pause",
                            () => api.pauseSimulation(selected.vehicle_id!),
                            `Paused ${selected.vehicle_id}`,
                          )
                        }
                      >
                        Pause
                      </button>
                      <button
                        className={buttonSecondary}
                        disabled={busy !== null || selected.state !== "paused"}
                        onClick={() =>
                          void run(
                            "resume",
                            () => api.resumeSimulation(selected.vehicle_id!),
                            `Resumed ${selected.vehicle_id}`,
                          )
                        }
                      >
                        Resume
                      </button>
                      <button
                        className={buttonDanger}
                        disabled={busy !== null || selected.state === "stopped"}
                        onClick={() =>
                          void run(
                            "stop",
                            () => api.stopSimulation(selected.vehicle_id!),
                            `Stopped ${selected.vehicle_id}`,
                          )
                        }
                      >
                        Stop
                      </button>
                    </div>
                    <div className="grid gap-2 sm:grid-cols-2">
                      <Indicator label="GPS fix" value={selected.gps_valid ? "valid" : "lost"} ok={selected.gps_valid} />
                      <Indicator label="Network" value={selected.network_connected ? "connected" : "down"} ok={selected.network_connected} />
                      <Indicator label="MQTT broker" value={selected.mqtt_connected ? "connected" : "fallback"} ok={selected.mqtt_connected} />
                      <Indicator label="Mode" value={selected.mode} ok={selected.mode === "normal"} />
                      <Indicator label="Tick" value={String(selected.tick)} ok />
                      <Indicator label="Elapsed" value={`${selected.elapsed_seconds}s`} ok />
                    </div>
                    <p className="mt-2 text-[10px] text-slate-500">
                      Last update {formatDateTime(selected.last_message_at)}
                      {selected.active_scenarios.length > 0 && (
                        <span className="text-amber-300"> · active: {selected.active_scenarios.join(", ")}</span>
                      )}
                    </p>
                    {selected.last_error && (
                      <p className="mt-1 text-[10px] text-rose-300">{selected.last_error}</p>
                    )}
                  </>
                ) : (
                  <p className="text-[11px] text-slate-500">
                    No session yet - start one above to control it.
                  </p>
                )}
              </div>
            </>
          )}
        </Card>

        <div className="space-y-5">
          <Card title="Simulation sessions">
            {sessionList.length === 0 ? (
              <EmptyState
                title="No sessions"
                description="Start a virtual vehicle to see it here. Multiple vehicles can run at once."
              />
            ) : (
              <div className="overflow-x-auto rounded-lg border border-ink-600/50">
                <table className="w-full text-left text-[11px]">
                  <thead className="bg-ink-800 text-[9px] uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-2.5 py-2">Vehicle</th>
                      <th className="px-2.5 py-2">State</th>
                      <th className="px-2.5 py-2">Mode</th>
                      <th className="px-2.5 py-2">Tick</th>
                      <th className="px-2.5 py-2">GPS</th>
                      <th className="px-2.5 py-2">Net</th>
                    </tr>
                  </thead>
                  <tbody>
                    {sessionList.map((session) => (
                      <tr
                        key={session.vehicle_id}
                        onClick={() => setSelectedVehicleId(session.vehicle_id ?? "")}
                        className={`cursor-pointer border-t border-ink-600/30 transition hover:bg-ink-800/50 ${
                          selected?.vehicle_id === session.vehicle_id ? "bg-ink-800/70" : ""
                        }`}
                      >
                        <td className="px-2.5 py-2 font-medium text-slate-200">{session.vehicle_id}</td>
                        <td className="px-2.5 py-2">
                          <Badge tone={stateTone(session.state)}>{session.state}</Badge>
                        </td>
                        <td className="px-2.5 py-2 capitalize text-slate-400">{session.mode}</td>
                        <td className="px-2.5 py-2 tabular-nums text-slate-400">{session.tick}</td>
                        <td className={`px-2.5 py-2 ${session.gps_valid ? "text-brand-300" : "text-rose-300"}`}>
                          {session.gps_valid ? "ok" : "lost"}
                        </td>
                        <td className={`px-2.5 py-2 ${session.network_connected ? "text-brand-300" : "text-rose-300"}`}>
                          {session.network_connected ? "ok" : "down"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card title="Inject scenario">
            <p className="mb-2 text-[10px] text-slate-500">
              Target: {targetVehicle ?? "no session selected"}
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              {SCENARIOS.map((scenario) => (
                <button
                  key={scenario.name}
                  disabled={busy !== null || !active}
                  onClick={() =>
                    void run(
                      scenario.name,
                      () => api.scenario(scenario.name, scenario.duration, targetVehicle ?? undefined),
                      `Scenario "${scenario.label}" triggered on ${targetVehicle}`,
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
                Select a running session to enable scenario injection.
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
                description="Start a simulation to see ticks, scenarios and alerts."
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
