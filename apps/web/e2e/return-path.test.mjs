import test from "node:test";
import assert from "node:assert/strict";
import { returnPath } from "../src/lib/return-path.ts";

test("local navigation preserves queries and fragments", () => {
  const path = "/settlements?period=2026-10#report";
  assert.equal(returnPath(path), path);
});

test("invalid and external return destinations use the overview", () => {
  for (const input of [null, [], "https://example.org", "//example.org", "/\\example.org", "/\n/example.org", "/x/..//example.org"]) {
    assert.equal(returnPath(input), "/");
  }
});
