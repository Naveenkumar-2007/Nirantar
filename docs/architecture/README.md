# Architecture

## Runtime components

```mermaid
flowchart TB
  subgraph Edge["Edge (Caddy, TLS)"]
    APP["app.&lt;domain&gt;: web console + /pay"]
    APIH["api.&lt;domain&gt;: /webhooks, /voice, probes"]
    AUTH["auth.&lt;domain&gt;: Keycloak"]
  end
  APP --> WEB["web (Next.js, server components)"]
  WEB -- "private network" --> API["api (FastAPI)"]
  APIH --> API
  API --> PG[("Postgres 16: RLS per tenant, ledger, audit, outbox")]
  SVC["services: Temporal worker, outbox relay, event bridge"] --> PG
  PG -- "outbox relay" --> RP[("Redpanda")]
  RP -- "event bridge" --> T["Temporal"]
  T --> SVC
  SVC --> RD[("Redis: online features, dedupe")]
  SVC --> S3[("S3-compatible object store: evidence")]
  SVC -- "tool gateway" --> RZ["Razorpay"]
  SVC -- "tool gateway" --> WA["WhatsApp Cloud API"]
  SVC -- "tool gateway" --> EX["Exotel + Sarvam"]
```

| Process | Role | Scales by |
|---|---|---|
| `api` | HTTP API, webhook ingress (verify, store once), pay page confirmation, Exotel voice gateway | replicas behind Caddy |
| `services` | the Temporal worker (all workflows and activities), the outbox → Redpanda relay, the Redpanda → Temporal event bridge, and a health endpoint | replicas (Temporal distributes work) |
| `web` | the console and the customer pay page; calls the API server-side only | replicas |
| `migrate` | `alembic upgrade head`; runs once before the API and services start | — |

## The money path

1. A provider event arrives at `/webhooks/{provider}/{tenant}`.
   - The signature is verified and the raw event is stored once; a replay is a no-op.
   - It is processed in the same request when possible, otherwise by reconciliation.
2. Processing maps the payment to its subject: debit, invoice or statement, checkout, or offer.
3. Captured money is **re-fetched from the provider** (`verify_capture`) and booked once in the double-entry ledger.
4. Domain events go through the outbox (in the same transaction as the state change) to Redpanda, then to the event
   bridge, which starts or signals the subject's workflow.
5. The workflow supervises the subject's recovery. Specialists act only through the tool gateway:
   - scope → schema → dedupe and lease (one execution per idempotency key) → policy → approval → execute → audit.
6. If a webhook is missed, reconciliation polls the provider: payment links, orders, and mandate charge attempts.

## Supervision

There is one durable workflow per subject. ADR-0030 explains why there is no LLM router.

| Subject | Workflow | Specialists |
|---|---|---|
| A scheduled debit | `DebitCycleWorkflow` | debit strategist, failure triage, retry sequencer, conductor (contact arbiter, conversation), promises, verifier |
| An invoice | `InvoiceChaseWorkflow` | receivables agent (statements, final notice with approval) |
| A checkout | `CheckoutRecoveryWorkflow` | checkout agent |
| A recovery batch | `RecoveryBatchWorkflow` | the same tools as the agents, with a holdout |
| Bank health | `PaymentHealthWorkflow` | BOCPD detector, post-outage retry links |
| Mandates, disputes, win-back, onboarding, reconciliation | their own workflows | mandate doctor, dispute defender, revival agent |

## Data model (main tables)

| Schema | Tables |
|---|---|
| `core` | tenants, provider accounts, payment incidents |
| `billing` | customers (PII encrypted), plans, subscriptions, mandates, debits, debit attempts, payments, payment requests, payment allocations, invoices, checkout sessions, offers |
| `ops` | cases, actions (every tool call: decision, approval, result), approvals, contacts, invoice and checkout chases, checkout events, calls |
| `ledger` | accounts, entries, lines (double entry, idempotent keys) |
| `experiments` | experiments, assignments, exposures, outcomes |
| `audit` | the hash-chained record of every action |
| `events` | outbox, raw provider events, dead letters |
| `config` | versioned settings, templates (maker-checker), WhatsApp template status |

Every tenant table has `FORCE ROW LEVEL SECURITY`; the application role cannot bypass it.

## Observability

- **Structured JSON logs** (structlog), with request IDs on every response (`x-request-id`) and response time
  (`x-response-ms`).
- **Correlation IDs:** workflow IDs encode the subject (`checkout:<tenant>:<session>`), and actions carry
  `action_id`, `case_id` and the agent.
- **Probes:** `/health`, `/ready` (migrations at head) and `/version`. The services process has its own `/health`,
  with per-component heartbeats and restart counts.
- **Platform health** (`/platform/health`): queue depth, dead letters, relay lag and workflow failures.
- **Recovery success:** `/v1/overview`, `/v1/checkout-recovery` and recovery batches, all against holdouts.
