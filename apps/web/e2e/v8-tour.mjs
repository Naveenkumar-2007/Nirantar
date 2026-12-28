import { chromium, expect } from "@playwright/test";
import { mkdir } from "node:fs/promises";
const dir = "build/v9/",
  url = "http://127.0.0.1:3459/welcome";
await mkdir(dir, { recursive: true });
const b = await chromium.launch();
try {
  for (const width of [1440, 390]) {
    const viewport = { width, height: width === 390 ? 844 : 940 };
    const c = await b.newContext({
        viewport,
        reducedMotion: width === 390 ? "reduce" : "no-preference",
        recordVideo: { dir, size: viewport },
      }),
      p = await c.newPage(),
      errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    p.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    const shot = async (name, el) => {
      await p.waitForTimeout(850);
      await (el || p).screenshot({ path: dir + name + "-" + width + ".jpg", quality: 92 });
      expect(await p.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
      console.log(name, width);
    };
    try {
      await p.goto(url, { waitUntil: "networkidle" });
      await shot("hero");
      for (let i = 0; i < 4; i++) await p.locator(".hub button").nth(i).click();
      await p.locator(".filmSteps button").nth(6).click();
      await p.getByText("Simulate channel opt-out").click();
      await p.locator(".filmSteps button").nth(7).click();
      await expect(p.locator("#journey")).toContainText("Opt-out respected");
      await shot("blocked");
      await p.getByText("Return to review").click();
      await p.getByText("Skip story").click();
      await shot("services", p.locator("#services"));
      await shot("voice", p.locator("#voice"));
      await shot("evidence", p.locator(".evidence"));
      await p.locator(".guard").scrollIntoViewIfNeeded();
      await p.getByText("Approve sample", { exact: true }).click();
      await expect(p.locator(".flow8")).toContainText("Capture unverified");
      await shot("approval", p.locator(".guard"));
      for (const name of ["Opted out", "Duplicate", "Retry scheduled"]) {
        await p.locator(".guard").getByRole("button", { name, exact: true }).click();
        await expect(p.locator(".flow8")).toContainText(
          name === "Retry scheduled" ? "No action taken" : "Contact blocked",
        );
      }
      await shot("wait", p.locator(".guard"));
      const tabs = p.getByRole("tab");
      await p.locator(".explorer").evaluate((el) => el.scrollIntoView({ block: "center", behavior: "instant" }));
      await tabs.first().click();
      for (let i = 0; i < 5; i++) {
        if (i) await p.keyboard.press("ArrowRight");
        await expect(tabs.nth(i)).toBeFocused();
        await expect(tabs.nth(i)).toHaveAttribute("aria-selected", "true");
        expect(new URL(p.url()).hash).toBe("#" + (await tabs.nth(i).getAttribute("id")));
        await shot("sector" + i, p.locator(".explorer"));
      }
      await p.reload({ waitUntil: "networkidle" });
      await expect(tabs.last()).toHaveAttribute("aria-selected", "true");
      await p.locator(".sectorScene a").click();
      await p.waitForURL("**/solutions/b2b");
      await p.goBack();
      await expect(tabs.last()).toHaveAttribute("aria-selected", "true");
      expect(errors).toEqual([]);
    } finally {
      await c.close();
      await p.video().saveAs(dir + "tour-" + width + ".webm");
      await p.video().delete();
    }
  }
} finally {
  await b.close();
}
