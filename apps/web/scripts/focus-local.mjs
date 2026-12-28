/** Start a loopback demo or a dedicated blank onboarding test. Never inherit server API keys from .env.local. */
import { cp } from "node:fs/promises";
import { randomBytes } from "node:crypto";
import { loadEnvFile } from "node:process";
import { fileURLToPath } from "node:url";
process.chdir(fileURLToPath(new URL("../", import.meta.url)));
const empty = process.argv.includes("--empty-review");
if (empty && process.argv.includes("--public"))
  throw Error("Empty review is restricted to the local merchant origin");
const api = empty ? "http://127.0.0.1:18087" : "http://127.0.0.1:18086";
const result = await fetch(api + "/version", { redirect: "error", signal: AbortSignal.timeout(4000) });
const version = await result.json();
if (!result.ok || version.service !== "nirantar-api" || version.demo !== !empty)
  throw Error("Start the isolated local demo API first");
loadEnvFile(".env.local");
const env = process.env;
if (
  env.NIRANTAR_OIDC_ISSUER !== "http://localhost:18180/realms/nirantar" ||
  env.NIRANTAR_APP_URL !== "http://localhost:3010" ||
  env.NIRANTAR_OIDC_CLIENT_ID !== "nirantar-dashboard" ||
  !env.NIRANTAR_OIDC_CLIENT_SECRET
)
  throw Error("Local Keycloak dashboard configuration required");
Object.assign(env, {
  NIRANTAR_SESSION_SECRET: randomBytes(32).toString("base64url"),
  NIRANTAR_DEMO: empty ? "0" : "1",
  NIRANTAR_LOCAL_REVIEW: empty ? "1" : "0",
  NIRANTAR_API_URL: api,
  NIRANTAR_PLATFORM_SUBJECTS: "",
  NIRANTAR_PLATFORM_KEY: "",
  NIRANTAR_API_KEY: "",
  NIRANTAR_APPROVER_KEY: "",
  HOSTNAME: "127.0.0.1",
  PORT: process.argv.includes("--public") ? "3459" : "3010",
});
if (!process.argv.includes("--public")) {
  await cp(".next/static", ".next/standalone/.next/static", { recursive: true });
  await cp("public", ".next/standalone/public", { recursive: true });
}
await import("../.next/standalone/server.js");
