const TOKEN_KEY = "vtp.access_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  localStorage.removeItem(TOKEN_KEY);
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "Never";
  const normalized = /Z$|[+-]\d{2}:\d{2}$/.test(value) ? value : `${value}Z`;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return "Invalid date";
  return new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium",
    timeStyle: "medium",
  }).format(date);
}

export function timeAgo(value: string | null | undefined): string {
  if (!value) return "never";
  const normalized = /Z$|[+-]\d{2}:\d{2}$/.test(value) ? value : `${value}Z`;
  const seconds = Math.max(0, (Date.now() - new Date(normalized).getTime()) / 1000);
  if (seconds < 10) return "just now";
  if (seconds < 60) return `${Math.floor(seconds)}s ago`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
}

export function formatNumber(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "0";
  return new Intl.NumberFormat(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: digits,
  }).format(value);
}

export function severityClasses(severity: string): string {
  switch (severity) {
    case "critical":
      return "bg-rose-500/15 text-rose-300 border-rose-500/40";
    case "high":
      return "bg-orange-500/15 text-orange-300 border-orange-500/40";
    case "medium":
      return "bg-amber-500/15 text-amber-300 border-amber-500/40";
    case "low":
      return "bg-sky-500/15 text-sky-300 border-sky-500/40";
    default:
      return "bg-slate-500/15 text-slate-300 border-slate-500/40";
  }
}

export function securityClasses(status: string): string {
  return status === "LOCKED"
    ? "bg-brand-500/15 text-brand-400 border-brand-500/40"
    : "bg-slate-500/15 text-slate-300 border-slate-500/40";
}

export function humanize(value: string): string {
  return value
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

export function formatDistance(km: number | null | undefined): string {
  if (km === null || km === undefined) return "0 m";
  return km >= 1 ? `${formatNumber(km, 2)} km` : `${formatNumber(km * 1000, 0)} m`;
}
