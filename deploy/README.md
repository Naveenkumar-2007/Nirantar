# Deploying Nirantar to production (one server)

You need:

- one Linux server: 4 vCPU, 8 GB RAM and 80 GB disk is comfortable (Hetzner CX32 or a DigitalOcean 8 GB droplet);
- Docker Engine with the compose plugin;
- a domain you control.

The Hugging Face Space is only a demo; see [`../docs/deployment/huggingface.md`](../docs/deployment/huggingface.md).

## 1. DNS

Create three records pointing at the server's IP. Replace `example.in` with your domain.

| Record | Type | Value | Serves |
|---|---|---|---|
| `app.example.in` | A | server IP | the console, the customer pay page `/pay/*`, probes |
| `api.example.in` | A | server IP | **only** `/webhooks/*`, the Exotel voice stream `/voice/*`, and `/health`, `/ready`, `/version` |
| `auth.app.example.in` | A | server IP | sign-in (Keycloak); its admin console is blocked from the internet |

Caddy obtains HTTPS certificates automatically once the names resolve (ports 80 and 443 must be open). The merchant API
(`/v1/*`) is never routed from the internet: the web server calls it on the private Docker network.

## 2. Secrets and settings

```bash
cp deploy/.env.example deploy/.env && chmod 600 deploy/.env
openssl rand -base64 32                 # run once per password/secret field
echo "k1:$(openssl rand -base64 32)"    # DATA_KEYS (32-byte key, id k1); rotate later by prepending k2:...
```

Fill **every** field. `deploy/.env` never leaves the server and is never committed.

| Variable | What |
|---|---|
| `NIRANTAR_DOMAIN`, `NIRANTAR_API_DOMAIN`, `ACME_EMAIL` | `app.example.in`, `api.example.in`, and an email for certificate notices |
| `OWNER_DB_PASSWORD`, `APP_DB_PASSWORD`, `KEYCLOAK_DB_PASSWORD`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `KEYCLOAK_ADMIN_PASSWORD` | random |
| `NIRANTAR_DASHBOARD_CLIENT_SECRET`, `NIRANTAR_SESSION_SECRET`, `API_KEY_PEPPER`, `APPROVAL_SIGNING_KEY`, `PLATFORM_ADMIN_KEY` | random |
| `DATA_KEYS` | the encryption key for customer contact details (see above) |
| `RAZORPAY_WEBHOOK_SECRET` | the secret you set on the Razorpay webhook. Per-business API keys are entered in the app. |
| `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_BUSINESS_ACCOUNT_ID`, `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_APP_SECRET`, `WHATSAPP_VERIFY_TOKEN` | from Meta. Use a **permanent System User token**. |
| `EXOTEL_ACCOUNT_SID`, `EXOTEL_API_KEY`, `EXOTEL_API_TOKEN`, `EXOTEL_SUBDOMAIN`, `EXOTEL_CALLER_ID`, `EXOTEL_FLOW_ID` | from Exotel |
| `SARVAM_API_KEY`, `GROQ_API_KEY` | speech and LLM drafting (optional; deterministic templates are used without them) |

## 3. Start

```bash
docker compose -f deploy/compose.prod.yml --env-file deploy/.env up -d --build
docker compose -f deploy/compose.prod.yml --env-file deploy/.env ps
```

`migrate` runs `alembic upgrade head` and exits; the API and services start after it. Then check:

- `https://app.example.in/ready` returns `{"ready": true, ...}` (the database is migrated to this build's head);
- `https://app.example.in` shows the landing page; sign in, create an account, and set up your business.

## 4. Connect providers

The exact URLs for your business are shown in **Settings → Webhooks**.

- **Razorpay:** connect with **test keys first** in Setup.
  - Dashboard → Settings → Webhooks: URL `https://api.example.in/webhooks/razorpay/<business id>`, with your secret.
  - Events: `payment.*`, `order.paid`, `refund.*`, `payment.dispute.*`, `token.*`, `subscription.*`.
  - To charge UPI AutoPay / e-mandates, Razorpay's recurring-payments feature must be enabled on the account.
- **WhatsApp Cloud API:**
  - Meta app → WhatsApp → Configuration: callback `https://api.example.in/webhooks/whatsapp`, verify token =
    `WHATSAPP_VERIFY_TOKEN`. Subscribe to `messages`.
  - Submit templates: `docker compose ... exec api python -m nirantar.channels.wa_templates submit`, then `check`.
- **Exotel (voice):**
  - Create a Voicebot applet with stream URL `wss://api.example.in/voice/exotel`. Its flow id is `EXOTEL_FLOW_ID`.
  - Set the status callback to `https://api.example.in/webhooks/exotel/<business id>`.
  - Calls stay off until your TRAI-registered calling header is recorded (Settings → Recovery rules → policy
    `voice_registered`).

## 5. Operate

- **Kill switch:** Settings → Kill switch, or `POST /v1/automation/pause`. It stops all agent outreach and charging at
  once; recording and verification continue.
- **Backups:** a nightly `pg_dump` of every database into the `backups` volume, kept `BACKUP_KEEP_DAYS` days.
  **Copy them off the server** (for example `rclone` to object storage).
  - Restore: `pg_restore -h postgres -U nirantar_owner -d nirantar --clean <file>`.
- **Updates:** `git pull && docker compose ... up -d --build`.
  - Migrations run first.
  - Running workflows are protected by `workflow.patched` and replay tests.
  - Rollback: [`../docs/runbooks/incident-response.md`](../docs/runbooks/incident-response.md).
- **Keycloak admin** is not exposed on the internet. Reach it over an SSH tunnel (`ssh -L 8080:localhost:8080 server`)
  plus a temporary port mapping.
- **Logs:** `docker compose ... logs -f api services`. Every response carries `x-request-id`.

## What is public

| Path | Who | Protection |
|---|---|---|
| `app.*/pay/<token>` | customers | an unguessable signed token, minimal data, rate-limited; payment is confirmed only by the provider's signature plus a fetch |
| `api.*/webhooks/*` | Razorpay, Meta, Exotel | signature verification, stored once, rate-limited, 2 MB body cap |
| `api.*/voice/exotel` | the Exotel Voicebot | a signed call token; anything else is closed |
| everything else on `app.*` | business users | Keycloak sign-in (optional two-step verification), per-business roles, Postgres row-level security |
