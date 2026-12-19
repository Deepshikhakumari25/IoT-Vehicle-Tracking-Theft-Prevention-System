/**
 * Captures real screenshots of the running dashboard for the documentation.
 *
 * Prerequisites: backend + frontend running (e.g. docker compose stack at
 * http://localhost:3080) and an allow-listed browser.
 *
 *   $env:E2E_EMAIL="admin@vtp.io"; $env:E2E_PASSWORD="...";
 *   $env:E2E_CHANNEL="msedge"; node scripts/capture-screenshots.mjs
 */
import { chromium } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";

const baseURL = process.env.E2E_BASE_URL ?? "http://localhost:3080";
const email = process.env.E2E_EMAIL;
const password = process.env.E2E_PASSWORD;
const channel = process.env.E2E_CHANNEL ?? "chromium";

if (!email || !password) {
  console.error("E2E_EMAIL and E2E_PASSWORD are required");
  process.exit(1);
}

const outputDir = path.resolve(process.cwd(), "..", "docs", "screenshots");
fs.mkdirSync(outputDir, { recursive: true });

const browser = await chromium.launch({ channel, headless: true });
const context = await browser.newContext({
  viewport: { width: 1440, height: 900 },
  deviceScaleFactor: 1,
});
const page = await context.newPage();

await page.goto(`${baseURL}/login`);
await page.waitForTimeout(800);
await page.screenshot({ path: path.join(outputDir, "login.png") });

await page.getByLabel("Email").fill(email);
await page.getByLabel("Password").fill(password);
await page.getByRole("button", { name: "Sign in" }).click();
await page.getByRole("heading", { name: "Fleet overview" }).waitFor();

// Start two concurrent simulations so screenshots show live multi-vehicle data.
await page.evaluate(async () => {
  const token = localStorage.getItem("vtp.access_token");
  for (const vehicle of ["VEH-001", "VEH-002"]) {
    await fetch("/api/simulation/start", {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({
        vehicle_id: vehicle,
        route_id: "sf-embarcadero",
        speed_kmh: 40,
        simulation_speed: 5,
      }),
    }).catch(() => undefined);
  }
  // Generate security-control audit entries for the audit log screenshot.
  for (const action of ["lock", "unlock"]) {
    await fetch(`/api/vehicles/VEH-003/control/${action}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ reason: "screenshot demo" }),
    }).catch(() => undefined);
  }
});
await page.waitForTimeout(5000);

const pages = [
  ["overview", "/overview", 1800],
  ["live-map", "/map", 4000],
  ["vehicles", "/vehicles", 1800],
  ["alerts", "/alerts", 1800],
  ["analytics", "/analytics", 2200],
  ["simulation-console", "/simulation", 1800],
  ["trip-replay", "/replay", 4000],
  ["audit-log", "/audit", 1800],
];

for (const [name, route, wait] of pages) {
  await page.goto(`${baseURL}${route}`);
  await page.waitForTimeout(wait);
  await page.screenshot({ path: path.join(outputDir, `${name}.png`) });
  console.log(`captured ${name}.png`);
}

// Stop the simulations started for the screenshots.
await page.evaluate(async () => {
  const token = localStorage.getItem("vtp.access_token");
  await fetch("/api/simulation/stop", {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  }).catch(() => undefined);
});

await browser.close();
console.log(`Screenshots saved to ${outputDir}`);
