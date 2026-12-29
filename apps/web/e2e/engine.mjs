import { chromium, expect } from "@playwright/test";
import { mkdir } from "node:fs/promises";
const origin = process.env.DEMO_ORIGIN || "http://127.0.0.1:14111";
const dir = process.env.DEMO_OUTPUT || "build/engine";
await mkdir(dir, { recursive: true });
const browser = await chromium.launch({
  args: ["--enable-unsafe-swiftshader"],
});
try {
  for (const [width, height, reduce] of [
    [1440, 900, false],
    [390, 844, false],
    [768, 960, true],
  ]) {
    const page = await browser.newPage({
      viewport: { width, height },
      reducedMotion: reduce ? "reduce" : "no-preference",
      recordVideo:
        width === 1440
          ? { dir, size: { width: 1152, height: 720 } }
          : undefined,
    });
    const failures = [];
    page.on("pageerror", (e) => failures.push(e.message));
    page.on("response", (r) => {
      if (r.status() >= 400)
        failures.push(r.status() + " " + new URL(r.url()).pathname);
    });
    await page.addInitScript(() => {
      window.metrics = { lcp: 0, cls: 0, frames: [] };
      new PerformanceObserver((l) => {
        for (const e of l.getEntries()) window.metrics.lcp = e.startTime;
      }).observe({ type: "largest-contentful-paint", buffered: true });
      new PerformanceObserver((l) => {
        for (const e of l.getEntries())
          if (!e.hadRecentInput) window.metrics.cls += e.value;
      }).observe({ type: "layout-shift", buffered: true });
    });
    await page.goto(origin + "/welcome/", {
      waitUntil: "networkidle",
      timeout: 90000,
    });
    const canvas = page.locator(".engine canvas");
    if (!reduce)
      await expect(canvas).toHaveAttribute("data-position", "0.000", {
        timeout: 35000,
      });
    await page.screenshot({ path: dir + "/engine-" + width + ".jpg" });
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBe(width);
    if (!reduce) {
      const extent = await page
        .locator(".engine")
        .evaluate((e) => e.offsetHeight - innerHeight + 80);
      const move = async (f) => {
        await page.evaluate(
          (y) => window.scrollTo({ top: y, behavior: "instant" }),
          extent * f,
        );
        await page.waitForTimeout(800);
      };
      await move(0.48);
      const before = Number(await canvas.getAttribute("data-position"));
      expect(before).toBeGreaterThan(0.32);
      await page.screenshot({ path: dir + "/decision-" + width + ".jpg" });
      await move(0.96);
      expect(
        Number(await canvas.getAttribute("data-position")),
      ).toBeGreaterThan(0.8);
      await move(0.48);
      expect(
        Math.abs(Number(await canvas.getAttribute("data-position")) - before),
      ).toBeLessThan(0.06);
      await move(0);
      await expect(canvas).toHaveAttribute("data-position", "0.000", {
        timeout: 15000,
      });
      if (width === 1440)
        await page.evaluate(
          () =>
            new Promise((resolve) => {
              let start, last;
              function step(now) {
                start ??= now;
                if (last) window.metrics.frames.push(now - last);
                last = now;
                const p = Math.min((now - start) / 7000, 1);
                scrollTo({
                  top:
                    (document.querySelector(".engine").offsetHeight -
                      innerHeight) *
                    (0.5 - 0.5 * Math.cos(p * 2 * Math.PI)),
                  behavior: "instant",
                });
                if (p < 1) requestAnimationFrame(step);
                else resolve();
              }
              requestAnimationFrame(step);
            }),
        );
    } else await expect(canvas).not.toHaveAttribute("data-position", /.+/);
    await page.getByText("Skip to services", { exact: true }).click();
    await expect(page.locator("#services")).toBeInViewport();
    await page.screenshot({ path: dir + "/services-" + width + ".jpg" });
    console.log(
      width,
      await page.evaluate(() => {
        const { lcp, cls, frames } = window.metrics;
        frames.sort((a, b) => a - b);
        return {
          lcp,
          cls,
          frames: frames.length,
          p95: frames[Math.floor(0.95 * frames.length)],
        };
      }),
      failures,
    );
    expect(failures).toEqual([]);
    await page.close();
  }
} finally {
  await browser.close();
}
