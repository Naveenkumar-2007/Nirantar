import { test } from "node:test";
import assert from "node:assert/strict";
import { build } from "esbuild";
import { createRequire } from "node:module";
import { createElement } from "react";
import { renderToReadableStream } from "react-dom/server";
import { writeFileSync, mkdirSync } from "node:fs";

// Render the real server component against an injected read-only API fixture.
const bundle = await build({
  stdin: {
    contents: `
export {default as Page} from "./src/app/(console)/settlements/page";
export * from "./src/lib/settlements";
export * from "@/lib/api";
`,
    resolveDir: process.cwd(),
  },
  bundle: true,
  platform: "node",
  format: "cjs",
  jsx: "automatic",
  external: ["react", "react/*", "react-dom", "next/link"],
  loader: { ".css": "empty" },
  write: false,
  plugins: [
    {
      name: "finance-fixture",
      setup(b) {
        b.onResolve({ filter: /^@\/lib\/api$/ }, () => ({ path: "api", namespace: "fixture" }));
        b.onLoad({ filter: /.*/, namespace: "fixture" }, () => ({
          contents: `
 export class ApiError extends Error{constructor(status){super("private detail");this.status=status}}
 export let api;
 export function installFixture(fn){api=fn}
 `,
        }));
      },
    },
  ],
});
const mod = { exports: {} };
Function(
  "module",
  "exports",
  "require",
  bundle.outputFiles[0].text,
)(mod, mod.exports, createRequire(import.meta.url));
const { Page, ApiError, installFixture, period, classify, money } = mod.exports;
async function render(query, fixture) {
  const calls = [];
  installFixture(async (path) => {
    calls.push(path);
    return fixture(path);
  });
  const stream = await renderToReadableStream(createElement(Page, { searchParams: Promise.resolve(query) }));
  await stream.allReady;
  return { html: await new Response(stream).text(), calls };
}
const row = {
  type: "payment",
  currency: "INR",
  amount: 249900,
  entity_id: "demo-payment",
  debit_id: "demo-debit",
  settled: true,
  match: "matched",
  settlement_id: "demo-reference",
};
test("classify payments and refunds independently", () => {
  assert.equal(classify(row), "Matched");
  assert.equal(classify({ ...row, settled: false }), "Pending");
  for (const override of [
    { type: "refund" },
    { match: "amount_or_currency_mismatch" },
    { match: "local_capture_missing" },
    { settlement_id: null },
    { match: "reference_matched" },
  ])
    assert.equal(classify({ ...row, ...override }), "Review");
  assert.equal(classify({ ...row, type: "refund", match: "refund_matched" }), "Matched");
  assert.match(money(249900, "INR"), /2,499/);
  assert.match(money(249900, "JPY"), /JPY minor units/);
});
test("invalid month and snapshot paths never call the backend", async () => {
  for (const value of ["1999-12", "2026-13", ["2026-01"], "2026-01?x"]) assert.equal(period(value), null);
  for (const query of [{ period: "2026-00" }, { snapshot: "../admin" }])
    assert.deepEqual((await render(query)).calls, []);
});
test("access denial is distinct from an empty bank queue", async () => {
  const { html, calls } = await render({}, () => {
    throw new ApiError(403);
  });
  assert.deepEqual(calls, ["/v1/finance/settlements/bank-review?limit=20&offset=0"]);
  assert.match(html, /requires approval access/);
  assert.doesNotMatch(html, /private detail|No comparisons/);
});
test("saved evidence stays separate from a provider request", async () => {
  const { html, calls } = await render({ snapshot: "demo-1" }, () => ({
    provider: "Example",
    month: 10,
    year: 2026,
    items: [],
    totals_by_currency: {},
  }));
  assert.deepEqual(calls, ["/v1/finance/settlements/snapshots/demo-1"]);
  assert.match(html, /No provider entries/);
});
test("report labels provider totals and withholds bank confirmation", async () => {
  const { html, calls } = await render({ period: "2026-10" }, () => ({
    provider: "Example",
    month: 10,
    year: 2026,
    items: [
      row,
      { ...row, entity_id: "demo-2", settled: false, settlement_id: null },
      { ...row, entity_id: "demo-3", match: "unmatched", debit_id: null },
    ],
    totals_by_currency: {
      INR: { credit_minor: 249900, debit_minor: 0, fee_minor: 0, tax_minor: 0, net_minor: 249900 },
    },
  }));
  assert.deepEqual(calls, ["/v1/finance/settlements?year=2026&month=10"]);
  assert.match(html, /Bank credit is unconfirmed/);
  assert.match(html, /demo-reference/);
  assert.match(html, /Provider totals/);
  assert.match(html, /unmatched/);
  if (process.env.WRITE_FINANCE_PREVIEW === "1") {
    mkdirSync("../../.local/workforce-preview", { recursive: true });
    writeFileSync(
      "../../.local/workforce-preview/finance.html",
      `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="public.css"><title>Finance · Sample records</title><main style="max-width:1180px;margin:auto;padding:4vw;font-family:Arial"><p style="color:#7037a8;padding-bottom:22px">DESIGN PREVIEW · FICTIONAL RECORDS · READ ONLY</p><div inert>${html}</div></main>`,
    );
  }
});

