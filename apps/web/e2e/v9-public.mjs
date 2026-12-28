import { chromium, expect } from "@playwright/test";
import { readFile, writeFile } from "node:fs/promises";
const b = await chromium.launch(),
  dir = "build/v9/",
  base = "http://127.0.0.1:3459";
const report = [];
try {
  for (const width of [390, 1440]) {
    const p = await b.newPage({
      viewport: { width, height: width === 390 ? 844 : 900 },
      hasTouch: true,
      isMobile: width === 390,
    });
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    p.on("response", (r) => {
      if (r.status() >= 400) errors.push(new URL(r.url()).pathname);
    });
    await p.goto(base + "/welcome", { waitUntil: "networkidle" });
    if (process.argv.includes("--preview"))
      await p.addStyleTag({ content: await readFile("src/app/welcome/focus.css", "utf8") });
    const links = await p.locator(".services a").evaluateAll((els) => els.map((a) => a.pathname));
    expect(links).toHaveLength(8);
    await p.locator(".posTerminal").tap();
    await expect(p).toHaveURL(/scenario=4/);
    await expect(p.locator("body")).toContainText("₹1,299");
    await p.goBack({ waitUntil: "networkidle" });
    if (process.argv.includes("--preview"))
      await p.addStyleTag({ content: await readFile("src/app/welcome/focus.css", "utf8") });
    const story = p.locator("#journey");
    for (const n of [0, 2, 3, 6, 8]) {
      await story.locator(".filmSteps button").nth(n).tap();
      await p.waitForTimeout(430);
      const frame = await story.getAttribute("data-frame");
      if (frame !== "-1") await expect(story.locator("canvas")).toHaveAttribute("data-painted", frame);
      const box = await story.locator(".shot h2,.shot .billing8").first().boundingBox();
      expect(box.x).toBeGreaterThanOrEqual(-1);
      expect(box.x + box.width).toBeLessThanOrEqual(width + 1);
      if (n === 8) {
        const panel = await story.locator(".endScreen").boundingBox();
        const invoice = await story.locator(".caseRow").last().boundingBox();
        expect(invoice.y + invoice.height).toBeLessThanOrEqual(panel.y + panel.height);
      }
      await p.screenshot({ path: dir + "chapter-" + width + "-" + n + ".jpg" });
    }
    if (process.argv.includes("--preview")) {
      await p.close();
      continue;
    }
    for (const route of [
      ...links,
      ...["saas", "commerce", "memberships", "education", "b2b"].map((x) => "/welcome/solutions/" + x),
    ]) {
      const res = await p.goto(base + route, { waitUntil: "domcontentloaded" });
      expect(res.status()).toBe(200);
      await p.evaluate(() => document.fonts.ready);
      const name = "public-" + width + "-" + route.split("/").pop();
      await expect(p.locator("h1").first()).toBeVisible();
      await p.screenshot({ path: dir + name + ".jpg", fullPage: true });
      expect(await p.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
      report.push({ route, width, name });
      console.log(name);
    }
    expect(errors).toEqual([]);
    await p.close();
  }
} finally {
  await b.close();
  await writeFile(dir + "pages.json", JSON.stringify(report, null, 2));
}
