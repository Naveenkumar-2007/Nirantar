import assert from "node:assert/strict";
import test from "node:test";
import { canUsePlatform } from "../src/lib/platform-access.ts";

test("platform credentials require a current allowlisted issuer and subject", () => {
  const env = { NIRANTAR_PLATFORM_KEY: "fixture", NIRANTAR_OIDC_ISSUER: "https://id.example",
    NIRANTAR_PLATFORM_SUBJECTS: "admin, operator" };
  const session = { issuer: env.NIRANTAR_OIDC_ISSUER, sub: "operator", expiresAt: Date.now() / 1000 + 60 };
  assert.equal(canUsePlatform(session, env), true);
  for (const invalid of [null, { ...session, sub: "owner" }, { ...session, issuer: "other" },
    { ...session, issuer: undefined }, { ...session, expiresAt: 0 }]) {
    assert.equal(canUsePlatform(invalid, env), false);
  }
  assert.equal(canUsePlatform(session, { ...env, NIRANTAR_DEMO: "1" }), false);
  assert.equal(canUsePlatform(session, { ...env, NIRANTAR_PLATFORM_SUBJECTS: "" }), false);
});
