# Incident response, rollback and monitoring

If a caller reports prior payment, keep the case on hold. Finance reviewers can inspect `GET /v1/finance/voice-payment-claims`. A matching local candidate requires a fresh authorized provider recheck. Reconcile multiple attempts, partial credits, refunds and conflicting references before any decision. Never release a hold from the transcript alone. If recognition fails, pause automation and preserve the call ID and audit evidence without copying raw audio into tickets.

If Setu provisioning stalls, keep the connector off and preserve settlement exceptions. Request a clean export for missing references or duplicate credits. Never invent a UTR. For failed volunteer session checks, discard the invalid session and repeat locally with consent.

## Checkout contention and model drift

Measure checkout initiation and payment failure together. Require both synthetic tenants to pass the 800 ms ingestion and 500 ms read p95 limits and verify persisted pairs, events and outbox counts. Check pool wait and hold times separately. A pool setting applies per process. Before changing it on a managed service, reserve PostgreSQL connections for workers, administration and other API processes. Never cache authentication decisions to reduce checkout latency.

Drift monitoring now runs Evidently's individual feature tests without building a correlation matrix. A constant training feature that changes to a different constant is included as drift. Unchanged numeric constants are listed separately. Missing or non-finite measurements are unavailable. If no comparison is possible, inspect the monitoring note and source coverage before drawing conclusions. Review feature definitions and training windows before authorising a model change. Keep rollout approval independent of the monitoring flag.

## Iceberg write conflicts and evidence indexes

On a rejected commit, Nirantar permits one extra write after the Iceberg client finishes its own retries, provided the catalog now has a different snapshot of the same table and the original handle did not move. A partition rebuild must also see identical tenant data and delete files. Stop on an unknown outcome. Check snapshot history and the source checkpoint before replaying an append. Regenerate stale partitions from current source data. Never advance the checkpoint on a failed run.

Migration 0043 adds two indexes with ordinary transactional DDL. Schedule a maintenance window for large tables because writes can wait during index creation. Check `billing.payments_debit_evidence_idx` and `experiments.exposures_latest_contact_idx` for readiness and validity. Rolling back one revision removes only those indexes. The isolated rollback drill used `nirantar_soak_test` with traffic stopped. Keep the managed release gated on matching API and worker migration versions.

Run `.venv/Scripts/python.exe scripts/ops/restore_drill.py --db nirantar_soak_test` for local backup validation. This creates and removes a uniquely named restore database. It checks readable RLS tables with the application role before tenant selection. The platform routing, identity lookup and shared configuration exceptions listed in the script require separate access-control review.

## Inconsistent model version or invalid probability

Pause model-based decisions for the affected tenant. Keep consent, approval and payment stopping checks active. Compare prediction timestamps and version records with registry promotion history. For older records that overlap an alias switch, flag the affected predictions for review if the loaded artifact cannot be verified. Preserve their original audit records. Revert to approved rules or the last validated version and replay in shadow mode without sending messages. Verify `tests/integration/test_serving.py` and held-out promotion gates before resuming.

## Setu consent incident and retention

For a 409 response containing `fiu_submission_unconfirmed`, stop automated retries. If revocation timed out, use `POST /v1/banking/setu/consents/revocation-status` with the original consent ID. Treat ACTIVE, missing, unknown or inconsistent provider state as unresolved. Escalate through the authorised FIU channel. The local block remains in force. For an uncertain consent or session creation, use the FIU's authorised records to resolve the pending operation before creating another. Never put private URLs, account selectors, transaction IDs or VUAs in tickets or application logs.

Keep the FIU receiver disconnected until an authenticated tenant-to-product mapping is available. If access is withdrawn, use the trusted control's revoke operation. It removes the encrypted local bindings before requesting remote revocation. Preserve the original consent identifier in the authorised FIU system for follow-up. On timeout, reconcile the provider's status before submitting another operation. Do not remove the local block or restore a deleted binding from backup. Never log VUAs, URLs, account references, tokens or transaction data.

Expiry is enforced on access. The active provider reconciliation sweep also removes expired encrypted rows. For tenants outside the sweep, schedule the following operation in a trusted environment using an explicit application-role DATABASE_URL. The command without the final flag reports only an expired count.

```text
.venv\Scripts\python.exe scripts/ops/setu_retention.py --tenant TENANT_ID
.venv\Scripts\python.exe scripts/ops/setu_retention.py --tenant TENANT_ID --apply
```

Confirm a zero count on repeat and inspect the tenant's bank.bindings.expired audit entry. This removes expired session and consent bindings only. Comparison evidence and backups have separate retention obligations. Restore encrypted data only into an isolated environment with the correct DATA_KEYS versions. Reconcile revocations since the backup before allowing access. Roll back to a build that respects these controls or disable the FIU integration. Retain migration 0041 and audit records.

## Recovering a failed event

1. Look up the event under the correct tenant using `GET /v1/events/dead-letters`. Compare the event ID, consumer, attempts and last error to the original payment, workflow and provider receipts. Stop if an action may already have executed. Reconcile its outcome first.
2. Fix the cause. An operator with `agents:operate` can submit `POST /v1/events/dead-letters/{event_id}/replay` with a JSON `reason`. The API locks pending records in consumer order, makes the original outbox event eligible for publication and writes an audit entry per pending consumer in one transaction. The event ID stays the same. Concurrent requests for the same pending event get at most one acceptance before a new failure.
3. HTTP 200 means queued for redelivery. Check the relay acknowledgement, consumer progress and the business outcome separately. A 404 can mean another operator already queued the event. A 409 for a missing original requires investigation and evidence recovery. Do not reconstruct a payment or customer message from a dead-letter description.
4. If the handler exhausts retries again, the row reopens with a null `replayed_at` and cumulative attempts. Investigate the new failure before requesting another replay. Preserve the prior audit record. If the dead-letter producer times out, the bridge leaves the source offset uncommitted. Expect possible duplicate delivery on restart. Check the destination topic and Redis before restarting the consumer.

For the isolated drill, use the test database, local Redis and local Redpanda. Set `NIRANTAR_NO_DOTENV=1` and `NIRANTAR_REQUIRE_SERVICES=1`. Run `.venv\Scripts\python.exe -m pytest -o addopts= tests/integration/test_event_backbone.py tests/integration/test_bridge_replay.py tests/unit/test_runtime_recovery.py`. The drill uses unique topics and synthetic IDs. The Redis marker expires after five minutes. No global cache flush, live worker or external provider is required.

## Reproducing shared checkout latency

Use a fresh PowerShell session at the repository root with current migrations on the local nirantar_test database. The isolated benchmark provisions separate synthetic businesses, uses the same API and connection pool for both, and revokes temporary keys on normal exit. Database records remain for inspection. Do not route a live worker to the test database.

```powershell
$env:NIRANTAR_NO_DOTENV = '1'
$env:NIRANTAR_DB_POOL_SIZE = '16'
$env:NIRANTAR_DB_MAX_OVERFLOW = '0'
.venv\Scripts\python.exe scripts/ops/load_test.py --isolated --seconds 120 --concurrency 16 --competing-users 4
```

Run twice. Each tenant needs read p95 below 500 ms, two-request checkout p95 below 800 ms and operation errors below 1%. Confirm zero missing or extra event pairs in both checkout storage and the outbox. Check the final exit status. An incomplete report is never a pass. `operations` counts a checkout pair once. `requests` counts its HTTP requests separately. The benchmark measures committed outbox records only. Verify consumer lag and workflow progress separately.

If either tenant misses a target, save both measurements and the source fingerprint. Check database waits, pool usage and CPU contention before changing concurrency. Keep approval and contact checks enabled. The 16-connection setting applies only to this test process. Account for every API replica and worker before changing a deployment pool budget.

## Debit and batch totals disagree

Check tenant, provider, debit, local payment and snapshot identifiers. Compare the batch cutoff and assignment with the capture observation timestamp. A later capture may be visible only in debit detail. A subsequent refund or dispute can reduce current retained principal even after attribution is frozen. Preserve the original batch, snapshot and audit records. Keep unresolved amounts out of performance billing. Escalate conflicting evidence to finance and reconcile to an authorised provider statement. Do not trigger a new charge or reminder to resolve a reporting discrepancy.

## Acceptance database recovery

Use only `nirantar_acceptance` for the isolated service rehearsal. Verify the database name, no active clients, mock-only provider accounts and an explicit owner connection before applying migrations. Restore the retained 0041 dump to a new disposable database and compare contents before any recovery. Never overwrite the current database with that backup. It predates webhook conflict storage. Preserve and reconcile any newer evidence before failback.

Migration 0042 deliberately has no destructive downgrade. If the 0043 indexes need removal, stop clients and roll back only to 0042. The migration environment now uses a non-pooling connection so a completed Alembic run does not hold the restore database open. If cleanup fails, inspect active clients and verify clone ownership before retrying.

## 21 December service manager decision

The user confirmed approval for the isolated local launch. This covers mock accounts only. Automatic review rejected the combined hidden PowerShell service launch before execution with “blocked by policy”. No finer rule was disclosed. The execution-policy administrator must permit the same invocation. The approved scope covers these arguments from the project root for Python and apps/web for npm after the web build.

```text
.venv\Scripts\python.exe -m uvicorn nirantar.api.serve:app --host 127.0.0.1 --port 18080 --no-access-log
.venv\Scripts\python.exe -m nirantar.services
npm.cmd run start -- --hostname 127.0.0.1 --port 3010
```

Use DATABASE_URL, DATABASE_OWNER_URL and RELAY_DATABASE_URL for the three separate roles on nirantar_acceptance. Pin REDIS_URL, TEMPORAL_NAMESPACE, NIRANTAR_KAFKA_TOPIC_PREFIX, NIRANTAR_BRIDGE_GROUP, EVIDENCE_BUCKET, NIRANTAR_SERVICES_PORT and NIRANTAR_WATCHDOG_EVERY_S. Exclude database credentials from the web process. Disable fallback web keys in rehearsal and check the separate web OIDC configuration and NIRANTAR_APP_URL before signing in.

Platform access requires NIRANTAR_OIDC_ISSUER, a fresh session with verified issuer, exact subject membership in the comma-separated NIRANTAR_PLATFORM_SUBJECTS and NIRANTAR_PLATFORM_KEY matching backend PLATFORM_ADMIN_KEY. Demo and anonymous access are denied. Remove the subject and reload configuration to revoke. Test both roles in an approved non-demo test environment.

NIRANTAR_VOICE_REALTIME selects interim transcription. Leave NIRANTAR_VOICE_RELEASE unset pending independent review and separate outbound approval. Release configuration alone cannot prove approval.

## Local startup hold and recovery checks

Automatic approval review rejected the local application launch as blocked by policy. No more specific decision was available. Keep the launch on hold until the designated service manager is authorised. Preserve the decision and request a review of that exact launch. Do not retry through another launcher.

After approval, use the release procedure below. For local rehearsal bind loopback only, disable dotenv loading with NIRANTAR_NO_DOTENV=1, use NIRANTAR_DEMO=1 and mock-only accounts, and pin both processes to the isolated acceptance database, Redis DB 13, acceptance topics, evidence storage and nirantar-local-acceptance Temporal namespace. Confirm these resources are isolated before admitting work. Use the service definitions for uvicorn nirantar.api.serve:app on 18080, python -m nirantar.services with health on 18090 and the matching Next.js build on 3010. Require /docs and /openapi.json including the finance payment recheck route on this local target. Do not expose internal documentation publicly to pass a probe.

If Redis cannot persist a processed marker, check event IDs, existing workflows and the ledger before replay after a crash. In-process retries can reuse the completed handler result. A crash can still cause redelivery. Quarantine any object with a tenant, bucket or checksum mismatch. Preserve its original digest. During ingestion latency breaches pause competing training and repeat the same workload with queue lag and database wait measurements before increasing concurrency.

For interrupted speech, leave the contact hold in place. Review the consent history and original channel event through an authorised operator. A model prediction cannot remove a hold. For a pending refund or missing settlement, record the tenant, case, provider reference and snapshot, then escalate to finance. Never recreate a payment to fill an evidence gap.

## Release check for revision 0040

The release supervisor must set the same NIRANTAR_BUILD_ID for web, API and worker. From the exact release tree compute NIRANTAR_WEB_SOURCE_SHA256 using `.venv/Scripts/python.exe -c "from scripts.ops.verify_runtime import web_digest; print(web_digest())"`. Inject that value into the web server environment together with the intended NIRANTAR_API_URL. The public GET /api/runtime checks /version without user credentials and returns 503 if the release ID differs or configuration is missing. The digest describes supplied build inputs. Verify the artifact separately. Keep this release check available in the previous compatible version or use its documented probes during rollback.

1. Record the approved artifact digest, source identifier, configuration revision and previous known-good build. A checkout with local changes cannot be identified by its Git commit alone. Set NIRANTAR_BUILD_ID for the API and workers. Keep secrets outside the build.
2. Validate the target database and Redis namespace independently for both processes. The local acceptance worker and development API were using different databases on 20 December. Keep test workers isolated. Confirm outbound channels are disabled during rehearsal. Record queue depth and outstanding leases. Drain running work under the approved supervisor.
3. Verify a restorable backup and use the migration role to apply the additive migration through 0040. Confirm the actual database revision with /ready. The /version migration field identifies the packaged migration only.
4. Use the authorised service manager to restart API and worker from the same verified artifact. Do not start a competing worker or override an approval denial. Automatic approval review blocked the earlier local API restart and alternate launch. That environment has no verified rollout.
5. Run `.venv/Scripts/python.exe scripts/ops/verify_runtime.py --api 18080 --worker 18090 --web 3010` from the matching build. Require exit zero after the first watchdog cycle. The fingerprint covers packaged Python, HTML and YAML files. It excludes secrets and dependencies. A missing fingerprint or stale check blocks rollout. Compare builds inside the target environment if package contents differ.
6. Verify a signed-in frontend request against the intended API, enqueue a controlled case in an isolated tenant and confirm worker completion, audit linkage and no duplicate delivery on replay. Confirm alert routing and obtain operator approval before enabling production contact.
7. On regression pause dispatch, drain consumers and restore the previous compatible application and worker together. Leave 0040 evidence intact. Keep unsupported refund events queued for reconciliation. Check health and reconcile leased operations with providers before releasing holds or replaying any task. If data recovery is necessary restore to a new isolated database, verify balances and audit continuity, and obtain incident approval before switching over.

## Webhook ID conflicts and parser failures

Apply migrations through 0043 before running this backend. Preserve the conflict table on application rollback. Older builds can silently accept conflicting deliveries.

* An authenticated byte-for-byte replay returns HTTP 200 with `duplicate=true`. Reusing the same tenant, provider and event ID with a different signed body returns HTTP 409. The first event remains eligible for provider verification. The second is never queued.
* Investigate the critical `webhook_conflicts_24h` signal in the authorised tenant context. Join `ingest.webhook_conflicts` to `ingest.provider_events` on tenant and raw event ID. Compare provider records for the affected period and reconcile missing transitions. Keep bodies and signature headers out of incident reports. Repeated conflicts with the same digest count once. Alert expiry after 24 hours does not establish resolution.
* Ingress returns HTTP 503 for retryable provider parser outages. Authentic unmapped events are retained as rejected. Permanent worker parse failures and digest mismatches enter the dead-letter queue. Retryable errors have an eight-attempt budget. Reconcile provider state before any authorised replay. Never edit raw evidence.

## Partner tasks waiting for merchant approval

Use the partner task ID to correlate the tenant, partner, skill, gateway action and approval. A cancellation request cannot withdraw a linked merchant approval. For a pending request the merchant can deny it in the approval inbox. For a granted or executing action check the provider and audit history before any retry. Never reassign an approval to another task or use a fresh key to get past a refusal.

If a partner sees a working task after the approval window, refresh GetTask and check expired requests through `GET /v1/approvals?status=expired`. A denied or expired request should have no result artifact. Escalate mismatched ownership or missing action references for review without sharing customer data between partners.

## Conflicting debit and payment states

When policy returns `NIR-GOV-PAYMENT-EVIDENCE-001`, a batch skips a debit or a mandate retry is refused, pause collection on that bill. Absence from the recovery queue does not prove payment.

1. In the tenant's records compare debit ownership, amount, currency and collection method with linked payment IDs and attempt history. Check for an open promise, a cancelled attempt, missing predecessor or unresolved authorisation. A link-based bill can legitimately be attempting before its first link is issued.
2. Reconcile each ambiguous provider reference through the authorised provider workflow. A charge still marked charging after a timeout may have succeeded. Do not create a second attempt, manually mark it failed or send a replacement link based on elapsed time.
3. Route duplicate captures, refunds and disputes to finance. Preserve original payment events and the decision trail. Inspect existing open payment links separately. Suppression of a new request does not revoke an existing link.
4. Re-evaluate current eligibility and contact permissions after reconciliation. Escalate unresolved cases for human review. A skipped batch item is not an instruction to replay a tool.

## Watchdog and alert delivery

Check the services endpoint `/ops/health` for the last completed check and outstanding notifications. A missing check, a check older than 15 minutes or a critical finding returns HTTP 503. Inspect `/health` separately for worker heartbeat failures. The default interval is five minutes. Keep the configured interval below the freshness threshold.

For an expired execution lease, look up the uncertain action and reconcile with the provider before any retry. For a contact hold, route the case to an authorised reviewer. Age alone never releases a hold.

Webhook failures increment `nirantar_watchdog_delivery_failures_total`. Check destination reachability, authentication and rate limits. Each cycle retries the latest pending state for each check. Pending notifications are in memory and may be lost on restart. Prometheus should scrape `/metrics` independently. Check target availability separately when using multiple replicas.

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
