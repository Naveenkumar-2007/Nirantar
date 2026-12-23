// Run after npm run build. Playwright fulfills only the public production build artifacts.
import { chromium } from "@playwright/test";
import { existsSync, mkdirSync } from "node:fs";
import assert from "node:assert/strict";
import { resolve, sep } from "node:path";
import { AxeBuilder } from "@axe-core/playwright";
mkdirSync("../../.local", { recursive: true });
const browser = await chromium.launch({ channel: "chrome" });
const errors = [];
try {
  const context = await browser.newContext({ serviceWorkers: "block" });
  const page = await context.newPage();
  await page.addInitScript(() => {
    window.vitals = { lcp: null, layoutShift: 0 };
    new PerformanceObserver((list) => {
      window.vitals.lcp = list.getEntries().at(-1).startTime;
    }).observe({ type: "largest-contentful-paint", buffered: true });
    new PerformanceObserver((list) => {
      for (const e of list.getEntries()) if (!e.hadRecentInput) window.vitals.layoutShift += e.value;
    }).observe({ type: "layout-shift", buffered: true });
  });
  page.setDefaultTimeout(12000);
  page.on("pageerror", (e) => errors.push(e.message.slice(0, 120)));
  await page.route("**/*", async (route) => {
    const u = new URL(route.request().url()),
      p = u.pathname;
    if (u.host !== "preview.invalid" || route.request().method() !== "GET") {
      errors.push("external or write");
      return route.abort();
    }
    const file = p.startsWith("/_next/static/")
      ? ".next/" + p.slice(7)
      : p.startsWith("/workforce/")
        ? "public" + p
        : /^\/welcome(\/[a-z-]+)?$/.test(p)
          ? ".next/server/app" + p + (route.request().headers().rsc ? ".rsc" : ".html")
          : null;
    if (!file || !resolve(file).startsWith(process.cwd() + sep) || !existsSync(file))
      return route.fulfill({ status: 404, body: "" });
    await route.fulfill({ path: file, ...(file.endsWith(".rsc") ? { contentType: "text/x-component" } : {}) });
  });
  const go = async (path = "") => {
    await page.goto("https://preview.invalid/welcome" + path);
    await page.waitForTimeout(500);
  };
  const snap = async (name) => page.screenshot({ path: "../../.local/wf-" + name + ".jpg", quality: 82 });
  const step = async (i) => {
    await page.evaluate((n) => document.querySelectorAll(".nf-anchor")[n].scrollIntoView(), i);
    await page.locator('[data-chapter="' + i + '"]').waitFor();
    await page.waitForTimeout(550);
  };
  const check = async (label) => {
    const box = await page.evaluate(() => {
      const rect = (s) => document.querySelector(s)?.getBoundingClientRect();
      return [
        document.documentElement.scrollWidth > innerWidth,
        rect(".nf-copy")?.top < rect(".wf-nav").bottom,
        rect(".nf-copy")?.bottom > rect(".nf-steps")?.top,
      ];
    });
    if (box.some(Boolean)) errors.push([label, box]);
  };
  const axe = async (label) => {
    const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    for (const v of results.violations.filter((v) => ["critical", "serious"].includes(v.impact)))
      errors.push([label, v.id, v.nodes[0].target]);
  };
  await page.setViewportSize({ width: 1440, height: 900 });
  await go();
  await page.getByRole("img", { name: /small panda/ }).waitFor();
  await snap("hero");
  await page.getByRole("link", { name: "See how it works" }).click();
  await page.locator(".nf-track[data-ready=true]").waitFor();
  await page.getByRole("button", { name: /Verify/ }).click();
  await page.locator('[data-chapter="5"]').waitFor();
  await step(0);
  console.log("Local Chrome initial view", await page.evaluate(() => window.vitals));
  await axe("home");
  await step(2);
  await page.locator('[data-ready="true"]').waitFor();
  await snap("stage");
  const sample = async (name) =>
    console.log(
      name,
      await page.evaluate(async () => {
        const gl = document.querySelector("canvas").getContext("webgl2");
        const dbg = gl.getExtension("WEBGL_debug_renderer_info");
        let frames = 0;
        const native = gl.clear.bind(gl);
        gl.clear = (...a) => {
          frames++;
          native(...a);
        };
        const start = performance.now();
        await new Promise((r) => setTimeout(r, 2300));
        return [
          dbg ? gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL) : "unknown",
          Math.round((frames * 1000) / (performance.now() - start)),
        ];
      }),
    );
  await sample("Desktop render calls/s");
  for (const i of [1, 3, 4, 5, 6, 0]) {
    await step(i);
    await check(i);
    await snap("scene" + i);
    assert.equal(await page.locator(".nf-monitor [data-tone=good]").count(), i >= 5 ? 1 : 0);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await go();
  await snap("mobileHero");
  await step(0);
  await snap("phone3d");
  await sample("Mobile viewport render calls/s on desktop");
  await page.getByLabel("Pause motion").click();
  await page.locator(".nf-fallback").waitFor();
  await page.getByLabel("Resume motion").click();
  await page.locator(".nf-visual canvas").waitFor();
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.locator(".nf-fallback").waitFor();
  assert.equal(await page.locator(".nf-visual canvas").isVisible(), false);
  await page.getByLabel("Caption and voice language").selectOption("te-IN");
  await page.locator('.wf-voice p[lang="te-IN"]').first().waitFor();
  await check("Telugu captions");
  await page.getByRole("link", { name: "Skip to product" }).press("Enter");
  await page.locator("#product").waitFor();
  await page.getByRole("button", { name: "Navigation" }).click();
  await page.getByRole("navigation", { name: "Main" }).waitFor();
  await page.keyboard.press("Escape");
  await page.getByRole("navigation", { name: "Main" }).waitFor({ state: "hidden" });
  for (const [width, height] of [
    [390, 844],
    [360, 640],
    [768, 1024],
    [844, 390],
  ]) {
    await page.setViewportSize({ width, height });
    await step(0);
    if (width === 390) await snap("phone");
    for (const i of [0, 1, 2, 3, 4, 5, 6]) {
      if (i) await step(i);
      await check([width, i]);
      if (width === 390 && i === 6) await snap("phoneReview");
      if (width === 768 && i === 3) await snap("tablet");
    }
  }
  await page.setViewportSize({ width: 390, height: 844 });
  for (const path of [
    "workforce",
    "product",
    "integrations",
    "security",
    "solutions",
    "checkout",
    "payments",
    "subscriptions",
    "invoices",
    "docs",
    "pricing",
    "api",
    "health",
    "about",
    "privacy",
    "terms",
    "intelligence",
    "contact",
    "demo",
  ]) {
    await go("/" + path);

    await check(path);
    if (path === "demo") await snap("lab");
    assert.equal(await page.locator("h1").count(), 1);
  }
  await axe("demo");
  for (let n = 0; n < 5; n++) {
    await page.locator("select").first().selectOption({ index: n });
    await page
      .locator("select")
      .nth(1)
      .selectOption({ index: n % 4 });
    await page.getByText("Run simulation").click();
    if (n === 3) await page.getByText("Simulate approval").click();
    await page
      .getByRole("heading", {
        name: ["Recovery closed", "Payment declined", "Opt-out respected", "Recovery closed"][n % 4],
      })
      .waitFor();
    await page.getByText("Audit history").click();
    assert.equal(await page.getByText("Gateway · Capture verified").count(), [1, 2].includes(n) ? 0 : 1);
    await page.getByText("Reset").click();
  }
  console.log("Completed. Issues", JSON.stringify(errors));
  assert.equal(errors.length, 0);
} finally {
  await browser.close();
}
