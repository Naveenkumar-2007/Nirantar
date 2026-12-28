import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

/** The real product (demo container): every page a founder relies on renders real data, fits the screen, has no
 * serious accessibility violations, and the customer pay page refuses forged links. */

async function noHorizontalScroll(page: Page) {
  const { doc, inner } = await page.evaluate(() => ({ doc: document.documentElement.scrollWidth, inner: window.innerWidth }));
  expect(doc, "page must not scroll sideways").toBeLessThanOrEqual(inner + 1);
}

async function noSeriousA11y(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
  const serious = results.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${v.id}: ${v.help} (${v.nodes.length})`)).toEqual([]);
}

test("landing page explains the product and links into it", async ({ page }) => {
  await page.goto("/welcome");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Find revenue");
  await expect(page.getByRole("link", { name: /interactive demo/i }).first()).toBeVisible();
  await noHorizontalScroll(page);
  await noSeriousA11y(page);
});

test("overview shows verified money from the real pipeline, labelled as a demo", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Demo · synthetic data · nothing is sent")).toBeVisible();
  await expect(page.getByText(/Recovered debit captures/).first()).toBeVisible();
  await expect(page.getByText(/₹[\d,]+\.\d\d/).first()).toBeVisible();
  await noHorizontalScroll(page);
  await noSeriousA11y(page);
});

for (const [path, heading] of [
  ["/checkout-recovery", "Checkout recovery"], ["/recovery", "Recovery"], ["/customers", "Customers"],
  ["/payment-health", "Payment health"], ["/receivables", "Receivables"], ["/settings", "Settings"],
  ["/audit", "Audit"], ["/agents", "agents"],
] as const) {
  test(`${path} renders without errors and fits the screen`, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    const res = await page.goto(path);
    expect(res?.status(), "page loads").toBeLessThan(400);
    await expect(page.getByRole("heading", { level: 1 })).toContainText(new RegExp(heading, "i"));
    await expect(page.getByText(/something went wrong/i)).toHaveCount(0);
    await noHorizontalScroll(page);
    expect(errors).toEqual([]);
  });
}

test("checkout recovery shows the funnel and recovered value", async ({ page }) => {
  await page.goto("/checkout-recovery");
  const main = page.getByRole("main");
  await expect(main.getByText("Funnel")).toBeVisible();
  await expect(main.getByText("Checkouts started")).toBeVisible();
  await expect(main.getByText(/confirmed by your provider/)).toBeVisible();
  await noSeriousA11y(page);
});

test("command palette jumps to a page from the keyboard", async ({ page, isMobile }) => {
  test.skip(isMobile, "keyboard shortcut is a desktop affordance");
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Search pages and actions" })).toHaveAttribute("data-shortcut-ready", "true");
  await page.keyboard.press("Control+k");
  await page.getByPlaceholder("Search pages and actions…").fill("invoices");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/receivables$/);
});

test("a forged pay link is refused", async ({ page }) => {
  const res = await page.goto("/pay/ten_00000000000000000000000000.prq_00000000000000000000000000.deadbeef");
  expect(res?.status()).toBeLessThan(500);
  await expect(page.getByText(/invalid|not valid|expired|no longer/i).first()).toBeVisible();
});
