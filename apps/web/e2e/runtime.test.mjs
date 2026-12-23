import assert from "node:assert/strict";
import test from "node:test";
import { GET } from "../src/app/api/runtime/route.ts";

test("release probe requires a matching API and never forwards credentials", async (t) => {
  const before = { ...process.env };
  t.after(() => {
    for (const key of ["NIRANTAR_BUILD_ID", "NIRANTAR_WEB_SOURCE_SHA256", "NIRANTAR_API_URL"]) {
      if (before[key] === undefined) delete process.env[key];
      else process.env[key] = before[key];
    }
  });
  process.env.NIRANTAR_BUILD_ID = "local-test";
  process.env.NIRANTAR_WEB_SOURCE_SHA256 = "a".repeat(64);
  process.env.NIRANTAR_API_URL = "https://example.invalid";
  const version = { service: "nirantar-api", build: "local-test", source_sha256: "b".repeat(64) };
  let upstream = version;
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json(upstream));
  const ok = await GET();
  assert.equal(ok.status, 200);
  assert.equal((await ok.json()).api_source, version.source_sha256);
  const [url, options] = fetch.mock.calls[0].arguments;
  assert.equal(url, "https://example.invalid/version");
  assert.equal(options.redirect, "error");
  assert.equal(options.headers, undefined);
  upstream = { ...version, build: "stale", detail: "private" };
  const mismatch = await GET();
  assert.equal(mismatch.status, 503);
  assert.deepEqual(await mismatch.json(), { ready: false });
  fetch.mock.mockImplementation(() => { throw Error("private"); });
  assert.equal((await GET()).status, 503);
});
