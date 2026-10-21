import { defineConfig, devices } from "@playwright/test";

/** Browser end-to-end tests against a running Nirantar (the demo container in CI: NIRANTAR_E2E_URL). */
export default defineConfig({
  testDir: "./e2e",
  timeout: 45_000,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["html", { open: "never", outputFolder: "playwright-report" }]] : "list",
  use: {
    baseURL: process.env.NIRANTAR_E2E_URL ?? "http://localhost:17860",
    trace: "retain-on-failure",
  },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"] } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
});
