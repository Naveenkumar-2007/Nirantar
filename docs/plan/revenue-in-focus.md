# Revenue in Focus · review record

The 23-page strategy is a product proposal. It contains no provider credentials, validation results or acceptance records.

Sequence — repair hidden public content and composition, render and inspect the office proof, integrate film, exercise OIDC and onboarding, check seeded API workspaces and permissions, then verify outcomes and browser routes.

Gaps before implementation — entry animation hides below-fold sections, three static chapter images, no unknown-status selector, callback origin differs, no API listening, independent service activation unavailable, external adapters unverified.

|Route|Direct API references (including colocated components)|Scope|Local readiness|
|---|---|---|---|
|/agents|/v1/agents/activity|Tenant or signed identity|Partial|
|/approvals|/v1/approvals, /v1/me|Tenant or signed identity|Read path verified locally|
|/approvals/voice-claims|/v1/finance/voice-payment-claims|Tenant or signed identity|Partial|
|/assistant|Shared client or local UI|Tenant or signed identity|Read path verified locally|
|/audit|/v1/audit, /v1/audit/verify|Tenant or signed identity|Read path verified locally|
|/automations|/v1/learned, /v1/settings|Tenant or signed identity|Read path verified locally|
|/automations/templates|/v1/templates|Tenant or signed identity|Partial|
|/checkout-recovery|/v1/checkout-recovery, /v1/checkout-sessions, /v1/checkout/events|Tenant or signed identity|Read path verified locally|
|/compliance|/v1/compliance, /v1/compliance/policies|Tenant or signed identity|Partial|
|/connect/mcp|/v1/mcp/grants, /v1/mcp/requests/|Tenant or signed identity|Partial|
|/conversations|/v1/conversations, /v1/conversations/|Tenant or signed identity|Read path verified locally|
|/customers/[id]|/v1/customers/, /v1/plans|Tenant or signed identity|Partial|
|/customers|/v1/customers|Tenant or signed identity|Read path verified locally|
|/data|/v1/data/health, /v1/data/runs|Tenant or signed identity|Partial|
|/debits/[id]|/v1/debits/|Tenant or signed identity|Partial|
|/debits|/v1/debits|Tenant or signed identity|Read path verified locally|
|/experiments|/v1/experiments/, /v1/overview|Tenant or signed identity|Partial|
|/|/v1/automation, /v1/me, /v1/overview, /v1/today|Tenant or signed identity|Read path verified locally|
|/payment-health|/v1/payment-health|Tenant or signed identity|Read path verified locally|
|/plans|/v1/plans|Tenant or signed identity|Partial|
|/receivables|/v1/customers, /v1/invoices|Tenant or signed identity|Read path verified locally|
|/recovery/batches/[id]|/v1/recovery/batches/|Tenant or signed identity|Read path verified locally|
|/recovery|/v1/recovery/batches, /v1/recovery/queue, /v1/recovery/plan|Tenant or signed identity|Read path verified locally|
|/reports|/v1/recovery/failure-report|Tenant or signed identity|Read path verified locally|
|/retention|/v1/retention/overview|Tenant or signed identity|Read path verified locally|
|/services/[slug]|/v1/approvals, /v1/audit, /v1/automation, /v1/checkout-recovery, /v1/finance/settlements/bank-review, /v1/invoices, /v1/onboarding, /v1/payment-health, /v1/recovery/queue, /v1/retention/overview, /v1/settings, /v1/templates|Tenant or signed identity|Read path verified locally|
|/services|/v1/automation, /v1/checkout-recovery, /v1/finance/settlements/bank-review, /v1/invoices, /v1/onboarding, /v1/payment-health, /v1/recovery/queue, /v1/retention/overview|Tenant or signed identity|Read path verified locally|
|/settings|/v1/automation, /v1/me|Tenant or signed identity|Read path verified locally|
|/settings/team|/v1/team|Tenant or signed identity|Read path verified locally|
|/settlements|/v1/finance/settlements|Tenant or signed identity|Read path verified locally|
|/setup/events|/v1/events/dead-letters|Tenant or signed identity|Partial|
|/setup|/v1/onboarding|Tenant or signed identity|Read path verified locally|
|/choose-business|/v1/me|Tenant or signed identity|Read path verified locally|
|/demo|Shared client or local UI|Public or token|Sample|
|/login|/auth/login, /auth/callback, Keycloak|Public or token|Read path verified locally|
|/models/benchmarks|/v1/models|Operator|Partial|
|/models|/v1/ml/models|Operator|Partial|
|/onboarding|/v1/me, /v1/businesses|Tenant or signed identity|Read path verified locally|
|/pay/[token]|/v1/public/pay/|Public or token|Partial|
|/platform|/platform/dead-letters, /platform/health, /platform/tenants|Operator|Merchant denial verified, operator UI untested|
|/welcome/[section]|Static copy and local samples|Public or token|Sample|
|/welcome/demo|Shared client or local UI|Public or token|Sample|
|/welcome|Shared client or local UI|Public or token|Sample|
|/welcome/solutions/[industry]|Shared client or local UI|Public or token|Sample|

## Strategy coverage and evidence

Verified means a specified local path was exercised. The public example, real API running against synthetic data and merchant production outcomes are separate scopes. No external onboarding, provider charge, outreach, public deployment, revenue uplift or certification is asserted. The PDF's sections 1–4 are positioning and competitor discussion, not acceptance evidence.

|PDF sections|Implementation and evidence|Readiness and remaining gaps|
|---|---|---|
|5, 8, 11 · subscriptions and declines|Billing debits, provider payments, subscriptions and ops cases feed the tenant queue. The gateway previews policy. The operator launches through /v1/recovery/batches with AGENTS_OPERATE. RecoveryBatchWorkflow invokes RecoveryActivities, which use the scoped tool gateway. See batch preview and batch result in the gallery.|Verified locally with mock delivery and an intact audit. A provider retry window blocks batch selection. Missing timestamps on active provider-run subscriptions hold action. Cancelled, paused and completed subscriptions are suppressed. No claim of live delivery or of universal notification deduplication.|
|5 · checkout|Checkout events and sessions feed the funnel. CheckoutRecoveryWorkflow checks eligibility and stops on terminal state. The UI shows open and verified values separately.|Local route and workflow tests verified. External cart events and production continuation links unverified.|
|5 · invoices|The local seed creates SIM-50000 with the existing receivables service. A mock provider verifies capture before allocation and ledger posting. The test compares integer minor units. InvoiceChaseWorkflow and promises are separate from payment evidence.|Verified ₹50,000 principal, ₹20,000 allocated, ₹30,000 outstanding. Promise-to-pay is demonstrated in the lab. Full live dispute handling and chase delivery remain partial.|
|5 · mandates and health|Mandate cases feed the repair queue. MandateRepairWorkflow and PaymentHealthWorkflow use the existing worker registrations. See mandate retry, mandate health and payment health suites.|Local workflows tested. Provider reauthorization and production issuer coverage unverified.|
|5 · retention and reconciliation|Retention overview exposes available cohorts. Settlement snapshots and bank comparisons require separate evidence. Finance review may return 403 or have no saved records.|Partial. Cold start, review and bank statement API paths tested. No commercial churn validation, provider payout or real bank credit.|
|6, 12 · intelligence|The debit queue shows the M1 version when served or an empirical history source. The source of a failure estimate is displayed separately from policy. The overview retains existing holdout estimates and the insufficient-data state. MCP scope, approval lifecycle and API tests ran.|Partial. No new training, production serving evaluation, validated ROI, global drift or production inference claims. No LLM key in the demo.|
|7 · business setup|OIDC authorization code with PKCE, verified issuer and membership, /v1/me and role-scoped setup. Owner selection and planning, service checkboxes and tab-scoped progress. Real onboarding APIs use tenant admin permission for connectors. Demo hides provider credential entry.|Sign-in, registration form, reset form, required-field validation, and saved planning step verified. No account creation or password delivery tested. Independent activation and pause per service are missing. Business policy and automation are shared.|
|9, 10, 14 · discovery|Eight public pages, industry pages, case links, scroll sequence, sandbox, evidence choices and opt-out. See rendering constraints in [run instructions](focus-local.md).|Interactive sample only. 44 links checked. Server-backed demo requires the test identity. Speech uses available local voices, with text for missing languages. Assisted audit intake remains a self-service report entry.|
|11 · controls|Read calls use membership and tenant-scoped transactions. Approval decisions require a permitted reviewer. Tool, parameters, tenant, expiry and token reuse are checked server-side. Failed or denied actions do not establish money movement.|Local authorization, isolation, duplicate webhook, out-of-order events, approval and stop tests passed. External provider outages and all permutations of consent still require pilot acceptance.|
|13 · operators|/platform and /models use operator authorization. The platform key stays on the server. Health, tenant list and failed event views use separate admin endpoints.|Partial. Merchant 404 and platform API key checks verified. No authorized operator session was configured. Global workflow controls, organization billing, cost, credential and incident consoles remain incomplete.|
|15–18 · commercialization|Proposed terms and prices remain pending. Demo mode rejects configured live secrets. No live telephony or external intervention.|Blocked for production pending provider approval, merchant validation, contact permissions, signed policies, delivery acceptance and finance reconciliation. No production readiness certification.|

## Verification scope

The main V8 check passed 164 tests with the lake data-sync test deselected. 46 additional financial, export and gateway tests passed, with one live model check skipped. Nine Node tests passed. TypeScript, ESLint, the Next production build, changed Python module Ruff checks and Git whitespace checks passed. No full repository-wide acceptance run was performed. Playwright exercised 59 route and viewport combinations, plus public navigation, film, sample outcomes and protected operator denial. Performance of the V8 sequence on physical phones and slower networks is unmeasured. The role and navigation checks do not cover every possible action or every user role.

## Main files in this iteration

- Public layout and story in apps/web/src/components/public, apps/web/src/app/welcome and apps/web/public/welcome. Blender scene and proof in apps/web/art.
- Session handling in apps/web/src/app/auth, branding in apps/web/src/app/login and globals.css. Merchant review in apps/web/src/app/(console) including overview, services, setup, recovery and approvals.
- Backend in src/nirantar/recovery/queue.py, src/nirantar/payments/provider_retry.py and src/nirantar/demo/receivable.py. No schema changes needed.
- Repeatable launch in scripts/focus_local.py and apps/web/scripts/focus-local.mjs. Browser checks in apps/web/e2e and backend coverage in tests/integration/test_failure_history.py and test_focus_demo.py.
- Reference guidance from [OpenAI model prompting](https://developers.openai.com/api/docs/guides/latest-model) and [Physics Museum](https://developers.openai.com/showcase/physics-museum). The office scene uses original geometry with camera and character poses sampled against a shared clock.
