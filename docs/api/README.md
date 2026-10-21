# Nirantar API

FastAPI. The OpenAPI schema is served at `/docs` (Swagger UI) and `/openapi.json` outside production.

## Who can call what

| Surface | Reached from | Authentication |
|---|---|---|
| `/v1/*` merchant API | the web server on the private network, or your servers through a reverse proxy you control | `Authorization: Bearer <OIDC access token>` (people) or `Bearer <API key>` (services) |
| `/v1/public/pay/{token}` | customers (the pay page) | the signed, unguessable token; a confirmation must carry the provider's signature |
| `/webhooks/*` | Razorpay, Meta (WhatsApp), Exotel | provider signature (Razorpay, WhatsApp) or a per-tenant scope; every event is stored once |
| `/voice/exotel` (WebSocket) | Exotel Voicebot | a signed call token; any other stream is closed with code 1008 |
| `/health`, `/ready`, `/version` | load balancers, CI smoke tests | none (no data) |
| `/platform/*` | the platform operator | `X-Platform-Key` |

Every `/v1` request runs inside the caller's tenant: Postgres row-level security filters every query, so a key for one
business cannot read another's data even if a query forgets a filter.

### Roles (per business)

| Role | Can |
|---|---|
| `viewer` | read dashboards, customers, payments, models |
| `ops_analyst` | + create and change customers, subscriptions, invoices |
| `finance_approver` | read + decide approvals (maker-checker) + read the audit trail |
| `compliance_officer` | read + tighten policy + operate agents + read the audit trail |
| `owner` | everything except the service-only permissions |
| `checkout_ingest` | **only** `POST /v1/checkout/events` — the key you put in your store's server |

Money-moving writes are authenticated, authorised, validated, idempotent and audited. Agents never call the API: they
act through the tool gateway.

## Endpoints

**Overview and today:** `GET /v1/overview`, `GET /v1/today`, `GET /v1/payment-health`.

**Customers and billing:**
- Customers: `GET|POST /v1/customers`, `POST /v1/customers/import` (CSV, with a dry run), `GET /v1/customers/{id}`
  (the customer 360).
- Plans and subscriptions: `GET|POST /v1/plans`, `POST /v1/subscriptions`, `POST /v1/subscriptions/{id}/cancel`.
- Debits: `GET /v1/debits`, `GET /v1/debits/{id}`, `POST /v1/debits/{id}/payment-request`,
  `POST /v1/payments/check`.

**Receivables:** `GET|POST /v1/invoices`, `GET /v1/invoices/{id}`, and for one invoice
`POST /v1/invoices/{id}/send | dispute | resolve | write-off`.

**Checkout recovery:**
- `POST /v1/checkout/events` takes an event: `{event_id, type, checkout_ref, at, amount_rupees, items, customer,
  failure_code, provider, provider_order_id}`.
  - `type` is one of `initiated`, `payment_page`, `payment_failed`, `paid`, `expired`.
  - Idempotent on `event_id`. The first event must carry the amount, and future-dated events are refused.
- `GET /v1/checkout-recovery?days=30` returns the funnel, the causes, verified value and the uplift against the
  holdout.
- `GET /v1/checkout-sessions` lists checkouts; `GET /v1/checkout-sessions/{id}` returns one with its events, steps
  and links.

**Recovery:** `GET /v1/recovery/queue`, `POST /v1/recovery/plan` (a dry run with policy previews),
`GET|POST /v1/recovery/batches`, `GET /v1/recovery/batches/{id}`, `POST /v1/recovery/batches/{id}/stop`.

**Conversations:** `GET /v1/conversations`, `GET /v1/conversations/{customer_id}`,
`POST /v1/conversations/{customer_id}/reply` (an operator reply, through the same policy gate).

**Governance:**
- `GET /v1/approvals`, `POST /v1/approvals/{id}/decide`
- `GET /v1/audit`, `GET /v1/audit/verify` (checks the hash chain)
- `GET /v1/compliance`, `GET /v1/compliance/policies`, `GET /v1/agents/activity`
- `GET /v1/settings`, `PUT /v1/settings/{namespace}` (versioned; a change can only tighten platform defaults),
  `GET /v1/settings/{namespace}/history`
- `GET|POST /v1/templates`, `POST /v1/templates/{key}/{language}/{version}/decide` (maker-checker)

**Team and identity:** `GET /v1/me`, `POST /v1/businesses`, `GET /v1/team`, `POST /v1/team/invites`.

**Models and data:** `GET /v1/models`, `GET /v1/ml/models`, `POST /v1/ml/train`, `GET /v1/data/health`,
`POST /v1/data/sync`.

**Probes:**
- `GET /health`: the process is up and the database answers.
- `GET /ready`: 503 until the database is migrated to this build's head.
- `GET /version`: build, environment, migration and demo flag.

## Errors and limits

- `401` (no or invalid credentials), `403` (role lacks the permission), `404`, `409` (an idempotency or version
  conflict), `422` (validation, with the reason), `429` (rate limited, with `Retry-After`).
- Every response carries `x-request-id`; send your own to correlate across systems.
- Request bodies are capped at 2 MB at the edge.
