# Nirantar

[Windows workspace with local Keycloak sign-in](docs/deployment/windows-review.md) · For fictional business data only.

**V1 sandbox** · [Demo walkthrough, private setup, tests and rollback](docs/deployment/v1.md). The public sandbox evaluates synthetic cases only. Merchant accounts, admin, real payments and messaging are disabled there. The product description below covers the broader architecture.

**Revenue recovery you can prove.** Nirantar (निरंतर, "continuous") finds the revenue a business is losing —
failed subscription and UPI AutoPay payments, abandoned checkouts, overdue invoices, broken payment promises —
diagnoses why, and recovers it with one well-timed, compliant WhatsApp message or voice call in the customer's
language. Only money the payment provider confirms is counted, and a randomised holdout shows what Nirantar added.

[![ci](https://github.com/Naveenkumar-2007/Nirantar/actions/workflows/ci.yml/badge.svg)](https://github.com/Naveenkumar-2007/Nirantar/actions/workflows/ci.yml)

## What it does

| Recovery line | How |
|---|---|
| **Failed recurring payments** | Due-date collection by payment link or mandate; failure triage; reason-aware mandate retries (≥24 h pre-debit notice, ≤3 attempts, 06:00–09:00 IST); recovery rounds within policy |
| **Payment health** | Bank/UPI outage detection (BOCPD); customers are not blamed for bank downtime; retries after recovery |
| **Checkout drop-off** | Store events → 30-minute quiet period → cause diagnosis → one cause-worded reminder (+ ≤1 follow-up) with a link for exactly the cart |
| **B2B receivables** | Reminder ladder, one statement per customer per day with a pay-all link (oldest invoice first), disputes, write-offs, ageing |
| **Promises to pay** | "I'll pay Friday" is understood, honoured, reminded on the day, and resolved by the provider's record |
| **Recovery Command Centre** | Operator batches with a holdout, live progress, stop button |
| **Channels** | WhatsApp Cloud API (approved templates, EN/HI/TE), Exotel + Sarvam voice calls |
| **Proof** | Provider-verified settlement into a double-entry ledger; uplift vs holdout with 95% CIs; hash-chained audit trail |

## Architecture

```mermaid
flowchart LR
  RZ[Razorpay webhooks] --> ING[Ingress: verify signature, store once]
  WA[WhatsApp replies] --> ING
  STORE[Store checkout events] --> API[FastAPI /v1]
  ING --> DB[(Postgres + outbox)]
  API --> DB
  DB --> RP[(Redpanda)] --> BR[Event bridge]
  BR --> WF[Temporal workflows: one per debit / invoice / checkout]
  WF --> AG[Specialist agents]
  AG --> GW[Tool gateway: scope, schema, dedupe, policy, approval, audit]
  GW --> PROV[Razorpay]
  GW --> COMMS[WhatsApp / Exotel]
  PROV --> VER[Verifier → ledger]
  WEB[Next.js console] --> API
```

Details: [`docs/architecture/`](docs/architecture/README.md) · decisions: [`docs/adr/`](docs/adr) (0001–0030).

## Try it

- [Live recovery lab](https://naveen-2007-atmosiq-weather.hf.space/welcome/demo/) uses synthetic examples only. See the [Space runbook](docs/deployment/huggingface.md).
- **Locally, all in one container:** `docker build -t nirantar-demo . && docker run -p 7860:7860 nirantar-demo`,
  then open http://localhost:7860.

## Develop

Requirements: Docker, Python 3.12 with [uv](https://docs.astral.sh/uv/), Node 22.

```bash
cp .env.example .env                       # local secrets stay in this git-ignored file
docker compose up -d                       # Postgres, Redis, Redpanda, Temporal, object store, Keycloak
uv sync --all-extras && uv run alembic upgrade head
uv run uvicorn nirantar.api.serve:app --port 18080          # API
uv run python -m nirantar.services                          # workers, outbox relay, event bridge
cd apps/web && cp .env.example .env.local && npm ci && npm run dev -- --port 3010
```

## Quality gates (all run in CI on every push)

```bash
uv run ruff check src tests && uv run mypy src && uv run lint-imports
uv run pytest                               # unit, integration, e2e on real services, replay, security, evals
uv run python -m nirantar.evals.agents      # agent eval gates (critical gates = 1.0)
cd apps/web && npx tsc --noEmit && npm run lint && npm run build
npx playwright test                         # browser e2e + accessibility against a running demo
```

CI also runs secret scanning (gitleaks, full history), SAST (bandit), dependency audits (pip-audit, npm audit), container
scanning (trivy; fixable HIGH/CRITICAL fail the build) and a k6 load test with latency and error thresholds.

## Deploy and operate

- Production (one server, Docker Compose, Caddy TLS): [`deploy/README.md`](deploy/README.md)
- Demo (Hugging Face Space): [`docs/deployment/huggingface.md`](docs/deployment/huggingface.md)
- Incidents and rollback: [`docs/runbooks/incident-response.md`](docs/runbooks/incident-response.md)
- Security: [`docs/security/`](docs/security/README.md) · API: [`docs/api/`](docs/api/README.md) ·
  Integrations: [`docs/integrations/`](docs/integrations/INDEX.md)

## Security

Secrets live only in `.env` files, Space secrets or GitHub secrets — never in git. Report vulnerabilities privately
to the maintainer; please do not open public issues for them.
