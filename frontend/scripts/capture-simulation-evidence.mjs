/**
 * Captures raw UI evidence for social-assets/simulation/ from the real running stack.
 * Final labelled images are composed by scripts/build_social_assets.py.
 *
 *   $env:E2E_EMAIL=...; $env:E2E_PASSWORD=...; $env:E2E_CHANNEL=msedge
 *   node scripts/capture-simulation-evidence.mjs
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

const rawDir = path.resolve(process.cwd(), "..", "social-assets", "simulation", "raw");
fs.mkdirSync(rawDir, { recursive: true });

const browser = await chromium.launch({ channel, headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();
page.setDefaultNavigationTimeout(60_000);

async function api(pathname, options = {}) {
  return page.evaluate(
    async ({ pathname, options }) => {
      const token = localStorage.getItem("vtp.access_token");
      const response = await fetch(`/api${pathname}`, {
        ...options,
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
          ...(options.headers ?? {}),
        },
      });
      return response.status;
    },
    { pathname, options },
  );
}

async function shot(name, target) {
  await (target ?? page).screenshot({ path: path.join(rawDir, `${name}.png`) });
  console.log(`raw ${name}.png`);
}

async function card(text) {
  const locator = page.locator("section").filter({ hasText: text }).first();
  await locator.waitFor({ state: "visible" });
  return locator;
}

try {
  await page.goto(`${baseURL}/login`, { waitUntil: "domcontentloaded" });
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("heading", { name: "Fleet overview" }).waitFor();

  // Three concurrent virtual vehicles, each on a different real route.
  const routes = {
    "VEH-001": "sf-embarcadero",
    "VEH-002": "sf-golden-gate",
    "VEH-003": "sf-mission",
  };
  for (const [vehicle, route] of Object.entries(routes)) {
    await api("/simulation/start", {
      method: "POST",
      body: JSON.stringify({
        vehicle_id: vehicle,
        route_id: route,
        speed_kmh: 45,
        simulation_speed: 5,
      }),
    });
  }
  await page.waitForTimeout(7000);

  // 02 - live GPS coordinates on the map + control panel.
  await page.goto(`${baseURL}/map`);
  await page.waitForTimeout(4000);
  await shot("02-live-gps");

  // 03 - three concurrent sessions.
  await page.goto(`${baseURL}/simulation`);
  await page.waitForTimeout(2500);
  await shot("03-multi-vehicle");

  // 05 - geofence violation alert (vehicle has left the 200 m fence).
  await page.goto(`${baseURL}/alerts`);
  await page.waitForTimeout(1500);
  await page.locator("select").nth(2).selectOption("VEH-001");
  await page.waitForTimeout(1500);
  await shot("05-geofence");

  // 07 - simulated LOCK then UNLOCK of the moving vehicle.
  await api("/vehicles/VEH-001/control/lock", {
    method: "POST",
    body: JSON.stringify({ reason: "simulation evidence" }),
  });
  await page.goto(`${baseURL}/map`);
  await page.waitForTimeout(3000);
  await shot("07-lock", await card("Vehicle control"));
  await api("/vehicles/VEH-001/control/unlock", {
    method: "POST",
    body: JSON.stringify({ reason: "simulation evidence" }),
  });
  await page.waitForTimeout(2500);
  await shot("07-unlock", await card("Vehicle control"));

  // 06 - theft scenario: unauthorized movement + ignition tamper.
  await api("/simulation/scenario", {
    method: "POST",
    body: JSON.stringify({ scenario: "theft", vehicle_id: "VEH-001" }),
  });
  await page.waitForTimeout(4500);
  await page.goto(`${baseURL}/alerts`);
  await page.waitForTimeout(1500);
  await page.locator("select").nth(2).selectOption("VEH-001");
  await page.waitForTimeout(1500);
  await shot("06-theft");

  // 08 - GPS disconnection and recovery on VEH-002.
  await api("/simulation/scenario", {
    method: "POST",
    body: JSON.stringify({ scenario: "gps_loss", vehicle_id: "VEH-002", duration_ticks: 25 }),
  });
  await page.goto(`${baseURL}/simulation`);
  await page.waitForTimeout(1500);
  await page.locator("tbody tr").filter({ hasText: "VEH-002" }).first().click();
  // The sticky header would overlap a tall element screenshot; make it static.
  await page.addStyleTag({ content: "header{position:static !important;}" });
  await page.waitForTimeout(4000);
  await shot("08-gps-lost", await card("Start a simulation"));
  await api("/simulation/scenario", {
    method: "POST",
    body: JSON.stringify({ scenario: "gps_restore", vehicle_id: "VEH-002" }),
  });
  await page.waitForTimeout(2500);
  await shot("08-gps-restored", await card("Start a simulation"));
} finally {
  await api("/simulation/stop", { method: "POST" }).catch(() => undefined);
  await browser.close();
}
