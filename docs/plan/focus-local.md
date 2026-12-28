# Revenue in Focus

## Local setup

This is the isolated review environment. The public site runs at [127.0.0.1:3459/welcome](http://127.0.0.1:3459/welcome), the interactive sample at [/welcome/demo](http://127.0.0.1:3459/welcome/demo), the merchant app at [localhost:3010](http://localhost:3010/) and the FastAPI readiness probe at [127.0.0.1:18086/ready](http://127.0.0.1:18086/ready). Use localhost for the merchant app because that is the dashboard origin registered with the local realm.

Use the existing local Docker Compose services, Python 3.12 virtual environment, Node 22.21 and installed web dependencies. The local Keycloak realm must contain the configured E2E client and test user. Use the local test credentials identified by NIRANTAR_E2E_USER and NIRANTAR_E2E_USER_PASSWORD in the root .env, never a merchant password. No credentials belong in screenshots or shared documentation. The local dashboard client settings come from apps/web/.env.local.

The servers are already running. For a clean restart stop only these review processes first. Run from repository root in separate PowerShell terminals. The first command creates a fresh PostgreSQL database and random keys on each start, applies Alembic migrations and seeds a synthetic tenant. It leaves earlier databases untouched. The demo uses mock payments, a mock communication sink, Redis database 14, and its own Temporal task queue on the local development cluster. It does not schedule global sweeps or start a production event bridge.

```powershell
docker compose up -d postgres redis temporal keycloak
.venv/Scripts/python.exe scripts/focus_local.py
```

Wait for the API readiness probe to report ready. Build once in the second terminal. Stop both web processes before rebuilding because the standalone output is locked while in use on Windows.

```powershell
Set-Location apps/web
npm.cmd run build
node scripts/focus-local.mjs
```

After the merchant app starts, open a third terminal for the public origin.

```powershell
Set-Location apps/web
node scripts/focus-local.mjs --public
```

Sign in through the public page. The flow switches to the configured origin before setting the encrypted authorization flow cookie. The dashboard launcher checks the demo API and local identity configuration before startup and clears platform and tenant keys. The merchant cannot enter platform administration. Use the normal operator deployment configuration with an authorized issuer, subject and platform key to review the administrator experience.

## Walkthrough

1. In the public command centre open the renewal. Advance past the scheduled provider retry, review consent, simulate approval, then select the customer response. Compare the provider confirmation, transfer and unmatched bank credit. The public lab uses deterministic browser state. Reset clears it.
2. Scroll below the hero. Scroll back to revisit the same evidence. The nine keyboard buttons jump to individual scenes. A reduced-motion or narrow screen uses still checkpoints. Voice preview is opt-in and uses local speech synthesis with a transcript if the device has no matching voice. No call is placed.
3. Sign in as the local test user. Check the demo banner. The API-backed business is Chai Club, distinct from Evergreen Fitness in the public lab. Open Invoices and inspect SIM-50000. The allocation is recorded through the invoice ledger with a confirmed mock capture.
4. In Recovery Centre select stalled items and preview the policy decisions. Preview has no sending side effect. The isolated worker can execute synthetic batches. The batch report separates attempts, delivery, attributed captures, settlement, bank evidence and the audit chain.
5. Choose Services and plan setup. Service selection and step progress stay in this browser tab for this identity and business. Use the linked authenticated setup, policy, approval and team actions for durable changes. Planning cannot activate a service.

## Verification

Use the installed Playwright Chromium browser. Run these from apps/web with the review servers running.

```powershell
npm.cmd run lint
node_modules/.bin/tsc.cmd --noEmit
node --experimental-strip-types --test e2e/return-path.test.mjs e2e/settlements.test.mjs e2e/platform-access.test.mjs e2e/runtime.test.mjs
node e2e/recovery-surface.mjs
node e2e/revenue-journey.mjs
node e2e/focus-cases.mjs
node e2e/public-links.mjs
node e2e/film.mjs
node e2e/focus-session.mjs
```

For the synthetic worker exercise use `node e2e/focus-session.mjs --exercise-worker` with a fresh seed during the permitted contact window. This adds and stops one sample batch. Policy can deny all reminders outside the window. The read-only tests and browser fixtures do not prove that live connectors work.

Backend suites run from the repository root with the repository's dedicated test database. Run in a new terminal without a DATABASE_URL override.

```powershell
$env:NIRANTAR_NO_DOTENV='1'
.venv/Scripts/python.exe -m pytest tests/tenancy tests/integration/test_webhook_pipeline.py tests/integration/test_approvals.py tests/integration/test_checkout_concurrency.py tests/integration/test_oidc_identity.py tests/unit/test_mandate_retry_planner.py tests/unit/test_policy_engine.py
.venv/Scripts/python.exe -m pytest tests/e2e/test_recovery_batch.py tests/e2e/test_checkout_recovery.py tests/e2e/test_mandate_retry.py tests/e2e/test_mandate_health.py tests/integration/test_focus_demo.py tests/integration/test_failure_history.py
.venv/Scripts/python.exe -m pytest tests/e2e/test_payment_health.py tests/e2e/test_provider_retries.py tests/e2e/test_receivables.py tests/integration/test_onboarding.py tests/integration/test_bank_statement_api.py tests/integration/test_mcp_gateway.py
.venv/Scripts/python.exe -m pytest tests/integration/test_api.py tests/integration/test_auth.py -k "not data_sync"
```

## Scroll scene and recording

Run from apps/web with Python 3.11 and bpy 4.5.3 in the separate rendering environment. The web build uses the committed frame set directly. Re-rendering is optional.

```powershell
../../.local/v4-render/Scripts/python.exe art/studio.py master
node art/pack.mjs
```

The 97 camera samples in art/dolly.json came from the supplied Nirantar-Laptop-Dolly.blend. To extract again with the original in Downloads, pass extract instead of master. The master script reuses office.py for the set, retargets the camera trajectory, keys the new character and writes build/v6/Nirantar-Studio.blend, 128 Cycles frames and src/lib/screen-plane.json. Rebuild Next after changing either the frames or projected coordinates.

The 800 × 450 WebP frames total 2,729,372 bytes. The canvas draws the rendered frames. A CSS perspective matrix maps live HTML to the laptop corners. The public site does not load the reference video. For an expression-only update, run the renderer with portrait and then node art/pack.mjs --portrait. The V8 Blender source is build/v6/Nirantar-V8.blend. The responsive and reduced-motion versions use selected keyframes. No camera support is needed from the visitor's device.

With the production demo running, run node e2e/film.mjs --proof for a short recorded wheel interaction. Run node e2e/film.mjs for the full forward and reverse test. The files in build/v8 contain the raw browser recordings, screenshots and JSON checkpoints. The MP4s are local review exports only.

The panda is a custom procedural substitute with keyed parts, strand fur and simple facial animation. It remains stylized. The rig lacks continuous skin deformation, cloth simulation and a production facial system. The over-shoulder and expression angles use cuts. Setup and the later decision/evidence sequences use HTML inserts. This is a deterministic illustration of a merchant journey. Registration, approvals, provider contact and bank events shown in the story have no external side effects.
