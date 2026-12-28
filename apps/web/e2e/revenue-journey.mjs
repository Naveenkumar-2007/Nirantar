/** Production browser checks. Start the Next.js app first, and pass a loopback URL. */
import { chromium, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdir } from "node:fs/promises";

const url = new URL(process.argv[2] ?? "http://127.0.0.1:3459");
if (!["localhost", "127.0.0.1"].includes(url.hostname)) throw new Error("Local preview required");
const output = "build/verification";
await mkdir(output, { recursive: true });
const browser = await chromium.launch();
try {
  for (const width of [1440, 1280, 1024, 390, 360]) {
    const mobile = width < 600;
    const context = await browser.newContext({
      viewport: { width, height: mobile ? 844 : 900 },
      reducedMotion: mobile ? "reduce" : "no-preference",
    });
    const page = await context.newPage();
    const errors = [];
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("request", (r) => {
      const u = new URL(r.url());
      if (r.method() !== "GET" || u.origin !== url.origin || u.pathname.startsWith("/v1/")) errors.push(r.url());
    });
    await page.goto(url.origin + "/welcome", { waitUntil: "networkidle", timeout: 90000 });
    await page.evaluate(() => document.fonts.ready);
    const fits = async () =>
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width + 1);
    await fits();
    await expect(page.locator(".focusHero .device")).toHaveCount(3);
    await expect(page.locator(".services a")).toHaveCount(8);
    await expect(page.locator(".copy .outlineBtn")).toHaveAttribute("href", "/welcome/contact");
    await page.screenshot({ path: output + "/hero-" + width + ".png" });
    await page.emulateMedia({ reducedMotion: "reduce" });
    if (!mobile) await page.emulateMedia({ reducedMotion: "no-preference" });
    const story = page.locator("#journey");
    await story.evaluate((el) => el.scrollIntoView({ behavior: "instant" }));
    for (const [i, scene] of [
      "Renewal",
      "Laptop",
      "Failure",
      "Question",
      "Setup",
      "Diagnosis",
      "Review",
      "Evidence",
      "Workspace",
    ].entries()) {
      const button = story.locator(".filmSteps button").nth(i);
      await button.focus();
      await page.keyboard.press("Enter");
      await expect(story).toHaveAttribute("data-scene", scene);
      await fits();
      await expect
        .poll(() => story.locator(".shot").evaluate((el) => el.scrollHeight - el.clientHeight))
        .toBeLessThan(3);
    }
    await story.getByText("Skip story").click();
    await page.locator("#services").screenshot({ path: output + "/services-" + width + ".jpg" });
    await page.getByRole("button", { name: "English", exact: true }).click();
    await page.getByRole("button", { name: "Play voice preview" }).click();
    await page.getByText("Simulate opt-out").click();
    await expect(page.getByText(/No contact permitted/)).toBeVisible();
    await page.locator(".focusHero .device").last().click();
    await expect(page.getByText(/₹30,000 outstanding/)).toBeVisible();
    await page.getByText("Approve simulation").click();
    await page.getByRole("button", { name: /Promise to pay/ }).click();
    await expect(page.getByText(/promise is not a receipt/)).toBeVisible();
    await fits();
    if (width === 390 || width === 1440) {
      const check = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
      expect(
        check.violations
          .filter((x) => ["critical", "serious"].includes(x.impact))
          .map((x) => [x.id, x.nodes[0].target]),
      ).toEqual([]);
    }
    expect(errors).toEqual([]);
    console.log(width, "passed");
    await context.close();
  }
} finally {
  await browser.close();
}
