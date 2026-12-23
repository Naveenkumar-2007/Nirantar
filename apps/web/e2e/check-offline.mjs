import { chromium } from "@playwright/test";
import { pathToFileURL } from "node:url";
import assert from "node:assert/strict";
const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage();
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("request", (req) => {
    if (req.url().startsWith("http")) errors.push("external request");
  });
  page.setDefaultTimeout(15000);
  const url = pathToFileURL("../../.local/workforce-preview/index.html").href;
  await page.goto(url);
  await page.locator(".nf-track").waitFor();
  await page.screenshot({ path: "../../.local/preview-check.jpg" });
  await page.locator("#stage-2").evaluate((el) => el.scrollIntoView());
  await page.locator('[data-chapter="2"]').waitFor();
  await page.waitForTimeout(600);
  await page.screenshot({ path: "../../.local/preview-story.jpg" });
  await page.locator(".wf-nav a").filter({ hasText: "Product" }).first().click();
  await page.locator("h1").waitFor();
  await page.getByText("Try Demo", { exact: true }).first().click();
  await page.getByText("Run simulation").click();
  await page.getByRole("heading", { name: "Recovery closed" }).waitFor();
  assert.deepEqual(errors, []);
  console.log("Offline navigation, scroll and demo passed");
} finally {
  await browser.close();
}
