import { useCallback, useEffect, useMemo, useState } from "react";
import type { ReactElement } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import type { Notification } from "../types";
import { api } from "../lib/api";
import { severityClasses, timeAgo } from "../lib/format";
import { useAuth } from "../context/AuthContext";
import { useLive, useLiveEvent } from "../context/LiveContext";
import {
  BellIcon,
  CarIcon,
  ChartIcon,
  ClipboardIcon,
  CloseIcon,
  GridIcon,
  HistoryIcon,
  LogoutIcon,
  MapIcon,
  MenuIcon,
  PlayIcon,
  ShieldIcon,
} from "./icons";

interface NavItem {
  to: string;
  label: string;
  icon: (props: { className?: string }) => ReactElement;
  adminOnly?: boolean;
}

const NAV: NavItem[] = [
  { to: "/overview", label: "Overview", icon: GridIcon },
  { to: "/map", label: "Live Map", icon: MapIcon },
  { to: "/vehicles", label: "Vehicles", icon: CarIcon },
  { to: "/alerts", label: "Alerts", icon: BellIcon },
  { to: "/analytics", label: "Analytics", icon: ChartIcon },
  { to: "/simulation", label: "Simulation", icon: PlayIcon },
  { to: "/replay", label: "Trip Replay", icon: HistoryIcon },
  { to: "/audit", label: "Audit Log", icon: ClipboardIcon, adminOnly: true },
];

function NavItems({ onNavigate }: { onNavigate?: () => void }) {
  const { user } = useAuth();
  const items = NAV.filter((item) => !item.adminOnly || user?.role === "admin");
  return (
    <nav className="flex flex-1 flex-col gap-1 px-3">
      {items.map(({ to, label, icon: Icon }) => (
        <NavLink
          key={to}
          to={to}
          onClick={onNavigate}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
              isActive
                ? "bg-brand-500/12 text-brand-400 shadow-[inset_2px_0_0_0_var(--color-brand-500)]"
                : "text-slate-400 hover:bg-ink-800 hover:text-slate-200"
            }`
          }
        >
          <Icon className="h-[18px] w-[18px]" />
          {label}
        </NavLink>
      ))}
    </nav>
  );
}

function Brand() {
  return (
    <div className="flex items-center gap-3 px-5 py-6">
      <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-500/15 text-brand-400 ring-1 ring-brand-500/40">
        <ShieldIcon className="h-6 w-6" />
      </span>
      <div>
        <p className="text-sm font-bold tracking-wide text-slate-100">FleetGuard</p>
        <p className="text-[10px] uppercase tracking-[0.18em] text-slate-500">
          Vehicle security
        </p>
      </div>
    </div>
  );
}

function UserFooter() {
  const { user, logout } = useAuth();
  if (!user) return null;
  return (
    <div className="border-t border-ink-600/60 p-4">
      <div className="mb-3 flex items-center gap-3">
        <span className="flex h-9 w-9 items-center justify-center rounded-full bg-ink-700 text-sm font-bold text-brand-400">
          {user.full_name.slice(0, 1).toUpperCase()}
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-slate-200">{user.full_name}</p>
          <p className="truncate text-[11px] uppercase tracking-wide text-slate-500">
            {user.role} · {user.email}
          </p>
        </div>
      </div>
      <button
        onClick={logout}
        className="flex w-full items-center justify-center gap-2 rounded-lg border border-ink-600 px-3 py-2 text-xs font-medium text-slate-400 transition hover:border-rose-500/50 hover:text-rose-300"
      >
        <LogoutIcon className="h-4 w-4" />
        Sign out
      </button>
    </div>
  );
}

function NotificationBell() {
  const [open, setOpen] = useState(false);
  const [notifications, setNotifications] = useState<Notification[]>([]);

  const load = useCallback(() => {
    api
      .notifications({ limit: 20 })
      .then(setNotifications)
      .catch(() => setNotifications([]));
  }, []);

  useEffect(load, [load]);
  useLiveEvent((event) => {
    if (event.event === "alert") load();
  });

  const unread = notifications.filter((item) => !item.is_read).length;

  const markRead = async (id: number) => {
    await api.readNotification(id);
    setNotifications((current) =>
      current.map((item) => (item.id === id ? { ...item, is_read: true } : item)),
    );
  };

  return (
    <div className="relative">
      <button
        onClick={() => setOpen((value) => !value)}
        className="relative rounded-lg border border-ink-600 bg-ink-900 p-2 text-slate-400 transition hover:text-slate-200"
        aria-label="Notifications"
      >
        <BellIcon className="h-5 w-5" />
        {unread > 0 && (
          <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white">
            {unread}
          </span>
        )}
      </button>
      {open && (
        <div className="fade-up absolute right-0 z-50 mt-2 w-80 overflow-hidden rounded-xl border border-ink-600 bg-ink-900 shadow-2xl shadow-black/50">
          <div className="flex items-center justify-between border-b border-ink-600/60 px-4 py-2.5">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              Notifications
            </p>
            {unread > 0 && (
              <button
                className="text-[11px] font-medium text-brand-400 hover:underline"
                onClick={async () => {
                  await api.readAllNotifications();
                  load();
                }}
              >
                Mark all read
              </button>
            )}
          </div>
          <div className="max-h-80 overflow-y-auto">
            {notifications.length === 0 && (
              <p className="px-4 py-6 text-center text-xs text-slate-500">No notifications</p>
            )}
            {notifications.map((item) => (
              <button
                key={item.id}
                onClick={() => !item.is_read && markRead(item.id)}
                className={`block w-full border-b border-ink-600/40 px-4 py-3 text-left transition hover:bg-ink-800/70 ${
                  item.is_read ? "opacity-60" : ""
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-200">{item.title}</span>
                  <span
                    className={`rounded-full border px-1.5 py-0.5 text-[9px] font-bold uppercase ${severityClasses(item.severity)}`}
                  >
                    {item.severity}
                  </span>
                </div>
                <p className="mt-1 line-clamp-2 text-[11px] text-slate-400">{item.message}</p>
                <p className="mt-1 text-[10px] text-slate-600">{timeAgo(item.created_at)}</p>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default function Layout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const { connected } = useLive();
  const pageTitle = useMemo(
    () => NAV.find((item) => location.pathname.startsWith(item.to))?.label ?? "Dashboard",
    [location.pathname],
  );

  return (
    <div className="flex min-h-screen bg-ink-950">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-ink-600/60 bg-ink-900/60 lg:flex">
        <Brand />
        <NavItems />
        <div className="px-4 pb-3">
          <div className="rounded-xl border border-amber-500/25 bg-amber-500/5 px-3 py-2 text-[10px] leading-relaxed text-amber-200/70">
            Simulation environment. No real vehicle or immobilizer is connected.
          </div>
        </div>
        <UserFooter />
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="absolute inset-0 bg-black/60"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative flex w-72 flex-col bg-ink-900 shadow-2xl">
            <div className="flex items-center justify-between pr-3">
              <Brand />
              <button onClick={() => setMobileOpen(false)} className="text-slate-400">
                <CloseIcon />
              </button>
            </div>
            <NavItems onNavigate={() => setMobileOpen(false)} />
            <UserFooter />
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-40 flex items-center justify-between gap-3 border-b border-ink-600/60 bg-ink-950/85 px-4 py-3 backdrop-blur lg:px-8">
          <div className="flex items-center gap-3">
            <button
              className="rounded-lg border border-ink-600 p-2 text-slate-400 lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <MenuIcon />
            </button>
            <div>
              <p className="text-[10px] uppercase tracking-[0.2em] text-slate-600">Dashboard</p>
              <h2 className="text-base font-semibold text-slate-200">{pageTitle}</h2>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <span className="hidden items-center gap-2 rounded-full border border-ink-600 px-3 py-1.5 text-[11px] font-medium text-slate-400 sm:flex">
              <span
                className={`h-1.5 w-1.5 rounded-full ${connected ? "live-dot bg-brand-400" : "bg-rose-400"}`}
              />
              {connected ? "Live feed" : "Feed offline"}
            </span>
            <NotificationBell />
          </div>
        </header>

        <main className="flex-1 px-4 py-6 lg:px-8">
          <Outlet />
        </main>

        <footer className="border-t border-ink-600/40 px-4 py-3 text-[10px] text-slate-600 lg:px-8">
          FleetGuard · IoT Vehicle Tracking &amp; Theft Prevention System · simulated vehicles only
        </footer>
      </div>
    </div>
  );
}
