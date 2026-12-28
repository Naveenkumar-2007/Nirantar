# V10 local evidence

The public path is http://127.0.0.1:3459/welcome. Sign-in uses http://localhost:3010/login, the configured localhost:3010 callback and the local Keycloak issuer. The API on port 18086 is a fresh synthetic business with a Temporal worker. Follow [local startup commands](v9-review.md). The previous film and chapter tests describe V9 only. The current story is a text walkthrough, with a separate interactive lab on the same page.

|Scope|Contract, result and limitations|
|---|---|
|Onboarding|GET /v1/me via Keycloak session, POST /v1/businesses with name, segment and optional website, monthly_transactions and use_case. Owner membership and empty workspace. Existing business redirects unless new=1. Form errors remain inline. The sidebar is a guide across routes, not independent persisted step state.|
|Setup|GET /v1/onboarding with READ. POST /v1/onboarding/razorpay and /v1/onboarding/import need TENANT_ADMIN. No live secrets or activation tested.|
|Public lab|No API mutation. Browser-only state and fictional IST times. Source, waiting, policy outcome, reviewer, customer response, capture, settlement and exceptions are independent steps. Reset remounts the case. No bank receipt inferred.|
|Merchant|Existing queue, approvals, invoice and evidence contracts in [inventory](v9-contracts.md). Local signed-in onboarding verified. Full positive merchant action matrix and all roles at every width have not been retested.|
|Platform|/platform returns 404 for test merchant. Protected health, tenants, dead letters APIs. Positive privileged session, operator management, provider and evaluation consoles incomplete.|
|Release|Workflow, docs and smoke test all point to Naveen-2007/nirantar. Authenticated lookup returned 404 and owner listing had no matching Space. No remote write or creation attempted. Visibility, hardware and deployed revision unknown. Port 7860 via Caddy. Disposable demo only. The container does not provision hosted OIDC or persistent storage. Do not enable real merchants or providers.|
|Creative|V9 character fails the required realism gate. No substitute film is claimed. Original local rig and Blender source retained. Exact inline board not present as a readable source file. Existing V9 images retained. No new licensed rig acquired.|

## Evidence

See apps/web/build/v10. The magenta mask conceals the signed-in user's work email. before.log records the original foreground matching the card RGB 26,33,28. contrast.log records computed colors and the results of axe color-contrast, label and button-name checks at 390, 768, 1440 and 1920 pixels. Admin coverage is a denial screen. The recording shows the fallback and the lab. No full WCAG audit or production sign-off.

From apps/web run node e2e/v10.mjs, node e2e/v10-tour.mjs and node e2e/focus-cases.mjs with the local Playwright browser path. Use npm.cmd run build before starting the servers. Backend results in tests.log cover tenancy, onboarding, demo, approvals, webhook pipeline, concurrent checkout, policy, provider retries, receivables, bank matching, proof, authentication and OIDC. No external outreach, charge, or provider registration.

## Rollback

The original working tree had 95 changed or untracked entries. The exact files changed from this prior state were copied under .local/v10-rollback before editing. Restore the specific mirrored files, preserve newer edits, then rebuild. The staging change is local only. Do not deploy a partial commit without the existing uncommitted application dependencies.

## Additional verification

The dark-mode regression was reproduced before editing and corrected by limiting the previous ivory theme to light roots and defining the setup palette locally. The five-page matrix ran at four widths. The wider Playwright run visited 44 routes at each width, with selected axe rules on a subset. Initial results in routes/merchant.json found two keyboard-scroll issues on Reports. The updated shared table now has a focusable region. See reports.log and routes/reports.json for the successful four-width rerun. Login and logout passed after replacing a fixed test sleep with a navigation wait. See login-retry.log. See walkthrough.mp4 for the HTML narrative and interactive simulation. The old V9 gallery describes a separate version.

Run node e2e/v10-routes.mjs and node e2e/v10-login.mjs with the isolated seeded backend and both servers active. To reproduce only the table retest use node e2e/v10-routes.mjs --reports. Run node e2e/v10-gallery.mjs after recording and browser checks. All screenshots and videos stay under the ignored local build directory.
