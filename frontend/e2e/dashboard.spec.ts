import { expect, test } from "@playwright/test";

// Credentials are supplied through the environment (never committed):
//   E2E_EMAIL=... E2E_PASSWORD=... npx playwright test
const email = process.env.E2E_EMAIL;
const password = process.env.E2E_PASSWORD;

test.describe("FleetGuard dashboard", () => {
  test.skip(!email || !password, "E2E_EMAIL / E2E_PASSWORD are not configured");

  test("admin logs in and navigates the core pages", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByRole("heading", { name: "Sign in to FleetGuard" })).toBeVisible();

    await page.getByLabel("Email").fill(email!);
    await page.getByLabel("Password").fill(password!);
    await page.getByRole("button", { name: "Sign in" }).click();

    await expect(page.getByRole("heading", { name: "Fleet overview" })).toBeVisible();

    await page.getByRole("link", { name: "Live Map" }).click();
    await expect(page.getByRole("heading", { name: "Live map", level: 1 })).toBeVisible();
    await expect(page.locator(".leaflet-container")).toBeVisible();
    await expect(page.getByRole("heading", { name: /^Geofences/ })).toBeVisible();

    await page.getByRole("link", { name: "Simulation" }).click();
    await expect(page.getByRole("heading", { name: "Simulation console" })).toBeVisible();
    await expect(page.getByRole("button", { name: /Start/ })).toBeVisible();

    await page.getByRole("link", { name: "Trip Replay" }).click();
    await expect(page.getByRole("heading", { name: "Trip replay", level: 1 })).toBeVisible();

    await page.getByRole("link", { name: "Audit Log" }).click();
    await expect(page.getByRole("heading", { name: "Audit log", level: 1 })).toBeVisible();
    await expect(page.getByText("auth.login").first()).toBeVisible();
  });

  test("invalid credentials show an error", async ({ page }) => {
    await page.goto("/login");
    await page.getByLabel("Email").fill("nobody@vtp.io");
    await page.getByLabel("Password").fill("wrong-password");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByText(/Incorrect email or password/i)).toBeVisible();
  });
});
