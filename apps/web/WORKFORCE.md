# Nirantar frontend and release checks

## Experience and data boundaries

The existing /welcome route and component directory names remain stable for links and imports. The white opening uses violet accents and a still studio illustration (public/workforce/renewal.webp). The panda is artwork. The interactive 3D payment network follows the four service links and uses violet processing layers, mint confirmation and amber risk. Seven stages share one lazy WebGL scene. Native anchors and keyboard buttons drive the same scroll position. The card and text remain HTML. A static visual works without WebGL, on pause or with reduced motion. Public pages use a light reading surface. Console surfaces follow the selected system, light or dark theme.

| Area | Source | Boundary |
|---|---|---|
| /welcome, /welcome/product, /welcome/demo | components/workforce/simulation.ts and story.ts | Fictional examples, no provider or model requests. The preview reuses the console Stat component. Voice is optional device speech with local voices and captions. |
| /login, /onboarding, /choose-business | OIDC, /v1/me, /v1/onboarding | Registration, verification and password recovery depend on identity provider configuration. The API checks business membership. |
| / | /v1/overview, /v1/today | Debit captures, activity and experiments. Capture does not prove settlement, bank receipt or incremental lift. |
| /recovery | /v1/recovery/queue, /v1/recovery/plan, /v1/recovery/batches | Search applies to loaded items. Filtering clears selections. Launch uses the previewed identifiers. The server rechecks eligibility. |
| /agents, /approvals | /v1/agents/activity, /v1/approvals | Activity counts reflect the displayed page. An approver confirms an individual decision before submission. Approval can trigger execution. Review the audit record after an uncertain response. |
| /payment-health, /models, /conversations | /v1/payment-health, /v1/ml/models, /v1/conversations | Preserve incident, training source, version and conversation boundaries. No public merchant accuracy claims. |
| /settlements | /v1/finance/settlements, /bank-review and /snapshots/{id} beneath that route | Read-only monthly provider queries, saved reports and a restricted review queue. Provider totals include settled exceptions. Empty queues do not prove bank credit. |
| /platform | /platform/health, /platform/tenants, /platform/dead-letters | Allowlisted operators only. Search filters loaded tenants. Read-only counts and references. No implied replay, billing, or cross-business write permission. |

Optional refresh on overview, agents, payment health and platform requests fresh server data once per minute while visible and online. No automatic mutation retry. The server-side API client handles sign-in and business selection. Do not substitute simulation data for unavailable records.

## Local review

From apps/web use the repository lockfile with npm ci on a compatible Node 22 installation. Run npm run build followed by the commands below. Tests that use Chrome require an installed Chrome browser.

```text
npm run lint
node --experimental-strip-types --test e2e/return-path.test.mjs e2e/settlements.test.mjs e2e/platform-access.test.mjs e2e/runtime.test.mjs
node e2e/review-controls.mjs
node e2e/workforce-static.mjs
node e2e/offline-preview.mjs
node e2e/check-offline.mjs
```

The static suite fulfills public Next build artifacts in Chrome and rejects outbound or write requests. Review controls use fixture actions. To create an inert sample settlement page, set WRITE_FINANCE_PREVIEW to 1 for the settlement tests. Open .local/workforce-preview/index.html from the repository root. Keep adjacent files together. Sign-in, live payments and tenant access are unavailable in that file.

## Release procedure

1. Use an approved service manager and the isolated targets in docs/runbooks/incident-response.md. Set NIRANTAR_APP_URL to the canonical origin before building sitemap and robots metadata. Rebuild per environment. Do not publish local URLs.
2. Configure NIRANTAR_API_URL, NIRANTAR_OIDC_ISSUER, NIRANTAR_OIDC_CLIENT_ID and NIRANTAR_OIDC_CLIENT_SECRET on the server. Match the identity redirect URL. Configure the session secret and cookie settings per src/lib/session.ts. Limit NIRANTAR_PLATFORM_SUBJECTS and NIRANTAR_PLATFORM_KEY to authorized operator deployments. Never put provider keys in the client bundle.
3. Verify /api/runtime and run scripts/ops/verify_runtime.py against matching API, worker and web builds. Confirm demo accounts, mock providers and isolated resources before integration tests. Run the authenticated Playwright suite only on approved targets.
4. Exercise login, expired sessions, tenant switching, forbidden roles, opt-outs, duplicate webhooks, case preview, approval, capture and reconciliation. Check provider records independently. Inspect physical devices and field performance before setting release targets.
5. Keep outbound integrations disabled until authorized. If checks fail, halt traffic and restore the previous approved web artifact with its matching API configuration. No database migration is included.

The public privacy and terms pages are evaluation summaries pending legal review. Self-service commercial billing, full fleet administration and external workflow acceptance are outside the verified release scope.
