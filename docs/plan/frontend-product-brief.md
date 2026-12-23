# Nirantar | Product and frontend brief

22 December 2026. Source review of fa1cc19 with local changes. An implementation inventory for design handoff. The platform is pre-pilot. No live merchant results are available.

## Business and customer

Nirantar helps revenue operations and finance teams discover unpaid obligations, choose permitted follow-up, and trace each outcome to payment evidence. Start with recurring INR subscriptions for gyms, membership services and SaaS businesses. The merchant remains the seller and the connected provider handles the payment. A second audience is finance teams managing overdue B2B invoices.

Start with an authorised read-only failed-payment audit. Return eligible exposure, excluded items and reasons, failure breakdown, proposed actions and a separate list of records missing evidence. Do not send messages or retry debits in the audit. Next offer a small, consented assisted-recovery pilot with a holdout, limits, designated approver and stop control. Self-service paid subscriptions for Nirantar have not been launched.

## Proposed public navigation

| Group | Destinations |
|---|---|
| Product | Overview, how recovery works, decision support, payment health, operations and reconciliation |
| Solutions | Recurring payments, payment failures, checkout, receivables, mandates, gateway incidents |
| Integrations | Payments, communications, banking and connection requirements by provider |
| Developers | API reference, event ingestion, sandbox instructions, MCP permissions and A2A scope |
| Security | Business isolation, customer preferences, approvals, evidence and open assurance work |
| Pilot access | Eligibility, scope, limits, provider charges, contact and onboarding requirements |
| Actions | Try demo, sign in, register via the identity provider |
| Footer | About, contact, privacy and terms summaries, documentation and support |

Keep the story short. Explain the problem, show a case, show a stop condition, show the evidence, then offer the demo or an audit. No real totals, partner endorsements or accuracy claims without evidence.

## Navigation after login

- Merchant operations opens on today's priorities. Prioritise queue, customer, debit, recommended action, policy checks, approval and case timeline. Make stop, escalate and verify accessible from context.
- Finance opens on receivables, reported payments, provider captures, unmatched settlements, bank evidence and exports. Distinguish amounts due, paid, refunded, disputed and still outstanding.
- Intelligence covers agent activity, models, data quality, experiments, incident health and the grounded policy assistant. Include provenance, time window, model version, fallback and coverage on any score.
- Business settings cover setup, team and roles, gateway, templates, policies, integrations, automation controls and tool grants. A merchant plan is what the merchant sells to its customers.
- Platform administration is a separately authorised operator view. Current operations are primarily read-only health, tenants and dead-letter records. Do not make platform keys available to a merchant administrator.
- The payer opens a scoped payment link, checks merchant, plan and amount, and continues to the provider. Show pending until provider verification. Remove bank-confirmation wording from paid receipts unless independently evidenced.
- The demo requires no account. Show synthetic examples explicitly. Never accept real payment credentials, addresses or phone numbers. Preserve opt-out, decline, hold and approval branches.

## Decision and evidence rules

| Stage | Show | Hold or stop |
|---|---|---|
| Detect | Signed event or imported obligation, source, original amount and currency | Duplicate, conflicting identity or invalid event |
| Diagnose | Failure category, attempt history, latest payment evidence | Unknown processor outcome requires a status check |
| Decide | Recommended action, alternative, evidence, score source if available | Insufficient evidence falls back to rules or review |
| Validate | Consent, channel, timing, limits and approval state | Wrong number, opt-out, dispute, expired authority or pause |
| Execute | Tool request, provider response and callback state | A timeout is an unknown result. Check before retrying |
| Verify | Verified capture, refund adjustments, provider settlement and bank match as separate fields | A customer promise, submitted form or successful link creation cannot prove receipt |
| Learn | Eligible cohort, verified payment rate, cost and comparison group | No attribution without comparable baseline evidence |

Example A. A 2,499 INR renewal fails for insufficient funds. Block an immediate debit, offer an authorised reminder, verify a subsequent matching provider capture and stop reminders. The case may close while provider settlement and independent bank evidence remain pending.

Example B. A 50,000 INR invoice receives a verified 20,000 INR allocation. Keep 30,000 INR outstanding. Record the customer's promise without adding a payment. Hold disputed amounts for a reviewer.

## Implementation map

Python 3.12, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL, Redis, Redpanda, Temporal and object storage support the API, durable work and evidence. LangGraph coordinates decisions. MCP, A2A, structured model calls and retrieval have scoped access and fallback paths. The per-business model catalog covers debit failure, churn within 60 days and churn reason. Additional forecasting, risk and intervention research does not establish merchant performance. The web application uses Next.js App Router, React, TypeScript, Tailwind, shared components and Three.js. See pyproject.toml and apps/web/package.json for specific dependencies.

Backend checks include signed ingestion, queue and batch processing, provider verification, invoice allocation, retries, disputes, consent, ledger integrity, holdouts, RLS, backups and restore. The managed stack was offline at review. External onboarding, communication acceptance, independent voice tests, two provider settlement exceptions, bank credit evidence and first merchant evaluation remain outstanding.

## Existing Next.js route inventory

Paths below are discovered from the local source. The existence of a route does not prove access, runtime readiness or successful external actions.

- `/agents`
- `/approvals`
- `/approvals/voice-claims`
- `/assistant`
- `/audit`
- `/automations`
- `/automations/templates`
- `/checkout-recovery`
- `/compliance`
- `/connect/mcp`
- `/conversations`
- `/customers/[id]`
- `/customers`
- `/data`
- `/debits/[id]`
- `/debits`
- `/experiments`
- `/models/benchmarks`
- `/models`
- `/`
- `/payment-health`
- `/plans`
- `/platform`
- `/receivables`
- `/recovery/batches/[id]`
- `/recovery`
- `/retention`
- `/settings`
- `/settings/team`
- `/settlements`
- `/setup`
- `/choose-business`
- `/login`
- `/onboarding`
- `/pay/[token]`
- `/welcome/[section]`
- `/welcome/demo`
- `/welcome`

The /welcome/[section] route resolves the following page definitions.

- `/welcome/product`
- `/welcome/workforce`
- `/welcome/intelligence`
- `/welcome/health`
- `/welcome/about`
- `/welcome/privacy`
- `/welcome/terms`
- `/welcome/api`
- `/welcome/solutions`
- `/welcome/subscriptions`
- `/welcome/checkout`
- `/welcome/invoices`
- `/welcome/payments`
- `/welcome/integrations`
- `/welcome/security`
- `/welcome/pricing`
- `/welcome/docs`
- `/welcome/contact`

## Backend route appendix

Static inventory of literal Python route decorators in src/nirantar/api. Includes privileged operations. Mounted services, generated routes and provider contracts may be separate. Check the running OpenAPI document, required permissions and business scope before wiring a screen. This appendix grants no permission to invoke an endpoint.

| Method | Declared path | Source |
|---|---|---|
| POST | `/consent` | `src/nirantar/api/setu_routes.py` |
| POST | `/consents` | `src/nirantar/api/setu_routes.py` |
| POST | `/consents/revocation-status` | `src/nirantar/api/setu_routes.py` |
| POST | `/consents/revoke` | `src/nirantar/api/setu_routes.py` |
| POST | `/consents/status` | `src/nirantar/api/setu_routes.py` |
| GET | `/health` | `src/nirantar/api/app.py` |
| GET | `/platform/dead-letters` | `src/nirantar/api/app.py` |
| GET | `/platform/health` | `src/nirantar/api/app.py` |
| GET | `/platform/tenants` | `src/nirantar/api/app.py` |
| GET | `/ready` | `src/nirantar/api/app.py` |
| POST | `/reconcile` | `src/nirantar/api/setu_routes.py` |
| POST | `/sessions` | `src/nirantar/api/setu_routes.py` |
| POST | `/sessions/credits` | `src/nirantar/api/setu_routes.py` |
| GET | `/v1/a2a/partners` | `src/nirantar/api/app.py` |
| POST | `/v1/a2a/partners` | `src/nirantar/api/app.py` |
| DELETE | `/v1/a2a/partners/{principal_id}` | `src/nirantar/api/app.py` |
| GET | `/v1/actions/uncertain` | `src/nirantar/api/app.py` |
| POST | `/v1/actions/{action_id}/resolve` | `src/nirantar/api/app.py` |
| GET | `/v1/agents/activity` | `src/nirantar/api/app.py` |
| GET | `/v1/ai/usage` | `src/nirantar/api/app.py` |
| GET | `/v1/approvals` | `src/nirantar/api/app.py` |
| POST | `/v1/approvals/{approval_id}/decide` | `src/nirantar/api/app.py` |
| POST | `/v1/assistant/ask` | `src/nirantar/api/app.py` |
| GET | `/v1/audit` | `src/nirantar/api/app.py` |
| GET | `/v1/audit/verify` | `src/nirantar/api/app.py` |
| GET | `/v1/automation` | `src/nirantar/api/automation_routes.py` |
| POST | `/v1/automation/pause` | `src/nirantar/api/automation_routes.py` |
| POST | `/v1/automation/resume` | `src/nirantar/api/automation_routes.py` |
| POST | `/v1/businesses` | `src/nirantar/api/app.py` |
| GET | `/v1/cases` | `src/nirantar/api/app.py` |
| POST | `/v1/cases/{case_id}/assign` | `src/nirantar/api/app.py` |
| POST | `/v1/cases/{case_id}/release-contact-hold` | `src/nirantar/api/app.py` |
| GET | `/v1/checkout-recovery` | `src/nirantar/api/checkout_routes.py` |
| GET | `/v1/checkout-sessions` | `src/nirantar/api/checkout_routes.py` |
| GET | `/v1/checkout-sessions/{session_id}` | `src/nirantar/api/checkout_routes.py` |
| POST | `/v1/checkout/events` | `src/nirantar/api/checkout_routes.py` |
| GET | `/v1/compliance` | `src/nirantar/api/app.py` |
| GET | `/v1/compliance/policies` | `src/nirantar/api/app.py` |
| GET | `/v1/conversations` | `src/nirantar/api/app.py` |
| GET | `/v1/conversations/{customer_id}` | `src/nirantar/api/app.py` |
| POST | `/v1/conversations/{customer_id}/reply` | `src/nirantar/api/app.py` |
| POST | `/v1/copilot/ask` | `src/nirantar/api/app.py` |
| GET | `/v1/customers` | `src/nirantar/api/app.py` |
| POST | `/v1/customers` | `src/nirantar/api/app.py` |
| POST | `/v1/customers/import` | `src/nirantar/api/app.py` |
| GET | `/v1/customers/{customer_id}` | `src/nirantar/api/app.py` |
| GET | `/v1/data/health` | `src/nirantar/api/app.py` |
| GET | `/v1/data/runs` | `src/nirantar/api/app.py` |
| POST | `/v1/data/sync` | `src/nirantar/api/app.py` |
| GET | `/v1/debits` | `src/nirantar/api/app.py` |
| GET | `/v1/debits/{debit_id}` | `src/nirantar/api/app.py` |
| POST | `/v1/debits/{debit_id}/payment-request` | `src/nirantar/api/app.py` |
| GET | `/v1/events/dead-letters` | `src/nirantar/api/app.py` |
| POST | `/v1/events/dead-letters/{event_id}/replay` | `src/nirantar/api/app.py` |
| GET | `/v1/experiments/{experiment_id}` | `src/nirantar/api/app.py` |
| POST | `/v1/finance/payments/{payment_id}/recheck` | `src/nirantar/api/app.py` |
| GET | `/v1/finance/settlements` | `src/nirantar/api/app.py` |
| GET | `/v1/finance/settlements/bank-review` | `src/nirantar/api/app.py` |
| POST | `/v1/finance/settlements/snapshots` | `src/nirantar/api/app.py` |
| GET | `/v1/finance/settlements/snapshots/{snapshot_id}` | `src/nirantar/api/app.py` |
| GET | `/v1/finance/settlements/snapshots/{snapshot_id}/bank-comparisons` | `src/nirantar/api/app.py` |
| POST | `/v1/finance/settlements/snapshots/{snapshot_id}/match-bank` | `src/nirantar/api/app.py` |
| GET | `/v1/finance/voice-payment-claims` | `src/nirantar/api/app.py` |
| GET | `/v1/invoices` | `src/nirantar/api/app.py` |
| POST | `/v1/invoices` | `src/nirantar/api/app.py` |
| GET | `/v1/invoices/{invoice_id}` | `src/nirantar/api/app.py` |
| POST | `/v1/invoices/{invoice_id}/dispute` | `src/nirantar/api/app.py` |
| POST | `/v1/invoices/{invoice_id}/resolve` | `src/nirantar/api/app.py` |
| POST | `/v1/invoices/{invoice_id}/send` | `src/nirantar/api/app.py` |
| POST | `/v1/invoices/{invoice_id}/write-off` | `src/nirantar/api/app.py` |
| GET | `/v1/learned` | `src/nirantar/api/app.py` |
| POST | `/v1/learned/refresh` | `src/nirantar/api/app.py` |
| GET | `/v1/mcp/grants` | `src/nirantar/api/app.py` |
| DELETE | `/v1/mcp/grants/{grant_id}` | `src/nirantar/api/app.py` |
| GET | `/v1/mcp/requests/{request_id}` | `src/nirantar/api/app.py` |
| POST | `/v1/mcp/requests/{request_id}/decide` | `src/nirantar/api/app.py` |
| GET | `/v1/me` | `src/nirantar/api/app.py` |
| GET | `/v1/ml/models` | `src/nirantar/api/app.py` |
| POST | `/v1/ml/models/{version}/retire` | `src/nirantar/api/app.py` |
| POST | `/v1/ml/train` | `src/nirantar/api/app.py` |
| GET | `/v1/models` | `src/nirantar/api/app.py` |
| GET | `/v1/onboarding` | `src/nirantar/api/app.py` |
| POST | `/v1/onboarding/import` | `src/nirantar/api/app.py` |
| POST | `/v1/onboarding/razorpay` | `src/nirantar/api/app.py` |
| GET | `/v1/overpayments` | `src/nirantar/api/automation_routes.py` |
| POST | `/v1/overpayments/{case_id}/refund` | `src/nirantar/api/automation_routes.py` |
| GET | `/v1/overview` | `src/nirantar/api/app.py` |
| GET | `/v1/payment-health` | `src/nirantar/api/app.py` |
| POST | `/v1/payments/check` | `src/nirantar/api/app.py` |
| GET | `/v1/plans` | `src/nirantar/api/app.py` |
| POST | `/v1/plans` | `src/nirantar/api/app.py` |
| GET | `/v1/public/pay/{token}` | `src/nirantar/api/app.py` |
| POST | `/v1/public/pay/{token}/confirm` | `src/nirantar/api/app.py` |
| GET | `/v1/recovery/batches` | `src/nirantar/api/app.py` |
| POST | `/v1/recovery/batches` | `src/nirantar/api/app.py` |
| GET | `/v1/recovery/batches/{batch_id}` | `src/nirantar/api/app.py` |
| POST | `/v1/recovery/batches/{batch_id}/costs` | `src/nirantar/api/app.py` |
| GET | `/v1/recovery/batches/{batch_id}/export.csv` | `src/nirantar/api/app.py` |
| POST | `/v1/recovery/batches/{batch_id}/stop` | `src/nirantar/api/app.py` |
| GET | `/v1/recovery/failure-report` | `src/nirantar/api/app.py` |
| POST | `/v1/recovery/plan` | `src/nirantar/api/app.py` |
| GET | `/v1/recovery/queue` | `src/nirantar/api/app.py` |
| GET | `/v1/retention/overview` | `src/nirantar/api/app.py` |
| POST | `/v1/retention/refresh` | `src/nirantar/api/app.py` |
| GET | `/v1/settings` | `src/nirantar/api/app.py` |
| PUT | `/v1/settings/{namespace}` | `src/nirantar/api/app.py` |
| GET | `/v1/settings/{namespace}/history` | `src/nirantar/api/app.py` |
| POST | `/v1/subscriptions` | `src/nirantar/api/app.py` |
| POST | `/v1/subscriptions/{subscription_id}/cancel` | `src/nirantar/api/app.py` |
| GET | `/v1/team` | `src/nirantar/api/app.py` |
| GET | `/v1/team/api-keys` | `src/nirantar/api/app.py` |
| DELETE | `/v1/team/api-keys/{key_id}` | `src/nirantar/api/app.py` |
| POST | `/v1/team/api-keys/{key_id}/rotate` | `src/nirantar/api/app.py` |
| POST | `/v1/team/invites` | `src/nirantar/api/app.py` |
| DELETE | `/v1/team/invites/{invite_id}` | `src/nirantar/api/app.py` |
| DELETE | `/v1/team/members/{user_sub}` | `src/nirantar/api/app.py` |
| GET | `/v1/templates` | `src/nirantar/api/app.py` |
| POST | `/v1/templates` | `src/nirantar/api/app.py` |
| POST | `/v1/templates/{key}/{language}/{version}/decide` | `src/nirantar/api/app.py` |
| GET | `/v1/today` | `src/nirantar/api/app.py` |
| GET | `/version` | `src/nirantar/api/app.py` |
| GET | `/voice/softphone` | `src/nirantar/api/app.py` |
| POST | `/webhooks/exotel-sms/{tenant_id}` | `src/nirantar/api/app.py` |
| POST | `/webhooks/exotel/{tenant_id}` | `src/nirantar/api/app.py` |
| GET | `/webhooks/whatsapp` | `src/nirantar/api/app.py` |
| POST | `/webhooks/whatsapp` | `src/nirantar/api/app.py` |
| POST | `/webhooks/{provider_name}/{tenant_id}` | `src/nirantar/api/app.py` |

## Evidence and release gates

- [Delivery checklist](product-delivery-inventory.md)
- [Backend test and load reports](production-acceptance.md)
- [Merchant pilot protocol](first-merchant-pilot.md)
- [Provider and voice evidence](../integrations/acceptance-2026-12-20.md)
- [Web checks and release procedure](../../apps/web/WORKFORCE.md)
