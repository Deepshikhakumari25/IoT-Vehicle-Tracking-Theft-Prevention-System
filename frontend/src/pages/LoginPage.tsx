import { useState } from "react";
import type { FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { ShieldIcon } from "../components/icons";
import { buttonPrimary, ErrorBanner, inputClass } from "../components/ui";
import { useAuth } from "../context/AuthContext";
import { ApiError } from "../lib/api";

export default function LoginPage() {
  const { user, login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (user) return <Navigate to="/overview" replace />;

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Unable to sign in");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid min-h-screen bg-ink-950 lg:grid-cols-[1.1fr_1fr]">
      <section className="hidden flex-col justify-between border-r border-ink-600/50 bg-[radial-gradient(circle_at_20%_20%,rgba(20,200,166,0.14),transparent_45%),radial-gradient(circle_at_80%_80%,rgba(56,225,192,0.07),transparent_40%)] p-12 lg:flex">
        <div className="flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-500/15 text-brand-400 ring-1 ring-brand-500/40">
            <ShieldIcon className="h-6 w-6" />
          </span>
          <div>
            <p className="text-base font-bold tracking-wide text-slate-100">FleetGuard</p>
            <p className="text-[10px] uppercase tracking-[0.2em] text-slate-500">
              IoT vehicle security
            </p>
          </div>
        </div>

        <div className="max-w-lg">
          <h1 className="text-4xl font-semibold leading-tight tracking-tight text-slate-100">
            Track every vehicle.
            <br />
            Catch every anomaly.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-slate-400">
            A fully simulated IoT platform: virtual ESP32 vehicles stream GPS telemetry over
            MQTT, geofencing runs on real Haversine distances and theft rules watch for movement
            while locked, ignition tampering, GPS loss and network reconnects.
          </p>
          <ul className="mt-8 grid gap-3 text-xs text-slate-400">
            {[
              "Live OpenStreetMap tracking with route history",
              "Severity-based alerts with cooldown and hysteresis",
              "Simulated LOCK / UNLOCK - never a real immobilizer",
              "Deterministic simulation scenarios for reproducible demos",
            ].map((item) => (
              <li key={item} className="flex items-center gap-2.5">
                <span className="h-1.5 w-1.5 rounded-full bg-brand-400" />
                {item}
              </li>
            ))}
          </ul>
        </div>

        <p className="text-[10px] uppercase tracking-[0.18em] text-slate-600">
          Simulation environment · no physical hardware required
        </p>
      </section>

      <section className="flex items-center justify-center px-5 py-12">
        <div className="w-full max-w-sm">
          <div className="mb-8 flex items-center gap-3 lg:hidden">
            <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-500/15 text-brand-400 ring-1 ring-brand-500/40">
              <ShieldIcon className="h-5 w-5" />
            </span>
            <p className="text-base font-bold tracking-wide text-slate-100">FleetGuard</p>
          </div>

          <h2 className="text-2xl font-semibold tracking-tight text-slate-100">
            Sign in to FleetGuard
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Use the credentials configured for your local environment.
          </p>

          <form onSubmit={onSubmit} className="mt-7 space-y-4">
            <div>
              <label htmlFor="email" className="mb-1.5 block text-xs font-medium text-slate-400">
                Email
              </label>
              <input
                id="email"
                type="email"
                autoComplete="username"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className={inputClass}
                placeholder="admin@vtp.io"
              />
            </div>
            <div>
              <label htmlFor="password" className="mb-1.5 block text-xs font-medium text-slate-400">
                Password
              </label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                required
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className={inputClass}
                placeholder="••••••••••"
              />
            </div>

            <ErrorBanner message={error} />

            <button type="submit" disabled={submitting} className={`${buttonPrimary} w-full`}>
              {submitting ? "Signing in…" : "Sign in"}
            </button>
          </form>

          <p className="mt-6 text-[11px] leading-relaxed text-slate-600">
            All vehicle actions in this system are simulated. There is no connection to a real
            ignition, immobilizer or vehicle.
          </p>
        </div>
      </section>
    </div>
  );
}
