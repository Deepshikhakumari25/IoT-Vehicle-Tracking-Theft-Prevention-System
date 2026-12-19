import { afterEach, describe, expect, it, vi } from "vitest";
import {
  formatDateTime,
  formatDistance,
  formatNumber,
  humanize,
  securityClasses,
  severityClasses,
  timeAgo,
} from "./format";

afterEach(() => {
  vi.useRealTimers();
});

describe("format helpers", () => {
  it("formats numbers with bounded decimals", () => {
    expect(formatNumber(12.3456, 2)).toBe("12.35");
    expect(formatNumber(null)).toBe("0");
    expect(formatNumber(undefined)).toBe("0");
  });

  it("formats distances in m or km", () => {
    expect(formatDistance(0.45)).toBe("450 m");
    expect(formatDistance(2.5)).toContain("km");
    expect(formatDistance(null)).toBe("0 m");
  });

  it("humanizes enum-like strings", () => {
    expect(humanize("movement_while_locked")).toBe("Movement While Locked");
  });

  it("maps severity and security to colour classes", () => {
    expect(severityClasses("critical")).toContain("rose");
    expect(severityClasses("high")).toContain("orange");
    expect(severityClasses("unknown")).toContain("slate");
    expect(securityClasses("LOCKED")).toContain("brand");
    expect(securityClasses("UNLOCKED")).toContain("slate");
  });

  it("formats timestamps and relative time", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-01-01T12:00:00Z"));
    expect(timeAgo("2025-12-31T12:00:00Z")).toBe("1d ago");
    expect(timeAgo("2026-01-01T11:59:30Z")).toBe("30s ago");
    expect(timeAgo(null)).toBe("never");
    expect(formatDateTime(null)).toBe("Never");
    expect(formatDateTime("2026-01-01T12:00:00Z")).not.toBe("Invalid date");
    expect(formatDateTime("not-a-date")).toBe("Invalid date");
  });
});
