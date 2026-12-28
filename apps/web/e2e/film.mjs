import { chromium, expect } from "@playwright/test";
import { mkdir, writeFile } from "node:fs/promises";
const dir = "build/v9/",
  proof = process.argv.includes("--proof"),
  name = proof ? "proof" : "scroll";
await mkdir(dir, { recursive: true });
const b = await chromium.launch(),
  viewport = { width: 1280, height: 800 },
  ctx = await b.newContext({ viewport, recordVideo: { dir, size: viewport } }),
  p = await ctx.newPage();
const errors = [],
  samples = [];
p.on("pageerror", (e) => errors.push(e.message));
p.on("console", (m) => {
  if (m.type() === "error") errors.push(m.text());
});
try {
  await p.goto("http://127.0.0.1:3459/welcome", { waitUntil: "networkidle", timeout: 90000 });
  const j = p.locator("#journey");
  await expect(j.locator("video")).toHaveCount(0);
  await expect(j.locator("canvas")).toHaveAttribute("data-painted", "167");
  const [start, span] = await j.evaluate((el) => [el.getBoundingClientRect().top, el.offsetHeight - innerHeight]);
  const end = await p.evaluate(() => document.documentElement.scrollHeight - innerHeight);
  let y = 0;
  async function move(to, n, delay) {
    const from = y;
    for (let i = 1; i <= n; i++) {
      const next = Math.round(from + ((to - from) * i) / n);
      await p.mouse.wheel(0, next - y);
      y = next;
      await p.waitForTimeout(delay);
    }
  }
  async function checkpoint(k, n, delay) {
    await move(start + (span * k) / 100, n, delay);
    await expect.poll(async () => Math.abs(Number(await j.getAttribute("data-progress")) - k)).toBeLessThan(0.25);
    const frame = await j.getAttribute("data-frame");
    if (frame !== "-1") await expect(j.locator("canvas")).toHaveAttribute("data-painted", frame);
    if (k === 100)
      await expect
        .poll(() => j.locator(".command h2").evaluate((el) => el.scrollWidth - el.clientWidth))
        .toBeLessThan(2);
    if (k >= 52 && k < 92)
      expect(
        await j
          .locator(".decision")
          .evaluate(
            (el) =>
              el.querySelector("h2").getBoundingClientRect().bottom <=
              el.querySelector("p").getBoundingClientRect().top,
          ),
      ).toBe(true);
    if (await j.locator(".shot.wide h2").count()) {
      const bounds = await j.locator(".shot.wide h2").boundingBox();
      expect(bounds.x).toBeGreaterThanOrEqual(0);
      expect(bounds.x + bounds.width).toBeLessThanOrEqual(viewport.width);
    }
    const scene = await j.getAttribute("data-scene");
    console.log(k, frame, scene);
    samples.push({ k, scene, frame });
    await p.screenshot({ path: dir + "shot-" + k + ".jpg", quality: 93 });
  }
  if (proof) {
    await checkpoint(12, 1, 40);
    for (const k of [16, 20, 25, 27, 31, 34, 36, 38, 41, 43]) await checkpoint(k, 10, 80);
  } else {
    await p.screenshot({ path: dir + "hero.jpg", quality: 94 });
    for (const k of [0, 6, 12, 18, 22, 25, 30, 36, 41, 50, 56, 63, 70, 75, 82, 87, 93, 97, 100])
      await checkpoint(k, 18, 55);
    await expect(j.locator(".caseRow")).toHaveCount(3);
    await move(end, 70, 37);
    await p.waitForTimeout(400);
    await checkpoint(81, 66, 22);
    await checkpoint(31, 48, 25);
    await expect(j).toContainText("Payment failed");
    await checkpoint(19, 18, 30);
    await p.setViewportSize({ width: 1024, height: 800 });
    await p.waitForTimeout(320);
    await p.keyboard.press("Home");
    await p.waitForTimeout(500);
    await expect(j).toHaveAttribute("data-frame", "167");
    await p.locator(".focusHero .device").first().click();
    await p.waitForURL("**/welcome/demo**");
    await p.goBack();
    await expect(j).toBeAttached();
  }
  expect(errors).toEqual([]);
} finally {
  await ctx.close();
  await p.video().saveAs(dir + name + ".webm");
  await p.video().delete();
  await b.close();
  await writeFile(dir + name + ".json", JSON.stringify({ samples, errors }, null, 2));
}
