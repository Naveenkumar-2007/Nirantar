import { chromium, expect } from "@playwright/test";
import { readFile, mkdir } from "node:fs/promises";
const empty = process.argv.includes("--empty");
const out = "build/v10/",
  host = "http://localhost:3010";
await mkdir(out, { recursive: true });
const cfg = Object.fromEntries(
  (await readFile("../../.env", "utf8"))
    .split(/\r?\n/)
    .filter((l) => /^NIRANTAR_E2E_USER(_PASSWORD)?=/.test(l))
    .map((l) => l.split(/=(.*)/)),
);
const browser = await chromium.launch(),
  ctx = await browser.newContext({ viewport: { width: 1366, height: 910 } }),
  p = await ctx.newPage();
p.setDefaultTimeout(30000);
await ctx.route("**/*", (route) =>
  ["http://127.0.0.1:3459", host, "http://localhost:18180"].includes(new URL(route.request().url()).origin)
    ? route.continue()
    : route.abort(),
);
const snap = async (n) => {
  await p.waitForLoadState("networkidle");
  await p.screenshot({
    path: out + n + ".jpg",
    fullPage: true,
    mask: [p.locator('[data-sidebar="footer"]'), p.locator("p").filter({ hasText: "Work email" })],
  });
  console.log(n, new URL(p.url()).pathname);
};
try {
  await p.goto(host + "/auth/callback");
  await expect(p.getByRole("alert").filter({ hasText: "That sign-in took too long" })).toBeVisible();
  await p.goto(host + "/login");
  await snap("entry");
  await p.getByText("Create an account", { exact: true }).click();
  await p.locator("#kc-register-form").waitFor();
  await snap("register");
  await p.goto(host + "/auth/login");
  await p.locator("#username").waitFor();
  await snap("sign-in");
  await p.getByText(/Forgot password/i).click();
  await snap("reset");
  await p.goto(host + "/auth/login");
  const auth = new URL(p.url());
  expect(auth.searchParams.get("redirect_uri")).toBe(host + "/auth/callback");
  expect(auth.searchParams.get("code_challenge_method")).toBe("S256");
  await p.fill("#username", cfg.NIRANTAR_E2E_USER);
  await p.fill("#password", cfg.NIRANTAR_E2E_USER_PASSWORD);
  await p.click("#kc-login");
  await p.waitForURL(host + "/**");
  await p.waitForLoadState("networkidle");
  if (process.argv.includes("--persisted")) {
    await p.goto(host + "/setup");
    for (const field of ["copperleaf.example", "510", "renewals"])
      await expect(p.locator("main")).toContainText(field);
    await expect(p.locator("input[type=password]")).toHaveCount(0);
    await snap("persisted-setup");
    await p.goto(host + "/");
    await expect(p.getByText(/Connect your payment stack to start/)).toBeVisible();
    await snap("persisted-home");
  } else if (empty) {
    await expect(p.locator("h1")).toHaveText("Set up your business");
    await snap("new-business");
    await p.fill("[name=name]", "A");
    expect(await p.locator("[name=name]").evaluate((e) => e.checkValidity())).toBe(false);
    await p.fill("[name=name]", "Copperleaf Software");
    await p.selectOption("[name=segment]", "saas");
    await p.fill("[name=website]", "https://copperleaf.example");
    await p.fill("[name=monthly_transactions]", "510");
    await p.selectOption("[name=use_case]", "renewals");
    await p.getByText("Create business", { exact: true }).click();
    await p.waitForURL("**/services?start=1");
    await snap("new-services");
    await p.goto(host + "/");
    await expect(p.getByText(/Connect your payment stack to start/)).toBeVisible();
    await expect(p.getByText(/Chai Club|Demo · synthetic data/)).toHaveCount(0);
    await snap("empty");
    await p.goto(host + "/setup");
    for (const field of ["copperleaf.example", "510", "renewals"])
      await expect(p.locator("main")).toContainText(field);
    await snap("empty-setup");
  } else {
    if (new URL(p.url()).pathname === "/choose-business") await p.getByText("Chai Club (demo)").first().click();
    await expect(p.getByText(/Demo · synthetic data/)).toBeVisible();
    await snap("connected");
    await p.goto(host + "/setup");
    await expect(p.locator("input[type=password]")).toHaveCount(0);
    await snap("sandbox-setup");
  }
  const res = await p.goto(host + "/platform");
  expect(res.status()).toBe(404);
  await snap("denied");
  await p.goto(host + "/");
  await p.evaluate(() => {
    const f = document.createElement("form");
    f.method = "post";
    f.action = "/auth/logout";
    document.body.append(f);
    f.submit();
  });
  await Promise.race([p.waitForURL(host+"/login"),p.locator("#kc-logout").waitFor()]);
  if (await p.locator("#kc-logout").isVisible()) await p.locator("#kc-logout").click();
  await p.waitForURL(host+"/login",{waitUntil:"networkidle"});
  await p.goto(host + "/recovery");
  await p.waitForLoadState("networkidle");
  expect(new URL(p.url()).pathname).not.toBe("/recovery");
  console.log("Session cleared");
} finally {
  await browser.close();
}
