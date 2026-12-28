/** Loopback only. Uses the repository E2E account and a seeded focus_local database. */
import { chromium, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir, readFile, writeFile } from "node:fs/promises";
const host = "http://localhost:3010",
  out = "build/v10/routes/";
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
    mask: [p.locator("p").filter({hasText:"Work email"}),p.locator('[data-sidebar="footer"]')],
  });
}
async function check(route, name) {
  const start = Date.now(),
    r = await p.goto(host + route, { waitUntil: "networkidle", timeout: 60000 });
  for(const width of [390,768,1440,1920]){
  await p.setViewportSize({width,height:940});
  await p.waitForTimeout(120);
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
    width,route,
    name,
    status: r.status(),
    path: new URL(p.url()).pathname,
    h,
    overflow,
    invalid,
    a11y,
    elapsedMs: Date.now() - start,
  });
  console.log(name,width,r.status(), h, overflow, invalid, JSON.stringify(a11y));
  await capture(name+"-"+width);
  }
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
  if (process.argv.includes("--reports")) {
    await check("/reports","reports");
  } else {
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
  }
} finally {
  await writeFile(out + (process.argv.includes("--reports")?"reports.json":"merchant.json"), JSON.stringify({ report, errors }, null, 2));
  console.log("errors", errors.slice(0, 6));
  await b.close();
}
expect(
  report.filter(
    (x) => x.status >= 400 || x.overflow > 1 || x.invalid || x.a11y.length || x.path !== x.route.split("?")[0],
  ),
).toEqual([]);
