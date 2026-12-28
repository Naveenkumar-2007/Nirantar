/** Loopback only. Uses the repository E2E account and a seeded focus_local database. */
import { chromium, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir, readFile, writeFile } from "node:fs/promises";
const host = "http://localhost:3010",
  out = "build/review/";
await mkdir(out, { recursive: true });
const config = Object.fromEntries(
  (await readFile("../../.env", "utf8"))
    .split(/\r?\n/)
    .filter((s) => /^NIRANTAR_E2E_USER(_PASSWORD)?=/.test(s))
    .map((s) => [s.slice(0, s.indexOf("=")), s.slice(s.indexOf("=") + 1)]),
);
const b = await chromium.launch(),
  ctx = await b.newContext({ viewport: { width: 1440, height: 960 } }),
  p = await ctx.newPage();
p.setDefaultTimeout(20000);
const errors = [],
  report = [];
p.on("pageerror", (e) => errors.push(e.message.slice(0, 120)));
p.on("console", (m) => {
  if (m.type() === "error") errors.push(m.text().slice(0, 120));
});
await p.route("**/*", (r) =>
  ["http://127.0.0.1:3459", host, "http://localhost:18180"].includes(new URL(r.request().url()).origin)
    ? r.continue()
    : r.abort(),
);
async function capture(name) {
  await p.evaluate(() => document.fonts.ready);
  await p.screenshot({
    path: out + name + ".jpg",
    fullPage: true,
    quality: 90,
    maskColor: "#dde9da",
    mask: [p.locator('[data-sidebar="footer"]')],
  });
}
async function check(route, name) {
  const start = Date.now(),
    r = await p.goto(host + route, { waitUntil: "networkidle", timeout: 60000 });
  const h = await p
    .locator("h1")
    .first()
    .textContent({ timeout: 4000 })
    .catch(() => null);
  const overflow = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  const invalid = await p.getByText(/something went wrong|couldn.t load|server error|application error/i).count();
  const a11y = ["overview", "recovery", "services", "login", "reports", "onboarding"].includes(name)
    ? (await new AxeBuilder({ page: p }).withTags(["wcag2a", "wcag2aa"]).analyze()).violations
        .filter((v) => ["serious", "critical"].includes(v.impact))
        .map((v) => [v.id, v.nodes[0].target])
    : [];
  report.push({
    route,
    name,
    status: r.status(),
    path: new URL(p.url()).pathname,
    h,
    overflow,
    invalid,
    a11y,
    elapsedMs: Date.now() - start,
  });
  console.log(name, r.status(), h, overflow, invalid, JSON.stringify(a11y));
  await capture(name);
}
try {
  await check("/login", "login");
  await p.goto("http://127.0.0.1:3459/auth/login?returnTo=%2F");
  await p.locator("#username").waitFor();
  expect(new URL(p.url()).origin).toBe("http://localhost:18180");
  await p.fill("#username", config.NIRANTAR_E2E_USER);
  await p.fill("#password", config.NIRANTAR_E2E_USER_PASSWORD);
  await p.click("#kc-login");
  await p.waitForURL(host + "/**", { timeout: 30000 });
  await p.waitForLoadState("networkidle");
  console.log("login", new URL(p.url()).pathname);
  if (new URL(p.url()).pathname === "/choose-business") await p.getByText("Chai Club (demo)").first().click();
  await expect(p.getByText(/Demo · synthetic data/)).toBeVisible({ timeout: 30000 });
  await p.goto(host + "/recovery", { waitUntil: "networkidle" });
  await p.getByRole("button", { name: "Select stalled" }).click();
  await p.getByRole("button", { name: "Preview batch" }).click();
  await expect(p.getByRole("dialog")).toBeVisible();
  await capture("batch-preview");
  await p.keyboard.press("Escape");
  const routes = [
    "",
    "recovery",
    "services",
    "customers",
    "conversations",
    "debits",
    "receivables",
    "settlements",
    "reports",
    "automations",
    "approvals",
    "audit",
    "setup",
    "settings/team",
    "settings",
    "assistant",
    "payment-health",
    "checkout-recovery",
    "retention",
    "onboarding?new=1",
    "services?start=1",
    "choose-business",
  ];
  for (const route of routes)
    await check(
      "/" + route,
      route === "onboarding?new=1" ? "onboarding" : route.replace(/[/?=]/g, "-") || "overview",
    );
  for (const service of [
    "subscriptions",
    "payments",
    "checkout",
    "invoices",
    "mandates",
    "health",
    "retention",
    "reconciliation",
  ]) {
    await check("/services/" + service, "service-" + service);
    await check("/welcome/" + service, "public-" + service);
  }
  for (const sector of ["commerce", "saas", "memberships", "b2b", "education"])
    await check("/welcome/solutions/" + sector, "industry-" + sector);
  await p.goto(host + "/services?start=1", { waitUntil: "networkidle" });
  await p.getByRole("checkbox", { name: "Subscription recovery", exact: true }).check();
  await p.getByRole("button", { name: "Continue", exact: true }).click();
  await p.reload({ waitUntil: "networkidle" });
  await expect(p.getByRole("heading", { name: "Connect infrastructure" })).toBeVisible();
  await p.goto(host + "/onboarding?new=1");
  await p.getByRole("button", { name: "Create business" }).click();
  expect(await p.locator("input[name=name]").evaluate((el) => el.validity.valueMissing)).toBe(true);
  for (const width of [1024, 390, 360]) {
    await p.setViewportSize({ width, height: 880 });
    for (const r of ["", "recovery", "reports", "services", "receivables"])
      await check("/" + r, (r || "overview") + "-" + width);
  }
  if (process.argv.includes("--exercise-worker")) {
    expect((await (await ctx.request.get("http://127.0.0.1:18086/version")).json()).demo).toBe(true);
    await p.setViewportSize({ width: 1440, height: 960 });
    await p.goto(host + "/recovery", { waitUntil: "networkidle" });
    await expect(p.getByText(/Demo · synthetic data/)).toBeVisible();
    await p
      .getByRole("checkbox", { name: /^select /i })
      .first()
      .check();
    await p.getByRole("button", { name: "Preview batch" }).click();
    const launch = p.getByRole("button", { name: "Launch batch" });
    await launch.waitFor();
    if (!(await launch.isEnabled())) {
      await p.getByRole("button", { name: "Cancel" }).click();
      await p.getByRole("button", { name: "Clear", exact: true }).click();
      await p
        .getByRole("checkbox", { name: /^select /i })
        .nth(1)
        .check();
      await p.getByRole("button", { name: "Preview batch" }).click();
    }
    await p.getByLabel("Batch name").fill("Synthetic reminder review");
    await launch.click();
    await p.waitForURL(/recovery\/batches\/rb_/);
    await p.waitForTimeout(2500);
    await p.reload({ waitUntil: "networkidle" });
    await expect(p.getByText(/audit chain intact/)).toBeVisible();
    await capture("batch-result");
    p.once("dialog", (dialog) => dialog.accept());
    await p.getByRole("button", { name: "Stop batch" }).click();
    await expect(p.getByRole("button", { name: "Stop batch" })).toHaveCount(0);
    console.log("sandbox batch started, audit verified and stop confirmed");
  }
  const admin = await ctx.request.get(host + "/platform");
  console.log("operator denial", admin.status());
  expect(admin.status()).toBe(404);
  expect(await admin.text()).not.toContain("Chai Club (demo)");
  expect(errors).toEqual([]);
} finally {
  await writeFile(out + "merchant.json", JSON.stringify({ report, errors }, null, 2));
  console.log("errors", errors.slice(0, 6));
  await b.close();
}
expect(
  report.filter(
    (x) => x.status >= 400 || x.overflow > 1 || x.invalid || x.a11y.length || x.path !== x.route.split("?")[0],
  ),
).toEqual([]);
