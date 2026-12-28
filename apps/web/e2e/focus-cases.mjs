import { chromium, expect } from "@playwright/test";
const browser = await chromium.launch(),
  p = await browser.newPage();
const base = "http://127.0.0.1:3459";
const errors = [];
p.on("pageerror", (e) => errors.push(e.message));
try {
  await p.goto(base + "/");
  expect(new URL(p.url()).pathname).toBe("/welcome");
  const cases = p.getByLabel("Case condition");
  for (const [key, expected] of [
    ["scheduled", "WAIT"],
    ["unknown", "WAIT"],
    ["limit", "STOP"],
    ["captured", "VERIFY"],
    ["unmatched", "RECONCILE"],
    ["opted-out", "STOP"],
  ]) {
    await cases.selectOption(key);
    await expect(p.locator(".evidence>div:first-child>b")).toHaveText(expected);
    if (key === "captured") await expect(p.locator(".records button")).toHaveCount(5);
  }
  for (const i of [0, 1, 2, 4]) {
    await p.goto(base + "/welcome/demo?scenario=" + i, { waitUntil: "networkidle" });
    if (i === 0 || i === 4) {
      await expect(p.getByText("Approve simulation")).toHaveCount(0);
      await p.getByText(i === 0 ? "Advance past retry window" : "Recheck provider status").click();
    }
    await p.getByText("Approve simulation").click();
    await p.getByText(/Complete payment/).click();
    await expect(p.getByText(/Payment pending/)).toBeVisible();
    await expect(p.getByText(/Matched capture/)).toHaveCount(0);
    await p.getByText("Simulate provider confirmation").click();
    await expect(p.getByText(/Matched capture/)).toContainText(["₹2,499", "₹4,999", "₹30,000", "", "₹1,299"][i]);
    await p.getByText("Simulate settlement confirmation").click();
    await expect(p.locator('p').filter({hasText:/Provider settlement confirmed/})).toContainText("Bank credit not yet matched");
    console.log(i, "verified");
  }
  await p.goto(base + "/auth/callback?error=access_denied");
  await expect(p.locator("p[role=alert]")).toContainText("too long");
  await p.getByRole("link", { name: "Create an account" }).click();
  await p.locator("#password").waitFor();
  console.log("registration", new URL(p.url()).origin, await p.locator("h1").first().innerText());
  for (const i of [3, 5, 6, 7]) {
    await p.goto(base + "/welcome/demo?scenario=" + i, { waitUntil: "networkidle" });
    await expect(p.getByText("Approve simulation")).toHaveCount(0);
    await expect(p.locator(".panel")).toContainText(["HOLD", "", "WAIT", "STOP", "STOP"][i - 3]);
    await p.screenshot({ path: "build/v10/case-" + i + ".jpg", fullPage: true });
  }
  for (const [label, result] of [
    ["full refund", "Net retained ₹0"],
    ["dispute", "Dispute opened"],
  ]) {
    await p.getByText("Simulate " + label, { exact: true }).click();
    await expect(p.locator(".panel")).toContainText(result);
    await p.screenshot({ path: "build/v10/" + label + ".jpg", fullPage: true });
    await p.getByText("Reset case").click();
  }
  await p.goto(base + "/welcome/demo?scenario=1", { waitUntil: "networkidle" });
  await p.getByLabel("Customer and payment checks").selectOption("duplicate");
  await expect(p.locator(".panel")).toContainText("matching attempt");
  await expect(p.getByText("Approve simulation")).toHaveCount(0);
  console.log("Mandate, degradation, cancellation, bank match, refund, dispute and duplicate verified");
  await p.goto(base + "/auth/login");
  await p.locator("#username").waitFor();
  await p.getByText(/Forgot Password/i).click();
  await p.locator("#username").waitFor();
  console.log("reset", await p.locator("h1").first().innerText());
  expect(errors).toEqual([]);
} finally {
  await browser.close();
}
