// Run after next build. No credentials, provider connections or persistent test records.
import { chromium, expect } from "@playwright/test";
import { spawn } from "node:child_process";
import { createServer } from "node:http";
import { once } from "node:events";
import AxeBuilder from "@axe-core/playwright";
const cohort = {
  failures: 2,
  principal_minor: 200000,
  evaluated: 1,
  evaluated_minor: 100000,
  recovered: 1,
  recovered_minor: 100000,
};
const cases = Array.from({ length: 24 }, (_, i) => ({
  item_id: "failed_debit:d" + i,
  subject_id: "d" + i,
  kind: "failed_debit",
  customer_id: "c" + i,
  display_name: "Sample " + i,
  amount_minor: (i + 1) * 10000,
  reason: "Declined",
  state: i ? "stalled" : "blocked",
  action: i ? "payment_link_whatsapp" : null,
  expected_minor: null,
  probability: null,
  due: "2026-12-01",
  why: "Review permission",
}));
const fixtures = {
  "/v1/automation": { paused: true, reason: "Test" },
  "/v1/onboarding": { steps: [{ key: "payments", status: "done" }] },
  "/v1/recovery/queue": { items: cases, history: { failed_debits: 24, overall_recovery_rate: null } },
  "/v1/recovery/batches": { items: [] },
  "/v1/recovery/failure-report": {
    source: "test_or_mixed",
    totals: cohort,
    by_first_error: { DECLINED: cohort },
    generated_at: "2026-12-01T00:00:00Z",
    rate: 1,
    outcome_days: 14,
    awaiting_window: 1,
  },
  "/v1/invoices": { ageing: { buckets: {}, collected_30d_minor: 0, outstanding_minor: 12500 } },
  "/v1/checkout-recovery": {
    funnel: { checkouts: 2, dropped_off: 1, contacted: 0, verified_minor: 0, open_minor: 10000 },
  },
  "/v1/payment-health": { incidents: [], open: 0 },
  "/v1/retention/overview": { subscriptions: null, at_risk: null },
  "/v1/finance/settlements/bank-review": { items: [] },
};
const requests = [];
const api = createServer((req, res) => {
  const path = req.url.split("?")[0];
  requests.push(req.method + " " + path);
  res.writeHead(fixtures[path] && req.method === "GET" ? 200 : 404, { "content-type": "application/json" });
  res.end(JSON.stringify(fixtures[path] ?? {}));
});
api.listen(0, "127.0.0.1");
await once(api, "listening");
const url = "http://127.0.0.1:3457";
const web = spawn(
  process.execPath,
  ["node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", "3457"],
  {
    stdio: "inherit",
    env: {
      ...process.env,
      NIRANTAR_DEMO: "1",
      NIRANTAR_API_URL: "http://127.0.0.1:" + api.address().port,
      NIRANTAR_OIDC_ISSUER: "",
      NIRANTAR_PLATFORM_KEY: "",
      NIRANTAR_APPROVER_KEY: "",
      NIRANTAR_API_KEY: "fixture",
    },
  },
);
let browser;
try {
  browser = await chromium.launch();
  await expect
    .poll(
      async () =>
        fetch(url + "/welcome")
          .then((r) => r.status)
          .catch(() => 0),
      { timeout: 20000 },
    )
    .toBe(200);
  const errors = [];
  for (const width of [1440, 390]) {
    const context = await browser.newContext({ viewport: { width, height: 920 }, reducedMotion: "reduce" });
    const page = await context.newPage();
    page.setDefaultTimeout(20000);
    page.on("pageerror", (e) => errors.push(e.message));
    async function visit(path) {
      const response = await page.goto(url + path);
      expect(response.ok(), path).toBeTruthy();
      await expect(page.locator("h1").first()).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth), path).toBeLessThanOrEqual(width + 1);
    }

    const before = requests.length;
    await visit("/welcome");
    const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    expect(
      axe.violations
        .filter((x) => ["critical", "serious"].includes(x.impact))
        .map((x) => [x.id, x.nodes[0].target]),
    ).toEqual([]);
    await page.getByRole("button", { name: /Capture confirmed/ }).click();
    await expect(page.getByText(/₹2,499 matched to invoice/)).toBeVisible();
    await page.getByRole("button", { name: "Simulate opt-out" }).click();
    await expect(page.getByText(/STOP · Opt-out recorded/)).toBeVisible();
    await page.locator("#journey").evaluate((el) => el.scrollIntoView());
    await page.getByRole("button", { name: "Diagnosis", exact: true }).click();
    await expect(page.locator("#journey")).toContainText("Wait for the provider.");
    await page.getByLabel("Case condition").selectOption("opted-out");
    await expect(page.getByText(/Contact refused/)).toBeVisible();
    if (width < 600) await page.getByLabel("Navigation", { exact: true }).click();
    await page.getByRole("button", { name: "Products" }).click();
    await page.getByRole("navigation").getByText("Subscription recovery").click();
    await page.waitForURL("**/welcome/subscriptions");
    for (const slug of [
      "fitness",
      "coaching",
      "memberships",
      "saas",
      "subscriptions",
      "commerce",
      "education",
      "b2b",
      "agencies",
      "online",
    ])
      await visit("/welcome/solutions/" + slug);
    for (const slug of [
      "subscriptions",
      "payments",
      "mandates",
      "invoices",
      "checkout",
      "reconciliation",
      "retention",
      "health",
      "product",
      "solutions",
      "contact",
      "pricing",
      "docs",
      "integrations",
      "security",
    ])
      await visit("/welcome/" + slug);
    await visit("/welcome/api");
    await visit("/demo");
    await expect(page.getByText("WAIT", { exact: true })).toBeVisible();
    await expect(page.getByText("Approve simulation")).toHaveCount(0);
    await page.getByText("Advance past retry window").click();
    await page.getByLabel("Customer and payment checks").selectOption("opted-out");
    await expect(page.getByText("Approve simulation")).toHaveCount(0);
    await page.getByLabel("Scenario").selectOption("3");
    await expect(page.getByText("HOLD", { exact: true })).toBeVisible();
    await page.getByLabel("Scenario").selectOption("5");
    await expect(page.getByText("WAIT", { exact: true })).toBeVisible();
    await page.getByLabel("Scenario").selectOption("7");
    await expect(page.getByText(/Bank credit not yet matched/)).toBeVisible();
    await page.getByLabel("Scenario").selectOption("6");
    await expect(page.getByText(/Voluntary cancellation. Exclude/)).toBeVisible();
    await page.getByLabel("Sample business").selectOption("3");
    await page.getByLabel("Scenario").selectOption("2");
    await expect(page.getByText(/₹30,000 outstanding/)).toBeVisible();
    await page.getByLabel(/Maximum reminders/).selectOption("1");
    await expect(page.getByText(/Blocked by/)).toBeVisible();
    await page.getByLabel(/Maximum reminders/).selectOption("2");
    await page.getByText("Reject", { exact: true }).click();
    await expect(page.getByText(/Action rejected/)).toBeVisible();
    await page.getByText("Reset case").click();
    await page.getByText("Approve simulation").click();
    await page.getByText(/Complete payment/).click();
    await page.getByText("Simulate provider confirmation").click();
    await expect(page.getByText(/Matched capture/)).toBeVisible();
    expect(requests.slice(before)).toEqual([]);
    await visit("/reports");
    await expect(page.getByText("Test or mixed data")).toBeVisible();
    await visit("/services?start=1");
    await page.getByRole("checkbox", { name: "Subscription recovery" }).check();
    await page.getByRole("button", { name: "Continue" }).click();
    await expect(page.getByText("Connect infrastructure", { exact: true })).toBeVisible();
    for (const slug of [
      "subscriptions",
      "payments",
      "mandates",
      "invoices",
      "checkout",
      "reconciliation",
      "retention",
      "health",
    ]) {
      await visit("/services/" + slug + "?tab=2");
      await expect(page.getByRole("link", { name: "Review records →" })).toBeVisible();
    }
    await visit("/recovery");
    await page.getByRole("button", { name: "Next", exact: true }).click();
    await page.getByLabel("Minimum rupees").fill("2400");
    await expect(page.getByText(/1 of 24 loaded/)).toBeVisible();
    await page.getByRole("button", { name: /Sample 23/ }).click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await page.keyboard.press("Escape");
    for (const path of ["/platform", "/models", "/models/benchmarks"]) {
      await page.goto(url + path);
      await expect(page.getByText("404", { exact: true })).toBeVisible();
    }
    await context.close();
    console.log(width, "passed");
  }
  expect(errors).toEqual([]);
  expect(requests.every((x) => x.startsWith("GET /v1/"))).toBeTruthy();
} finally {
  await browser?.close();
  web.kill();
  api.close();
}
