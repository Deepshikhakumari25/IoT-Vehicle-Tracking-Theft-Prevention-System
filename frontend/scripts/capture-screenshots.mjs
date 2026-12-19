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

async function capture(name, target) {
  const locator = target ?? page;
  await locator.screenshot({ path: path.join(outputDir, `${name}.png`) });
  console.log(`captured ${name}.png`);
}

async function cardWithText(text) {
  const card = page.locator("section").filter({ hasText: text }).first();
  await card.waitFor({ state: "visible" });
  return card;
}

try {
  await page.goto(`${baseURL}/login`, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(800);
  await capture("login");

  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("heading", { name: "Fleet overview" }).waitFor();

  // Two concurrent simulations so the screenshots show multi-vehicle data.
  for (const vehicle of ["VEH-001", "VEH-002"]) {
    await api("/simulation/start", {
      method: "POST",
      body: JSON.stringify({
        vehicle_id: vehicle,
        route_id: "sf-embarcadero",
        speed_kmh: 45,
        simulation_speed: 5,
      }),
    });
  }
  // Security control + audit evidence (VEH-003 is not simulated).
  for (const action of ["lock", "unlock"]) {
    await api(`/vehicles/VEH-003/control/${action}`, {
      method: "POST",
      body: JSON.stringify({ reason: "screenshot demo" }),
    });
  }
  // Lock the moving simulated vehicle -> unauthorized movement + tamper alerts.
  await api("/vehicles/VEH-001/control/lock", {
    method: "POST",
    body: JSON.stringify({ reason: "screenshot demo" }),
  });
  await page.waitForTimeout(6000);

  await page.goto(`${baseURL}/overview`);
  await page.waitForTimeout(1800);
  await capture("overview");

  await page.goto(`${baseURL}/map`);
  await page.waitForTimeout(4000);
  await capture("live-map");
  await capture("security-center", await cardWithText("Vehicle control"));
  await capture("geofence-management", await cardWithText("Geofences ·"));
  await capture("route-history", await cardWithText("Route history ·"));

  await page.goto(`${baseURL}/vehicles`);
  await page.waitForTimeout(1800);
  await capture("vehicles");

  // Theft scenario: movement while locked + ignition tamper + geofence exit.
  await api("/simulation/scenario", {
    method: "POST",
    body: JSON.stringify({ scenario: "theft", vehicle_id: "VEH-001" }),
  });
  await page.waitForTimeout(4000);

  await page.goto(`${baseURL}/alerts`);
  await page.waitForTimeout(1500);
  await page.locator("select").nth(2).selectOption("VEH-001");
  await page.waitForTimeout(1200);
  await capture("alerts");
  await capture("theft-detection-alert");

  // GPS loss on the second simulated vehicle.
  await api("/simulation/scenario", {
    method: "POST",
    body: JSON.stringify({ scenario: "gps_loss", vehicle_id: "VEH-002", duration_ticks: 20 }),
  });
  await page.goto(`${baseURL}/simulation`);
  await page.waitForTimeout(1500);
  const row = page.locator("tbody tr").filter({ hasText: "VEH-002" }).first();
  await row.click();
  await page.waitForTimeout(3500);
  await capture("simulation-console");
  await capture("gps-disconnection");

  await page.goto(`${baseURL}/analytics`);
  await page.waitForTimeout(2200);
  await capture("analytics");

  await page.goto(`${baseURL}/replay`);
  await page.waitForTimeout(4000);
  await capture("trip-replay");

  await page.goto(`${baseURL}/audit`);
  await page.waitForTimeout(1800);
  await capture("audit-log");

  // Mobile responsive layout, reusing the authenticated browser state.
  const storageState = await context.storageState();
  const mobileContext = await browser.newContext({
    viewport: { width: 390, height: 844 },
    deviceScaleFactor: 1,
    storageState,
  });
  const mobilePage = await mobileContext.newPage();
  await mobilePage.goto(`${baseURL}/overview`);
  await mobilePage.getByRole("heading", { name: "Fleet overview" }).waitFor();
  await mobilePage.waitForTimeout(1500);
  await mobilePage.screenshot({
    path: path.join(outputDir, "mobile-responsive.png"),
  });
  console.log("captured mobile-responsive.png");
  await mobileContext.close();
} finally {
  await api("/simulation/stop", { method: "POST" }).catch(() => undefined);
  await browser.close();
}

console.log(`Screenshots saved to ${outputDir}`);
