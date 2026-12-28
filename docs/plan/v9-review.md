# Nirantar V9 local review

This is a local development build. The three environments have distinct boundaries. The public example is a browser simulation. The connected merchant tour uses a dedicated seeded database with a test-only provider and worker. The separate unseeded review used a real Keycloak session with a local test user, created a business, checked that it had no demo data, verified its profile after navigating back to setup and signed out. It did not connect a live provider. The blank server was stopped after review. No production credential, payment, message or call was used.

## Run locally from the existing checkout

Keep the existing local realm, .env and apps/web/.env.local. The dashboard OIDC client needs the exact localhost:3010 callback and the provisioned local test client and test user. Do not paste credentials into source. The local launchers require these preconfigured services. Avoid running a second copy on occupied ports. Start the dependencies and API from the repository root.

```powershell
docker compose up -d postgres redis keycloak temporal
$env:NIRANTAR_NO_DOTENV="1"
.venv/Scripts/python.exe scripts/focus_local.py
```

In a second terminal from the root, run the production build and the merchant server. In a third, run the public server from apps/web once 3010 is listening.

```powershell
Set-Location apps/web
npm.cmd run build
node scripts/focus-local.mjs
# third terminal in apps/web
node scripts/focus-local.mjs --public
```

Open http://127.0.0.1:3459/welcome and http://localhost:3010/login. The port split is intentional. The public app hands identity requests to the configured merchant origin. The login callback is http://localhost:3010/auth/callback and the issuer is http://localhost:18180/realms/nirantar. The server creates a fresh session secret on each restart. Each Python launch provisions a fresh local database. For the blank review instead, use --empty-review with both the Python launcher and the 3010 launcher. That API uses loopback 18087 instead of demo 18086. Do not use the public switch on the blank server. No operator key or operator subject is provisioned by these scripts.

## What was exercised

[Contract inventory](v9-contracts.md) lists method, path, request arguments, dependencies and handler line for 110 declarations in app.py. Run python scripts/review_contracts.py to regenerate it. The direct screen matches are static analysis, not a claim of full execution. The [previous route audit](revenue-in-focus.md) includes indirect clients and known gaps.

|Screen|Data path and scope|Evidence and readiness|
|---|---|---|
|/welcome and /welcome/demo|Local sample cases only. No merchant API|Browser-tested synthetic retry hold, review, opt-out, capture, settlement, unmatched bank, partial balance, refund and dispute. The office story auto-advances through fictional approval. The demo has explicit review.|
|/login and /auth/callback|Keycloak authorization code, S256, existing server session|Login and logout exercised. Invalid callback surfaced a retry error. Registration and reset forms reached. Email delivery, creating a new identity, MFA and long session expiry unverified.|
|/onboarding|POST /v1/businesses requires signed identity. Name and segment plus optional website, monthly_transactions and use_case. Existing core.tenants.settings.onboarding.profile. No schema migration.|Invalid profile values rejected. Work email comes from identity. Two signed test identities started empty. Only tenant A received the injected test provider, customer and partial invoice. Tenant B saw empty lists, 404 on object lookup and 403 on a tenant override.|
|/setup|GET /v1/onboarding requires READ. POST /v1/onboarding/razorpay and /v1/onboarding/import require TENANT_ADMIN|Verified profile and empty setup. No secret submitted, live import and activation untested. Profile does not confer permission.|
|/ and /recovery|GET /v1/overview, /v1/recovery/queue, /v1/recovery/batches through tenant dependencies|Seeded queue and batch preview visited. No claim that all provider actions have been run. Native retries are excluded from new debit decisions.|
|/services and /services/[slug]|Existing aggregate queues and service-specific tenant records|Eight detail routes checked. Some share underlying controls. Independent service configuration, pause, resume and performance are incomplete.|
|/receivables and /settlements|Existing tenant invoice and financial read models|Test invoice 5,000,000 minus 2,000,000 leaves 3,000,000 INR minor units. Capture, provider transfer and bank match are separate. No incremental uplift established.|
|/platform|GET /platform/health, /platform/tenants, /platform/dead-letters require platform_admin|Merchant navigation denied with 404. Two owner identities denied on health and tenants. Positive operator session, pilot review, billing controls, model administration and incident management not verified or unavailable.|
|Other merchant screens|See inventory for each binding|See browser report for page status, viewport, overflow and selected accessibility rules. Loading, stale, offline and policy denial branches were not exhaustively exercised.|

## Creative pipeline

From apps/web with the existing Blender Python environment, render into a clean build/v9 directory in a separate checkout if reproducing. The finishing pass skips existing PNGs. Preserve the reviewed outputs before rerendering.

```powershell
../../.local/v4-render/Scripts/python.exe art/performance.py gate
ffmpeg -framerate 12 -i build/v9/gate%03d.png -frames:v 96 -c:v libx264 -pix_fmt yuv420p build/v9/gate.mp4
../../.local/v4-render/Scripts/python.exe art/performance_finish.py
node art/pack-performance.mjs
```

The editable source is build/v9/merchant-v9.blend plus art/office.py and the performance scripts. The first 96 frames are the eight-second proof. Additional camera moves and reaction poses yield 184 WebPs at 640 × 360, 3,454,200 bytes total. The story projects live HTML onto four exported laptop corners. Scroll position selects absolute frame and interface state. Reduced motion and small viewports use chapter samples. The proof contact sheet is build/v9/gates.jpg. The generated eight service photographs reinterpret the supplied board. The terminal comes from the earlier local desk scene. No reference panda imagery was used for motion.

The character uses custom surfaces, a skinned arm chain, baked targets, directional hair and facial shape keys. It is still stylized. The 12 fps CPU proof and 184 unique frames are short of 50–65 seconds of continuous acting. Screen sections hold or switch DOM states. No claim of production grooming, fully constrained body mechanics, physically simulated fabric, collision-free fingertips, polished cinematic focus pulls or smoothness on physical mobile GPUs. Further work needs a production facial and body rig, cloth and groom pass, contact review and higher-sample renders.

## Evidence and files

- Web changes in src/components/public/{focus,parts,cinema}.tsx, src/app/welcome/{cinema,focus}.css, src/app/welcome/[section]/page.tsx, src/lib/performance-plane.json, public/welcome/{performance,v9}, art/{performance.py,performance_finish.py,pack-performance.mjs}.
- Profile changes in src/app/onboarding/{actions.ts,form.tsx}, src/app/(console)/setup/page.tsx and repository src/nirantar/{api/app.py,onboarding/service.py}. Integration test in tests/integration/test_onboarding.py.
- Browser checks in apps/web/e2e/{film,focus-cases,v8-tour,v8-walkthrough,v8-merchant,v9-session,v9-public,v9-gallery}.mjs. Additional checks used focus-session, public-links, revenue-journey and recovery-surface. Build artifacts are local. Other pre-existing changes are preserved.
- Live providers, bank statements, outbound voice, model evaluation on merchant data and privileged operator access remain outside the verified boundary.

### Commands

```powershell
$env:NIRANTAR_NO_DOTENV='1'; .venv/Scripts/python.exe -m pytest tests/tenancy tests/integration/test_webhook_pipeline.py tests/integration/test_approvals.py tests/integration/test_checkout_concurrency.py tests/integration/test_oidc_identity.py tests/unit/test_mandate_retry_planner.py tests/unit/test_policy_engine.py tests/e2e/test_recovery_batch.py tests/e2e/test_checkout_recovery.py tests/e2e/test_mandate_retry.py tests/e2e/test_mandate_health.py tests/integration/test_focus_demo.py tests/integration/test_failure_history.py tests/e2e/test_payment_health.py tests/e2e/test_provider_retries.py tests/e2e/test_receivables.py tests/integration/test_onboarding.py tests/integration/test_bank_statement_api.py tests/integration/test_mcp_gateway.py tests/integration/test_api.py tests/integration/test_auth.py tests/unit/test_financial_proof.py tests/unit/test_bank_matching.py tests/unit/test_export_audit.py tests/unit/test_llm_gateway.py -k "not data_sync" --tb=short --disable-warnings -o addopts= -q *> apps/web/build/v9/backend.log
.venv/Scripts/ruff.exe check src/nirantar/api/app.py src/nirantar/onboarding/service.py tests/integration/test_onboarding.py
Set-Location apps/web
npm.cmd run lint
node_modules/.bin/tsc.cmd --noEmit
node --experimental-strip-types --test e2e/return-path.test.mjs e2e/settlements.test.mjs e2e/platform-access.test.mjs e2e/runtime.test.mjs
$env:PLAYWRIGHT_BROWSERS_PATH="$env:LOCALAPPDATA/ms-playwright"
# Only on a fresh isolated blank server
node e2e/v9-session.mjs --empty
# On the dedicated seeded demo and public server
foreach ($test in 'film','v8-tour','v8-walkthrough','v8-merchant','v9-session','focus-session','focus-cases','public-links','recovery-surface','revenue-journey','v9-public') { node "e2e/$test.mjs" }
node e2e/v9-gallery.mjs
```

211 selected Python tests passed, one live inference test skipped and the lake data sync case was excluded. The full repository test suite was not run. Nine Node tests passed. Build, ESLint, TypeScript and changed backend module Ruff checks passed. Browser results are in apps/web/build/v9. The independent gallery uses the adjacent review and v8 directories for route evidence and comparison.
