# Incident response, rollback and monitoring

## First five minutes

1. **Is money at risk?** Look at `GET /platform/health` (dead letters, relay lag, workflow failures) and the
   Overview's "Collected today".
2. **Stop outbound actions if anything looks wrong.** Use the kill switch: Settings → Automations → pause agents
   (`agents:operate`), or `PUT /v1/settings/agents {"paused": true}`.
   - Paused agents still record and verify payments. They only stop contacting customers and charging.
   - Running recovery batches have a **Stop** button (the Recovery Command Centre).
3. **Write down the time**, and preserve logs: `docker compose -f deploy/compose.prod.yml logs --since 2h > incident.log`.

## Common incidents

| Symptom | Likely cause | Action |
|---|---|---|
| `/ready` 503 | a migration did not run, or the database is down | `docker compose ... run --rm migrate`; check `postgres` health |
| Payments not marked paid | webhooks not arriving (wrong URL or secret) | check the provider dashboard's delivery log; reconciliation catches up on its schedule; `POST /v1/payments/check` for one customer |
| Dead letters growing | a malformed event or a bug | `GET /v1/events/dead-letters`; fix, then `POST /v1/events/dead-letters/{id}/replay` |
| A bank failing many payments | a bank or UPI outage | Payment health shows the incident; customers are **not** contacted for it; retries go out after recovery |
| WhatsApp sends failing | token expired (Meta error 190) or templates not approved | replace `WHATSAPP_ACCESS_TOKEN` with a permanent System User token; `python -m nirantar.channels.wa_templates check` |
| Voice calls refused | no registered calling header (TRAI) or Exotel credentials | the policy result names the reason; voice is off until `voice_registered` is set |
| A customer complains about a message | wording or timing | Audit trail → the action shows the template version, policy decision and who approved it |

## Rollback

- **Application:**
  1. Check out the previous tag or commit: `git checkout <sha>`.
  2. Rebuild and restart: `docker compose -f deploy/compose.prod.yml --env-file deploy/.env up -d --build`.
  3. Migrations are additive and versioned. Roll a schema back only with `alembic downgrade <rev>` after taking a
     backup. Downgrades of tables that hold money data refuse to drop non-empty data.
- **Running workflows** keep working across versions: every behavioural change is behind `workflow.patched`, and CI
  replays recorded histories against new code.
- **Demo Space:** the deploy workflow re-uploads the previous good commit automatically if the smoke test fails.
  Manually, run `workflow_dispatch` with `ref=<sha>`.

## Monitoring checklist (daily, until alerting is wired to a pager)

- `/ready` is 200 on `app.<domain>` and `api.<domain>`.
- `/platform/health`: no dead letters older than an hour; relay lag under a minute.
- The Overview: collected vs due today; the recovery rate against its holdout.
- Backups: the latest nightly dump exists **off the server**.
