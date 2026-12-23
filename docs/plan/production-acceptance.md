# Nirantar backend acceptance

2026-12-22 voice and finance follow-up — 147 focused tests passed, one optional live Groq test skipped with credentials disabled. Mypy checked 297 source files. [Synthetic Sarvam evidence](../integrations/acceptance-2026-12-20.md#authorized-synthetic-sarvam-run) is separate from independent safety approval. Require held-out speakers, noisy and interrupted calls, code switching, measured end-of-speech to first playable reply, authorized carrier callbacks, provider outage holds and verified consent enforcement before release.

2026-12-22 focused checks passed for 33 bank and 47 voice tests. Chrome simulated microphone input completed nine local recordings and the file passed format validation. Human recognition accuracy and external bank confirmation remain unverified.

## Banking API verification, 22 December 2026

**PARTIAL.** The [controlled banking run](../../evals/results/setu_banking_0043.json) passed 154 selected tests with zero failures, errors or skips. It includes finance and service-principal access controls, account replacement, consent scope, pending sessions, changed statement evidence, duplicate comparison requests and revocation during outages. Seven sandbox POST routes appeared in OpenAPI. The relay route stays internal. Ruff, 300-file mypy and both architecture checks passed. This was a focused run on migration 0043. No new merchant, bank or FIU acceptance is implied. See [the route contract and external requirements](../integrations/acceptance-2026-12-20.md#setu-fiu-control-plane).

## Isolated acceptance database upgrade, 22 December 2026

**PASS for database preparation. BLOCKED for managed runtime.** [Upgrade and probe evidence](../../evals/results/acceptance_upgrade_0043.json). The local mock-only database `nirantar_acceptance` moved from 0041 to 0043 after a backup restore and rehearsal. Every existing business row matched the restored pre-migration snapshot. The new conflict table was empty. Counts after upgrade were 84 tables and 20 rows including the migration record. Both evidence indexes were valid. The application role saw zero rows across 73 readable RLS tables without tenant context. No unbalanced ledger entries or webhook digest mismatches were detected.

One rehearsal clone initially remained open after migration. It was removed after its connection closed. A second restore and upgrade verified automatic session release after the migration engine switched to NullPool. The source fingerprint changed after that fix. Both hashes are recorded in the evidence.

On the final source, 60 focused tests passed without skips or failures in the separate test environment. These cover 12 runtime verifier cases, one controlled subscription journey, five background workflow cases, 21 webhook pipeline cases, 18 Setu control cases and three bank statement API cases. The managed processes were not started by this suite.

Redis database 13, the Temporal namespace, Redpanda and the isolated evidence bucket responded to dependency checks. The application and relay roles connected to the intended database. API, worker and web endpoints still refused connections. No running build ID was observed. See the [service manager decision](../runbooks/incident-response.md#21-december-service-manager-decision) before attempting launch.

## Checkout and drift follow-up, 22 December 2026

Git base `fa1cc19` with local changes, migration 0043, backend source SHA-256 `3121c525cbdc2e0ecb8ebb2b25939521810d43e1cfe0872b716358e3e181c448`. The older full suite report below covers the earlier source.

For API keys, checkout ingestion and the overview, debit list, checkout funnel and AI usage reads authenticate and run in one tenant transaction. Key status, expiry and permissions are checked on each request. The overview aggregates headline totals in a single statement using the shared intact-capture rules. Experiment analysis still runs separately.

**PASS for focused regression tests.** 110 passed with 10 deprecation warnings. The selection included checkout workflows and concurrency, dashboard and identity APIs, failure history, security, tenancy, load acceptance and drift windows. Ruff and mypy passed. A separate six-test ML run covered the same three drift windows plus synthetic tenant lifecycle tests, including promotion, rollback and feature parity. Do not add the two counts. The ML run used `-W error::RuntimeWarning` and passed with 11 deprecation warnings before the overview-only change.

The Evidently report attempted to compute correlations when a feature was constant in a window. The monitor now uses individual statistical test decisions. Changed constants count as drift. Unchanged numeric constants are listed separately. Unavailable features are excluded from the denominator. With no usable comparison, monitoring emits a note and no drift result. No merchant performance claim follows from the synthetic tests.

**PASS for the tested local checkout configuration. PARTIAL for capacity.** [Benchmark evidence](../../evals/results/checkout_drift_0043.json) includes the earlier misses and both runs on the current source. Both used 16 clients per synthetic tenant, two tenants, a 16-connection pool, no overflow and a 120-second duration. The first run overlapped part of the focused regression suite. Background load was variable. Neither run measures managed network or provider capacity. No production pool defaults were changed.

| Run | Operations | Persisted pairs | Read p95 ms by tenant | Ingestion p95 ms by tenant | Errors |
|---|---|---|---|---|---|
| Partial regression overlap | 18,788 | 7,519 | 250 / 245 | 520 / 527 | 0 |
| Repeat without pytest | 23,074 | 9,244 | 186 / 184 | 364 / 363 | 0 |

Set `NIRANTAR_NO_DOTENV=1`, `NIRANTAR_DB_POOL_SIZE=16`, `NIRANTAR_DB_MAX_OVERFLOW=0`, `OMP_NUM_THREADS=2` and `OPENBLAS_NUM_THREADS=1`. Run `python scripts/ops/load_test.py --isolated --seconds 120 --concurrency 16 --competing-users 16`. The earlier ten-connection runs do not establish the same capacity.

## Backend verification on migration 0043, 22 December 2026

Git base `fa1cc19` with local changes, source SHA-256 `d8e486b239dc1c5b4c31fad8fd6223d019cde5002d915335033a05a3329f7489`. This identifies the source tested locally. No managed service returned a build ID.

**PARTIAL across all acceptance gates.** [Final suite evidence](../../evals/results/backend_full_acceptance.json) records 729 collected, 720 passed, nine opt-in skips, zero failures, zero errors, no exclusions and zero unexpected skips. The 1,365.86-second run passed 329 unit, 195 integration, 65 end-to-end, 49 security, 44 ML, 20 tenancy, 16 workflow replay and two evaluation tests. The 20 warnings include dependency deprecations and NumPy invalid division during synthetic drift testing. Review undefined correlations before relying on merchant drift reports. Ruff, mypy across 299 source files and both import contracts passed.

Four Razorpay sandbox tests, three live model tests for the copilot, RAG and Groq gateway, one Sarvam drafting test and the opt-in soak were skipped. The soak ran separately. No counts from earlier runs or separate drills are added. An earlier 716-test run had a concurrent lake commit failure and a fixture that dated failed attempts after capture. Both now pass. The temporary MLflow registry also replaces a blanket skip on loading errors.

The simulated batch dispatched 28 notices through a test sink. Of 32 treatment customers eligible for ₹15,968, 14 retained captures totalled ₹6,986. One of eight holdout customers retained ₹499 of ₹3,992 eligible. Both arms have ₹0 settled. Bank confirmation is unavailable. These figures have no commercial attribution or merchant uplift interpretation.

Run `.venv/Scripts/python.exe scripts/ops/accept_backend.py --full` for the complete local suite. It strips provider credentials from the child environment, isolates MLflow, requires the test database and checks the eleven named recovery-batch counters. It rejects unexpected skips or a changing backend source hash. The default command still produces the narrower report. Keep raw test logs local. Counts from overlapping runs must never be added together.

**PASS for local reliability.** The [0043 evidence](../../evals/results/reliability_0043.json) records 290 deliveries of 145 unique webhooks, 91 future debits, 25 disputes (13 won, 12 lost) and 476 published events over three synthetic tenants. No missing workflows, duplicate payment rows, dead letters, unprocessed events or component restarts. The 60-second service drill ran inside pytest with mock payments and communications. It used the dedicated soak database and broker prefix. It does not measure production capacity.

**PASS for local restore and migration rollback.** A consistent PostgreSQL snapshot of `nirantar_soak_test` restored 20,116 rows across 84 tables. All counts matched. The drill verified both new indexes, balanced ledger entries, webhook digests and zero rows visible to the unscoped application role across 73 readable RLS tables. A separate 0043 → 0042 → 0043 test removed and recreated the indexes without changing table counts. Remote failover and object-store restoration remain open.

Migration 0043 indexes payment evidence by tenant and debit and finds the latest non-deferred experiment exposure by tenant, experiment, customer and time. The 400-outcome test took 49.500 s before and 5.871 s after in single local runs with varying background load. These are test durations, not API latency percentiles. Existing 0042 load figures below apply to their original build.

**BLOCKED for managed runtime and merchant traffic.** The loopback API, worker and web probes returned connection errors. No real contact, merchant outcome, settlement, bank credit or uplift is established by these drills.

### Concurrent checkout with the full backend tests running

**PARTIAL.** Each 120-second run used two synthetic tenants and zero pool overflow. The clients column totals both tenants. Latencies are p95 milliseconds by tenant. Pool acquisition and hold times are shared. Background work varied during each run, so pool size alone cannot explain timing differences.

| Clients | Pool | Operations | Complete pairs | Reads | Ingestion | Acquire | Hold | Result |
|---|---|---|---|---|---|---|---|---|
| 32 | 10 | 6,298 | 2,493 | 673 / 673 | 1,278 / 1,286 | 319 | 99 | PARTIAL |
| 16 | 10 | 6,420 | 2,548 | 297 / 294 | 589 / 587 | 80 | 97 | PASS |
| 32 | 16 | 8,178 | 3,282 | 503 / 528 | 1,000 / 1,000 | 188 | 131 | PARTIAL |

All requests completed with zero reported errors and all checkout pairs persisted. Only the 16-client run met both the 500 ms read and 800 ms ingestion thresholds. No pool default was changed. Repeat with a fixed background workload and the supervised services before setting a production limit. Use the checkout command below with 8 or 16 clients per merchant and the indicated pool size.

**PARTIAL with the suite stopped.** The separate 32-client run with ten pooled connections processed 12,437 operations with zero request errors and 4,959 complete checkout pairs. Read p95 reached 416 / 413 ms. Ingestion p95 reached 815 / 801 ms. Both merchants missed the 800 ms target. Shared pool acquisition p95 was 177 ms and hold p95 was 62 ms. Keep this capacity gate open.

## Dashboard transaction duration and competing checkout traffic, 21 December 2026

**PASS in the isolated 32-client configuration. PARTIAL for runtime capacity.** Git base `fa1cc19` with local changes, migration 0042, source SHA-256 `0b9c6cf175cda98edfbb9436844fc165f7712fbf687c75ff72a643aa6defc1da`. See the [recorded measurements](../../evals/results/checkout_pool_0042.json).

The overview, debits and checkout dashboard routes release their database connection before response serialization. The overview combines four counts and settings lookups into one query for failed debits, pending approvals, open cases and merchant settings. AI usage reads limits in the existing usage transaction. Each dashboard read still authenticates and checks read permission before using the tenant transaction.

Two synthetic merchants used 16 clients each, sharing ten retained connections with zero overflow. Each latency column reports p95 milliseconds. Acquisition includes waiting, connection setup and pre-ping. Hold time runs from pool checkout to checkin. These two metrics are shared across both merchants, repeated in each report and never added together.

| Run | Operations | Complete checkout pairs | Acquisition | Hold | Reads by merchant | Paired ingestion by merchant |
|---|---:|---:|---:|---:|---:|---:|
| Before, 45 s | 4,411 | 1,712 | 187 | 60 | 413 / 418 | 726 / 688 |
| After, 45 s | 4,626 | 1,805 | 175 | 55 | 381 / 367 | 695 / 700 |
| After, 120 s | 12,455 | 4,962 | 172 | 53 | 388 / 376 | 708 / 709 |
| Repeat, 120 s | 13,002 | 5,194 | 166 | 49 | 345 / 344 | 645 / 643 |

Both sustained runs met the 500 ms read and 800 ms ingestion thresholds with zero operation errors. Every checkout pair had exactly one initiation and one failure in both the event and outbox tables. This covers in-process ASGI requests with local PostgreSQL. It excludes network transport, broker delivery, background workers and live payments. Earlier results varied on the same machine. No production pool defaults changed.

Run twice in a disposable test shell with the migrated local test database.

```powershell
$env:NIRANTAR_NO_DOTENV = '1'
$env:NIRANTAR_DB_POOL_SIZE = '10'
$env:NIRANTAR_DB_MAX_OVERFLOW = '0'
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '1'
python scripts/ops/load_test.py --isolated --seconds 120 --concurrency 16 --competing-users 16
```

## Earlier webhook recovery and restore, 21 December 2026

**PASS for isolated correctness and restore.** Git base `fa1cc19` with local changes. The isolated `nirantar_test` database reached 0042. The checkout benchmark recorded source SHA-256 `32415e8968b8fe741444dc17d2a540218ccc861d3c3964a5734b9ce99c9f6cc9`. This is not a running service identifier.

The 56 distinct targeted tests passed across webhook ingestion, provider retries, watchdog delivery, bridge replay, runtime recovery, load acceptance assertions and Temporal replay. The concurrent delivery case used 24 identical signed deliveries, eight conflicting deliveries and eight worker attempts. It verified one stored event, one conflict, one payment, one capture notification and balanced ledger postings. The outage case reached the eight-attempt limit once. A damaged read stopped before provider lookup. No real financial operation was performed.

```powershell
$env:NIRANTAR_NO_DOTENV = '1'
$env:NIRANTAR_REQUIRE_SERVICES = '1'
python -m pytest tests/integration/test_webhook_pipeline.py tests/integration/test_bridge_replay.py tests/integration/test_watchdog.py tests/unit/test_watchdog_delivery.py tests/unit/test_runtime_recovery.py tests/unit/test_load_acceptance.py tests/replay/test_workflow_replay.py tests/e2e/test_provider_retries.py -rs
python scripts/ops/restore_drill.py --db nirantar_test
python scripts/ops/load_test.py --isolated --seconds 120 --concurrency 16 --competing-users 4
python scripts/ops/load_test.py --isolated --seconds 120 --concurrency 16 --competing-users 16
# In a disposable test shell, keep the same connection cap but retain all ten slots.
$env:NIRANTAR_DB_POOL_SIZE = '10'
$env:NIRANTAR_DB_MAX_OVERFLOW = '0'
python scripts/ops/load_test.py --isolated --seconds 120 --concurrency 16 --competing-users 16
```

The isolated restore copied 86 tables and 706,323 rows with identical table counts. Dump took 10.2 seconds and restore took 24.4 seconds. Checks found zero unbalanced ledger entries, webhook digest mismatches, tenant tables missing RLS in the inspected schemas or visible rows in the unscoped access probes. This does not test production failover or recovery from off-site backups.

For the in-process checkout benchmark the limits are read p95 below 500 ms, paired ingestion p95 below 800 ms and errors below 1% for each merchant. At 16 + 4 clients the primary read/ingestion p95 was 267/471 ms and the competitor recorded 260/479 ms. All 10,481 operations completed without errors. All 4,137 checkout pairs matched 8,274 events and 8,274 outbox records. This benchmark excludes HTTP network, actual broker delivery, external providers and worker processing.

The [0042 benchmark and restore data](../../evals/results/webhook_checkout_0042.json) include a second workload at 16 + 16 clients. Both configurations shared a 10-connection ceiling. Times are in milliseconds.

| Pool size + overflow | Operations | Checkout pairs | Read p95 by merchant | Ingest p95 by merchant | Status |
|---|---:|---:|---:|---:|---|
| 5 + 5 | 8,837 | 3,533 | 619 / 653 | 1,176 / 1,158 | PARTIAL |
| 10 + 0 | 11,290 | 4,499 | 433 / 436 | 768 / 761 | PASS |
| 10 + 0 repeat | 9,075 | 3,635 | 600 / 619 | 1,124 / 1,108 | PARTIAL |

**PARTIAL at 32 clients.** All four runs had zero operation errors and matched every persisted pair. The fixed configuration did not reliably meet the latency thresholds. Treat the 20-client result as a measured test point only. Retest on dedicated resources with separate connection wait, handler and transaction timings before raising the capacity claim.

The first fixed-pool run sampled application sessions on the test database once per second for 60 seconds. Of 600 observations, 383 were idle in transaction with the database waiting for the client. These samples cannot attribute latency to one query or prove that pool configuration caused the difference. Keep production defaults unchanged pending dedicated network and worker tests.

## Copilot evidence and model retries

The copilot checks figures against the cited successful read results. A single result can be used implicitly. When multiple tools were called, an answer must identify its sources. For recognised INR recovery claims the allowed fields are overview recovered amount, verified recovery trend amounts and the checkout funnel's verified amount. The copilot withholds unsupported figures after a bounded correction. A citation to a rule does not supply payment evidence.

The document assistant withholds answers with a mixture of valid and invalid quotations, blank answers or numeric tokens absent from the cited quotations. Quote matching and numeric checks do not prove that every paraphrase, negation, currency format or translation is correct. Have a human review high-impact financial or policy decisions.

The gateway checks tenant usage before each provider attempt, including schema retries and fallback providers. Schema retries keep the original guarded prompt and add a fixed correction. They omit rejected model text and raw validator diagnostics. Metering uses the actual prompt hash. This is a check against recorded usage, not an atomic reservation across simultaneous requests.

Run `python -m pytest tests/integration/test_copilot.py tests/integration/test_rag.py tests/unit/test_llm_gateway.py tests/integration/test_llm_usage.py tests/evals/test_agent_evals.py tests/evals/test_redteam.py tests/unit/test_amount_guard.py -rs` in the isolated test environment. Keep live evaluations separate. Never treat a scripted provider result as live provider acceptance.

## External agent requests and human approval

MCP calls enforce the connection's OAuth scopes again inside the gateway. A2A dispatch grants the single tool for the selected skill. The partner, tenant, task ID, skill and gateway action must agree before a task can return an approval result. The merchant approval must match the exact action and approval IDs as well as the tool and parameters. A repeated pending call reuses the same approval.

For a subscription pause, poll with GetTask. Only an executed action can return a completed result. A denial or an expired pending approval returns a failed task with no success artifact. A delayed task save cannot reopen a terminal task. The approvals inbox derives expiry at query time without rewriting the underlying record.

Run `python -m pytest tests/e2e/test_a2a_server.py tests/e2e/test_mcp_server.py tests/integration/test_a2a.py tests/integration/test_mcp_gateway.py tests/integration/test_approvals.py tests/integration/test_api.py -rs` on the isolated test stack. SDK clients connect over loopback to test fixtures. Provider and messaging implementations are controlled substitutes. These checks do not accept the deployed OAuth configuration or prove a live provider outcome.

## Contact scheduling and offline timing evaluation

Policy engine 1.0.1 supplies a contact-window retry time only when the window is the sole blocker. The MCP policy check can defer an otherwise eligible action until the provider finishes retrying. It must leave the retry time empty for missing consent, opt-outs, review holds, unresolved payment evidence and other independent blockers. Always evaluate the requested channel again before dispatch. This does not cancel previously scheduled workflow timers.

Run `python -m nirantar.ml.action_eval --tenant TENANT_ID` only for an authorised tenant. The command evaluates previously observed WhatsApp activity and mandate retry captures. It never changes channel policy, chooses a send time or initiates contact. Insufficient observations produce `not_ready` and a nonzero exit.

* A WhatsApp reply within 24 hours includes STOP. It measures activity only. Overlapping sends are excluded. Incoming messages keep the provider event time in `created_at`. New inbound and delivery updates use `updated_at` no earlier than local processing time. Historical data can lack this distinction. Do not treat older exports as proof of when Nirantar learned a result.
* Evaluate only labels known before the chronological training cutoff. Exclude retries sharing a provider payment reference on the same debit. A matched retry capture does not prove retained or settled revenue.
* Compare `category_only_brier` against `model.brier` on the same later observations. Positive `timing_brier_improvement` means adding India-local hour and weekday reduced prediction error on that split. It cannot establish the best hour, customer consent or incremental recovery. Channel allocation still uses eligible channels and configured or learned effect estimates.

## Saved M1 decisions in recovery batches

The at-risk queue evaluates the newest M1 decision for each tenant and debit, ignoring shadow and reference scores. The prediction must match the subscription and current feature set. A trained version must match the tenant registry, current champion or canary stage and stage timestamp. A live account excludes synthetic models. The transparent history prior remains available through a fresh router decision. Removing a model never restores a previous high score automatically.

Batch launch stores the prediction ID in the existing item detail. Before requesting a pre-debit notice, the runner checks the same decision, risk threshold, date window and notice state again. An older batch without a prediction ID skips this action. Review skipped items after rescoring and create a new batch only if still eligible. This check covers risk-based batch actions, independent of the normal scheduled debit workflow.

Run `python -m pytest tests/e2e/test_recovery_batch.py::test_retired_prediction_cannot_trigger_notice` against the isolated test database. The controlled estimator tests routing and suppression only. It does not measure prediction accuracy or merchant recovery uplift.

## Payment evidence and mandate dispatch

Use the isolated test database with `NIRANTAR_NO_DOTENV=1` and `NIRANTAR_REQUIRE_SERVICES=1`. Run the following from the project environment.

```powershell
python -m pytest tests/e2e/test_business_loop.py tests/e2e/test_provider_retries.py tests/integration/test_mcp_gateway.py tests/integration/test_failure_history.py tests/e2e/test_recovery_batch.py tests/integration/test_copilot.py tests/integration/test_api.py tests/unit/test_export_audit.py tests/e2e/test_mandate_retry.py tests/e2e/test_mandate_health.py -rs
```

The queue and batch step checks exclude linked nonfailed payments and charging or captured attempts. Policy checks and collection tools independently check debit state. The mandate charge tool locks the debit before reserving an attempt. A retry requires all earlier attempts to have failed. The lock ends before provider I/O. A timeout still requires reconciliation, and these checks cannot prevent simultaneous independent activity at the provider.

Verify the legitimate payment-link path through the attempting state, the promise-to-pay pause, concurrent attempts on one debit, cancelled and future attempts, duplicate capture exclusions, and the normal three-attempt mandate workflow. The controlled provider and communication sink do not establish live payment, delivery or settlement acceptance. No migration required.

## Bank evidence reuse and finance review, 21 December

**PASS for focused local checks. BLOCKED for live banking.** Backend source SHA-256 `688b317533bf304977385a61b915bd203e2b466b6ba9760e1dd0fde26c70f475`, migration 0041 unchanged. Before the fix, concurrent imports against different settlements both reported a match for one credit. The regression now requires exactly one match and one linked conflict. Both the CSV and controlled FIU paths check earlier matches under the tenant audit lock. The check compares bank entry IDs, UTR with currency, provider settlement IDs, financial lines and split allocations. It permits an unchanged settlement to appear in revised snapshots. Never sum snapshot histories as new recoveries.

81 distinct targeted checks passed with no failures or skips. The three bank API tests passed again after extending correction coverage. Ruff, mypy on 288 backend files and both import contracts passed. The earlier full controlled report predates this source change. No live APIs were called. See [finance workflow](first-merchant-pilot.md).

The queue shows the latest stored result per snapshot. It does not retroactively reclassify old comparisons. Check historical overlaps separately before onboarding. The reuse check reads historical JSON for the tenant while holding an audit lock. Measure large statement histories before setting an import throughput target.

## Earlier Setu control and recovery recheck, 21 December

**PASS for controlled integration. BLOCKED for live FIU and merchant traffic.** Base fa1cc19 with local changes. The current source fingerprint is `0ae334f36bf853a6e0309ce8997d0234372b33f79c86a6de465437c9de491599`. Migration 0041 was applied to nirantar_test and nirantar_acceptance only. The local role cannot update stored bindings. Both databases enforce tenant row security.

The [controlled backend report](../../evals/results/backend_acceptance.json) records 127 passes and two excluded live model tests. A focused run of 77 passed with 50 overlapping scenarios. A separate suspended-tenant cleanup test passed, giving 155 distinct passes across the selections. No failures or skips. Ruff passed, mypy checked 292 files and both import contracts held. This was a selected suite. Reproduce the extra checks with `NIRANTAR_NO_DOTENV=1` and `NIRANTAR_REQUIRE_SERVICES=1` using `.venv\Scripts\python.exe -m pytest -o addopts= tests/tenancy tests/integration/test_auth.py tests/integration/test_setu_retention.py`.

[Restore checks](../../evals/results/setu_restore.json) matched all 85 tables and 632,402 rows in the test snapshot and 83 tables and 20 rows in the acceptance snapshot. Both had balanced ledger entries, forced Setu isolation and zero unscoped rows in the sampled debit and binding queries. These checks validate table counts and access controls. They do not demonstrate restoration of real FIU keys or live bank evidence.

The [FIU controls](../integrations/acceptance-2026-12-20.md) use controlled HTTP responses. External sandbox credentials, hosted account selection, authenticated notification delivery, provider-specific field verification, retention scheduling for non-swept tenants and independent bank evidence are outstanding. The local runtime probe still returned nine connection errors. The user confirmed launch approval. No approved service-manager execution was available in this run. No live operations or deployments took place.

## Earlier queue recovery and checkout recheck, 21 December

**PASS for controlled recovery. PARTIAL for capacity. BLOCKED for live operation.** Base fa1cc19 with local changes, migration 0040, backend SHA-256 `8e39f7825619527856ca738038e547297ef3d65f564b3faea043c80156472f2b`. At this revision the 80 selected checks passed in 296.14 seconds with two live model checks excluded. The scripted batch showed INR 7,984 retained in treatment and INR 499 in holdout. No settlement or bank credit was established. Separately 42 broker, checkout, runtime, access, tenancy and load checks passed, plus one operator replay integration. No selected failures or skips. This was a targeted run. Ruff and both import contracts passed, and mypy checked 288 files.

The [operator replay drill](../../tests/integration/test_bridge_replay.py) used a synthetic failure, PostgreSQL, the in-process API, local Redpanda and a Redis marker. The handler failed deliberately, one authorised replay was queued, and a duplicate request was rejected. The fresh handler found no associated debit and made no customer or financial action. A new runner rejected the duplicate after reading Redis. A separate real broker test simulated a lost acknowledgement and observed two deliveries with one handler invocation. A mocked dead-letter producer timeout left the source offset uncommitted. A failed replay now reopens the item. This does not validate supervised service failover, an interrupted financial action or a live provider callback.

| Final-source local run | Operations | Complete checkouts | Worst read p95 ms | Worst ingest p95 ms | Result |
|---|---:|---:|---:|---:|---|
| 16 + 4 clients, 120 s | 8,272 | 3,272 | 371 | 625 | PASS |
| 16 + 16 clients, 90 s | 4,598 | 1,798 | 691 | 1,233 | PARTIAL |
| 16 + 16 clients, 120 s | 8,755 | 3,509 | 591 | 1,068 | PARTIAL |

[Measurements](../../evals/results/checkout_replay_load.json) retain intermediate trials separately. Each final run used 16 connections with zero overflow. All 8,579 checkout pairs matched both stored event types and their outbox entries with zero HTTP errors. Both 32-client runs missed 500/800 ms targets. Other concurrent tests varied. In 60 PostgreSQL activity samples during the 20-client run, 664 of 1,080 application connection observations were idle in transaction waiting for client input. The samples include other test processes. They do not establish a root cause. Keep pool defaults unchanged. The runtime probe still failed with nine connection errors. See the [incident procedure](../runbooks/incident-response.md).

## Earlier shared checkout acceptance, 21 December

**PASS at 16 + 4 synthetic clients. BLOCKED for merchant traffic.** Git base fa1cc19 with local changes, backend SHA-256 `81baafa93e6047fdf6149519d0afe4f18a45d5fec5c33b0e2c0c6788c7a0c734`, migration 0040. The earlier controlled report covered 79 passing checks with two live exclusions. The refreshed synthetic batch recorded INR 6,986 for treatment and INR 499 for holdout, without settlement or independent bank confirmation. Separately 27 authentication and tenancy checks and six benchmark checks passed. Ruff, mypy on 288 files and both import contracts passed. The service verifier still returned nine connection errors. No service launch was attempted.

The API now skips a redundant usage timestamp update for recently used keys. It reads permissions, key validity and revocation on every request. The test at the one-minute boundary checks that usage writes resume and revocation takes immediate effect.

| 120-second run | Clients | Operations | Read p95 ms | Checkout pair p95 ms | Complete checkouts |
|---|---:|---:|---:|---:|---:|
| First merchant A | 16 | 6,964 | 265 | 524 | 2,772 |
| First merchant B | 4 | 1,771 | 258 | 524 | 677 |
| Repeat merchant A | 16 | 7,316 | 258 | 518 | 2,909 |
| Repeat merchant B | 4 | 1,848 | 262 | 513 | 711 |

Both runs overlapped backend acceptance tests, shared a pool capped at 16 connections per run and had zero operation errors. The [measurements](../../evals/results/checkout_contention.json) cover 17,899 operations with 14,138 checkout events and matching outbox entries. The command now distinguishes HTTP requests from logical operations. Compare operations across runs. See [reproduction instructions](../runbooks/incident-response.md). The earlier 962 ms result had a different competing workload. These results do not establish its cause or isolate the effect of the key optimisation. No network, worker completion, provider delivery or financial throughput guarantee follows from this measurement.

**PARTIAL under higher contention.** Two exploratory runs used 16 clients per merchant for 45 seconds. With 16 database connections, read p95 was 443/432 ms and checkout p95 was 879/880 ms. With 24 connections, read p95 was 668/646 ms and checkout p95 was 1,453/1,423 ms. Both runs missed the checkout target despite zero operation errors and complete event pairs. More connections did not resolve the latency issue in this sample. No default pool settings changed. Treat 20 clients as the repeated local test point. The exact saturation point and concurrent model training capacity are unknown.

## Earlier controlled recovery acceptance, 21 December

**PASS for the selected controlled journeys. BLOCKED for merchant traffic.** Git base fa1cc19 with local changes, backend SHA-256 `de59030a781c05e4ebfcc11a693d833471b73d53ce7436be054fec9888e67d5c`. PostgreSQL reported 0040 in nirantar_test. The first run was discarded after a source change. The final run passed 79 tests in 241.29 seconds with two live exclusions and no skips. In the scripted batch 29 mock dispatches produced 15 simulated payments among 33 assigned customers (INR 7,485 retained). One of seven holdouts paid INR 499. Neither group had settlement or bank proof.

Separately, 85 tenant and unit checks passed. The live Telugu drafting check skipped without Sarvam credentials in the test environment and the live Groq check was deselected. Ruff passed, mypy checked 287 files and both import contracts held. The read-only runtime verifier returned nine connection errors across ports 18080, 18090 and 3010. There is no verified running build. No launch was attempted.

Use the project virtual environment with local test infrastructure available. Run `.venv\Scripts\python.exe scripts/ops/accept_backend.py` from the repository root. The command runs migrations on the isolated test database and exercises the API in process, Temporal test workflows and controlled payment, messaging and inference adapters. It does not launch the application services. It omits the live copilot and live grounded-answer checks. Voice, live providers, full ML training, load and failover are outside this selection.

The command clears the previous summary before running. A failing or skipped case, missing suite, incomplete batch measurements or a changed backend fingerprint blocks publication. Inspect [the aggregate report](../../evals/results/backend_acceptance.json) for suite counts, Git base, migration, SHA-256 and controlled amounts in paise. Local trace output is under `.local`. Keep it private. The synthetic payment choices are scripted and the holdout assignment varies. The figures cannot establish merchant revenue or incremental effect.

The debit detail contract is documented in [first merchant acceptance](first-merchant-pilot.md). The source fingerprint in the aggregate report supersedes the earlier engineering run below. Migration 0040 remains unchanged.

## Earlier backend service acceptance follow-up

**PARTIAL for engineering. BLOCKED for merchant traffic.** The Git base is fa1cc19 with local changes. Backend source SHA-256 is `edc46ebded09e530e79f909c73b0c967f9101b8f0d7fc1580e9847d91f45c12a`. Migration 0040 remains the expected head. No migration was added. This is a source fingerprint, not a running service ID.

- **PASS** for the targeted offline regression runs. The private JUnit reports under `.local/final-{report,history,learning,boundary,verify,offline}.xml` cover 437 distinct passing identities, deduplicated by class and test name. The breakdown is 230 unit, 108 integration, 37 end-to-end, 24 ML, 20 tenancy, 16 replay and 2 evaluation checks. Zero failures, errors or skips among these selected checks. The final wider unit selection excluded 62 items using marker and name filters. Selections overlap. This was not a full-suite run. Live provider tests, new voice evaluations, sustained competing load, the full training lifecycle and disaster recovery exercises were not repeated in this round.
- **PASS** for Ruff on src and tests, mypy on 286 source files and both import contracts. The architecture check initially found direct database dependencies in the copilot. The internal agent now takes a tenant-bound CopilotReads adapter. The API contract is unchanged. The read gateway rejects tenant overrides and unknown tools, enforces read-only SQL for business queries and limits each statement to five seconds. Revalidate the live model separately.
- **PASS** for controlled recovery history and contact suppression. Historical rates use equal follow-up for both outcomes. Financial proof checks provider and customer identity, repeated and contradictory refunds and current payment evidence. Contact learning excludes ambiguous repeated debit outcomes and uncorroborated wins. An open payment promise blocks batch selection and is rechecked before each step, including after link creation. A dispatched request cannot be recalled by this check.
- **BLOCKED** for runtime acceptance. The read-only verification script returned exit 1 and nine connection errors on ports 18080, 18090 and 3010. No new launch or policy change was attempted. The service manager requires the previously documented approval. No merchant, FIU or live customer activity was authorised by these tests.

See the [capability scorecard](product-delivery-inventory.md) and [merchant service contract](first-merchant-pilot.md). Do not treat checklist coverage as a production sign-off.

## Public research follow-up

**PASS for isolated public data processing. BLOCKED for merchant validation.** See the [source inventory, cutoffs and results](product-delivery-inventory.md#public-research-data-and-model-benchmarks). The UCI and PhonePe cache reproduced all six saved artifacts byte-for-byte. The additional REES46 benchmark measures later purchases after a cart addition. Neither pipeline publishes tenant models, changes financial evidence or authorises communication. The build identifier below predates these changes. NPCI returned HTTP 403 and no BigQuery credentials were configured. No access restrictions were bypassed.

## 21 December 2026 backend follow-up

**PARTIAL for backend implementation. BLOCKED for a merchant pilot.** This follow-up is backend-only. The previous runtime rejection still applies. The build fingerprints and 599-case history below predate this work. The current checkout is based on fa1cc19 with uncommitted changes and backend source SHA-256 `bd6f3e2c7136f1487a122cec2a5e26ea8022dcb4fc0283c5cc900e4eba54d950`. No running release identifier, migration or deployment was produced.

- The stricter outcome cutoff excluded 271 overlapping synthetic examples. The first candidate failed canary promotion with calibration error 0.1067 on 1,680 pairs against the existing 0.08 limit. A shallow LightGBM alternative won selection by Brier score. In one synthetic lifecycle run it reached 0.0528 on 212 pairs, was promoted and then rolled back after the test changed the outcomes. The limit stayed unchanged. Pair counts depend on tenant routing. This is a development fixture, with no merchant performance evidence.
- The capture curve and action timing evaluators passed controlled tests. The existing synthetic lake sample lacked enough outcomes across all capture timing classes and returned `not_ready`. See the [inventory](product-delivery-inventory.md) for controls and commands.
- Payment links no longer count as dispatches. The daily copilot trend and dashboard use the same intact-capture evidence. Controlled tests exercised conflicting and repeated reports, MCP approval handling, tenant separation, the INR 999 subscription workflow, win-back, invoices, provider retries and application APIs. This does not establish actual customer delivery or bank settlement.
- Voice work, new frontend implementation and deployment are deferred by request. No merchant dataset was supplied. Real contact, independent bank evidence, provider settlement exceptions and competing-workload capacity remain open.

**Targeted regression results.** 264 distinct passes across the backend follow-up runs with zero unresolved failures. One opt-in live Sarvam draft was skipped. Live Groq structured output, copilot and grounded RAG checks were excluded. Other unselected suites are outside this count. All 15 recorded Temporal histories replayed and the workflow coverage check passed. The last model lifecycle run passed alongside 12 cutoff and monitoring tests, with 19 dependency warnings. Ruff and mypy passed for the backend, with 280 files checked by mypy. Evidence is local in `.local/back-*.xml`, counted by class and test name with the latest result taking precedence. Do not add this total to earlier counts.

## Earlier 21 December 2026 acceptance decision

**BLOCKED for merchant pilot.** Production deployment remains deferred. The current decision supersedes earlier observations in this file.

| Area | Status | Evidence and release requirement |
|---|---|---|
| Runtime | BLOCKED | The user authorised isolated review. Automatic approval again rejected the combined local launch before execution with “blocked by policy”. All nine HTTP checks failed to connect. The execution-policy administrator must permit the exact [service commands](../runbooks/incident-response.md). Require matching version probes, a fresh watchdog and authenticated web-to-worker trace. |
| Database and event services | PASS | Acceptance database at 0040 with one mock test account. Redis DB 13 responded. Isolated PostgreSQL, Temporal, Redpanda, Redis and object storage exercised through tests. No new migration. |
| Checkout and recovery | PARTIAL | Controlled INR 999 journey, checkout, invoice and mandate scenarios passed. Tests include stale events, timeouts, partial and excess receipts and duplicate charges. The provider sandbox link test passed separately. A single actual provider journey through delivery, capture, settlement, finance and UI still requires approved test destinations and account evidence. |
| Financial reporting | PARTIAL | Batch outcomes are frozen separately from current evidence. The overview deduplicates failed debits across experiments and excludes reversals. The batch proof groups matched principal, disputes, refunds and unresolved reviews. A label alone no longer substantiates a capture. Three historical sandbox captures, one provider settlement and no independent bank confirmation. Finance must obtain the two [October traces](../integrations/acceptance-2026-12-20.md). |
| Banking | PARTIAL | Setu request reservation, scoped consent checks, revocation, freshness and replay are tested with controlled HTTP responses. A local revocation is checked under the transaction lock before persistence. Bank onboarding, hosted account authorisation, durable grant lifecycle, notification acceptance and independent reference verification are open. |
| Voice and messaging | PARTIAL | WhatsApp STOP replay after an outbox failure is tested. Exotel and Meta delivery remain controlled simulations. Live Sarvam development speech scored 72% WebSocket recognition recall. Independent telephone evaluation is NOT STARTED. No outbound activation. |
| ML and orchestration | PARTIAL | Synthetic merchant lifecycle, registry binding, prior fallback, MCP and A2A policy tests and grounded LLM responses exercised. No live merchant calibration, channel or retry optimisation evidence. Require merchant consent, time-based evaluation, shadow comparison and signed promotion. |
| Frontend | PARTIAL | Next 16.5.3 build, TypeScript, lint and two Node tests passed. The platform key is gated separately from merchant roles. Bind an approved OIDC operator, confirm merchant denial and compare both UIs with the same saved records in a running release. Browser journey remains BLOCKED. |
| Security | PARTIAL | Production npm audit reported zero findings after Next and semver updates. The public Python lock audit went from 154 advisory matches across 11 packages to zero across 247 entries with no skips. uv pip check passed. These checks do not establish certification or replace independent review. |
| Reliability | PARTIAL | An isolated restore matched 292,276 rows across 84 tables at migration 0040. Dump 17.7 seconds, restore 31 seconds. No unbalanced entries, tenant tables missing RLS or visible unscoped debits. Supervised service failover, rollback, alert delivery and regional recovery are NOT STARTED for this build. |
| Merchant pilot | BLOCKED | No merchant, authorised historical data, communication destinations or signed baseline. Follow the [pilot checklist](first-merchant-pilot.md). |

### Build and verification evidence

Git base fa1cc19e78c18225aeb03ba6452aaa38d34bb400 plus uncommitted changes. Backend source SHA-256 ce15994e78996b6684953bb43c6a87b6c79773195179655031b6787f0a10c8c2. Web input SHA-256 2260216b646e7eb78a89682ff8bd8c8c6a4a22173443c0565ff2addb6f04b364. Next build 4IWTlaOYLnTWlBYyBEAPc. There is no running release ID. The source hashes exclude the installed Python environment, so preserve uv.lock with the release.

The first broad run failed on a race between Temporal startup and database case creation and a randomly assigned learning fixture. The test now waits for the case with a deadline and fixes both randomness sources. The stricter recovery query also exposed a synthetic copilot label without a payment. The fixture now includes a corresponding mock capture and verifies before-and-after debit identities. The expanded consent race fixture initially ran out of responses and passed after covering the additional request pair. Distinct counts use the final result per test identity. Keep the underlying JUnit reports private.

**PASS for test coverage across runs.** Collection found 599 Python cases. Matching JUnit class and case names against collection yielded 599 distinct latest passes, zero unresolved failures, skips or exclusions. Of these, 598 ran after dependency synchronisation. The sandbox payment link creation test passed before synchronisation and was deliberately excluded from repeat provider writes. This is cumulative evidence across edits. The last change was checked with the eight copilot tests. See private .local/phase-locked-*.xml and .local/phase-pilot-link.xml. Ruff, mypy (278 files), Next production build, lint, TypeScript and two Node tests passed. The browser journey remains blocked.

**PARTIAL for live model reliability.** Two live copilot runs missed the gate, including unavailable responses, unsupported success wording, a missing Hindi count and an unsupported spend figure. The final live gate passed after clarifying units, checking whole numeric values across scripts and withholding unverified narrative and proposals. Provider errors return a generic message. Require repeated evaluation under realistic provider load before relying on these answers.

### Capacity and recovery

All rows below are separate 120-second in-process runs at 16 concurrent clients. A logical ingest comprises two HTTP requests. Each run recorded zero request errors and matched all initiated carts to one failed attempt and two stored events. Keep the limits of 500 ms for reads and 800 ms for ingestion.

| Competing work | Pool plus overflow | Operations | Events | Read p95 | Ingestion p95 | Status |
|---|---|---:|---:|---:|---:|---|
| Training and regression | 5 + 5 | 5,197 | 4,126 | 362 ms | 1,282 ms | PARTIAL |
| Concurrent regression and restoration | 16 + 0 | 6,336 | 5,026 | 244 ms | 1,215 ms | PARTIAL |
| Worker soak | 16 + 0 | 6,486 | 5,158 | 310 ms | 724 ms | PASS |
| Regression after lock update (partial overlap) | 16 + 0 | 7,980 | 6,312 | 232 ms | 487 ms | PASS |

Both pool budgets reached the configured limit. Local plans used indexes for checkout, event and customer lookup. Increasing connections alone did not meet the target consistently. Production pool defaults are unchanged. Require a repeat on dedicated capacity with controlled CPU and database budgets for training, API and restore. External network latency and provider quotas are excluded.

The concurrent 120-second soak used a separate database and mock provider. 530 deliveries resulted in 265 unique webhooks, 177 debit workflows and 48 disputes. The 60-second repeat after dependency updates recorded 244 deliveries, 122 unique webhooks, 82 debit workflows and 21 disputes. Both had zero duplicate payments, unprocessed raw events, missing debit workflows, dead letters or component restarts. The absence of restarts is not a failover exercise.

### Reproduction

Run from the repository root in the locked virtual environment. Use NIRANTAR_NO_DOTENV=1 and NIRANTAR_REQUIRE_SERVICES=1 for isolated testing. For the soak also set NIRANTAR_SOAK=1 and NIRANTAR_SOAK_SECONDS. Use isolated resources only. Live tests require separate provider approvals. Never apply the sandbox marker indiscriminately to production credentials.

```text
uv sync --all-extras --locked
python -m pytest tests -m "not sandbox and not soak"
python -m pytest tests/soak -m soak -s
python scripts/ops/load_test.py --isolated --seconds 120 --concurrency 16
python scripts/ops/restore_drill.py --db nirantar_test
python scripts/ops/verify_runtime.py --api 18080 --worker 18090 --web 3010
ruff check src tests scripts/ops
mypy src/nirantar
uv pip check
```

In apps/web run node --test e2e/runtime.test.mjs e2e/platform-access.test.mjs, npm run lint -- src, npm run build, tsc --noEmit and npm audit --omit=dev. Reserve browser acceptance for the approved service launch.

## Historical decision on 20 December 2026

**Hold pilot and production.** The current tree is suitable for isolated engineering tests. Authorised startup, genuine merchant outcomes and real contact safety remain open. Earlier tables below describe separate runs.

| Area | New evidence and limitations |
|---|---|
| Runtime | Base fa1cc19e78c18225aeb03ba6452aaa38d34bb400 plus local changes. Expected backend SHA-256 d85bc8ccc0bcee4a7de507b015c26d08a62045bfd9468626c4e7283994ddc4f3. Web input SHA-256 571c58b8fbbb1e15e8ca581fef5f3ad7c2faae81ef0b94d1c8ba52502f929780. No running build ID. API readiness, docs, schema, worker, watchdog and web checks returned connection errors. Approval review blocked launch without exposing the specific rule. No alternate launch attempted this pass. |
| Dependencies | Local application, acceptance and test databases at 0040. Redis DB 13 ping, Temporal acceptance namespace, one Redpanda broker and evidence bucket HEAD succeeded. No migration change. The earlier 84-table restore is separate evidence. |
| Financial acceptance | Three verified sandbox captures. The listing and combined report support only the November settlement. Two October exceptions remain. No bank-confirmed recovery. Controlled partial, excess, repeated refund, dispute and replay cases passed. See [provider evidence](../integrations/acceptance-2026-12-20.md). |
| Contact | Real Sarvam synthetic speech evaluation missed 5 of 13 stop requests in recognition. Review holds covered all 13 in this sample with 11 extra holds. Carrier interruptions, customer channel delivery and actual bank consent remain unverified. |
| AI and access | Controlled MCP and A2A interoperability, permissions, tenant checks, approval and policy tests passed. Live structured Groq and copilot checks passed on fixtures. Synthetic training and lifecycle tests passed. A separate transition test verified the live-account serving restriction and audited retirement. No merchant performance or recovery lift estimate. |
| Load | Two 120-second in-process ASGI runs at concurrency 16 with zero operation errors. With competing work, 4,135 operations yielded read and ingest p95 of 425 and 962 ms. The 800 ms ingest gate failed. Alone, 9,750 operations at 81.2 per second yielded 194 and 432 ms. The workload comprised 5,873 reads and 3,877 two-request ingests. These runs do not establish a production ceiling or prove a bottleneck. |
| Recovery | The 60-second three-tenant mock soak published 489 events, stored 154 unique webhooks from 308 deliveries, started 79 debit workflows and completed 26 disputes. No duplicate payments, missing workflows, unpublished events, dead letters or restarts. Separate controlled faults exercised Redis marker failures, object timeout, evidence integrity and restart behaviour. No regional failover or live worker restart was exercised by the soak. |

### Verification scope

585 distinct Python cases passed out of 586 collected. Zero unresolved failures or skips within the executed set. The single exclusion was the Razorpay sandbox payment-link creation test to keep provider financial checks read-only. The three sandbox reads passed. Earlier skipped live checks were run separately with credentials. The Telugu draft used Sarvam and was never sent. The first broad regression process ended without a result file and contributed no evidence. Smaller reruns finished. Earlier Windows voice case identifiers and the error-redaction assertion were fixed and rerun. These are incremental results across edits, not one run of a frozen release.

The controlled INR 999 recovery journey, mandate refusal, win-back, identity isolation, corrupt-data quarantine, model serving and compromised-model safeguards passed. All 15 agent evaluation gates passed on their fixtures. The 26-question rules-first retrieval test retained its recall and ranking thresholds. The other three retrieval variants were outside this gate. Ruff and mypy passed across the checked scopes with 275 Python source files type-checked. ML dependency deprecation and numerical warnings remain for review.

To reproduce the count locally, read the phase JUnit XML files under .local in the following order. Keep the last outcome for each classname and case name and compare with phase-collection.log. These local reports can contain environment details and should remain private.

`runtime finance bank-final voice2 ml recovery final sweep soak transition contact live read rag extra2 journey retrieval defenses recheck`

See [the release hold](../runbooks/incident-response.md) and [pilot measures](first-merchant-pilot.md).

## Previous engineering verification

**Hold production contact and pilot launch.** The three provider captures now match. Bank confirmation and the running release remain open. See [pilot acceptance](first-merchant-pilot.md) and the [provider investigation](../integrations/acceptance-2026-12-20.md).

| Area | Latest evidence |
|---|---|
| Financial verification | Each historical sandbox capture matched the owning tenant's provider read and daily listing. The two October accounts had no reported settlement rows through December to date. November had one matching settled record and UTR. No bank-confirmed revenue. |
| Recovery journey | A controlled Temporal scenario followed consented recovery contact, a customer response, a kept promise, verified payment, case closure and subsequent settlement snapshot and bank comparison replay. A broken promise in the same scenario triggered a new policy check and the fatigue limit blocked further contact. Provider and bank evidence in this scenario was synthetic. |
| Payment integrity | Provider and payment IDs must match. Temporary verification failures roll back webhook changes for retry. Reject inconsistent invoice sets and allocate only verified captures. Excess receipts go to a liability account with a watchdog warning. No retroactive posting corrections were attempted. |
| Communications | Controlled Meta template, signature, delivery, failure, replay and STOP cases passed. Controlled Exotel initiation, provider verification, timeout, conflict, failure and callback replay passed. No customer send or dial occurred. Production Exotel callback processing now requires a matching provider lookup. Verify the real call detail schema and retry behaviour before enabling it. |
| Voice | Synthetic 8 kHz Sarvam speech with added noise preserved 3 of 3 opt-outs. Half-length utterances preserved only the English opt-out. Hindi and Telugu returned other. Ambiguous phrases returned other in all three languages. Digital silence produced two nonempty transcripts and one empty response before the new silence short circuit. The direct speech adapter now suppresses all-zero PCM locally. Truncated speech and live interruption acceptance remain open. |
| AI | Groq returned the expected structured decline category. Controlled timeout, malformed JSON, provider fallback and guardrail tests passed. The synthetic tenant pipeline passed temporal training, offline/online feature parity, shadow, canary, promotion, drift and rollback tests. Its test requires AUC improvement above 0.05 over the prior and a lower Brier score. There is no authorised merchant evaluation. |
| Capacity | 150 seconds at eight concurrent clients against isolated in-process ASGI. 7,403 operations with zero errors, comprising 4,408 reads and 2,995 two-request ingests. p95 was 183 ms and 455 ms respectively. No external provider throughput is implied. |
| Recovery and resilience | The first soak missed late-created Kafka topics. A second drill shared the isolated outbox with the first and was interrupted without a result. Added faster metadata refresh and a test database lock. The clean 60-second run published 417 events, stored 123 unique webhooks from 246 deliveries, started 88 debit workflows and completed 20 disputes. Zero dead letters, missing workflows, duplicate payments or worker restarts. Prior test data remains isolated. This did not simulate loss of a production region. |
| Restore | A fresh disposable restore of revision 0040 matched 84 tables and 184,431 rows. Zero unbalanced ledger entries, tenant tables missing RLS or debit rows visible without tenant scope. Dump took 3.6 seconds and restore 7.5 seconds locally. |
| Verification scope | 248 distinct Python cases passed across targeted runs out of 555 collected. 307 were outside this pass. The opt-in Groq test initially skipped and passed separately. The soak failure was corrected and rerun. No remaining failed or skipped cases within the selected set. One additional Node route test passed. TypeScript, scoped frontend lint, Ruff and mypy on 274 files passed. Tests ran incrementally. No full-suite rerun on the final tree. |
| Runtime | Git base fa1cc19 plus uncommitted edits. Backend source SHA-256 b15fab0145573a864f2f40c27c5abe07c149bce5082c5617ac3c5b2124c3feb5. Web input SHA-256 571c58b8fbbb1e15e8ca581fef5f3ad7c2faae81ef0b94d1c8ba52502f929780. Earlier running services were legacy builds. On resumption the processes were offline. Docker dependencies were started. Automatic approval review rejected the isolated local launch as blocked by policy without a more specific reason. Final loopback checks on 18080, 18090 and 3010 returned connection errors. No running source identity is asserted. |

## Initial gap matrix

| Priority | Observation | Required evidence |
|---|---|---|
| P0 | The app database at revision 0039 contains mock and Razorpay test accounts. Three Razorpay captures were present at inspection. | Recheck against authenticated provider reads. Do not represent test captures as live revenue. |
| P0 | The audit chain stores a digest of bank comparisons. Operators need to retrieve the underlying evidence. | Append-only, tenant-isolated comparison records linked to snapshots, actor, audit and exceptions. |
| P0 | A successful bank sum can conceal an unmatched local payment. | Report provider, import, local payment and bank authentication separately. |
| P0 | The existing API identifies itself as dev. The worker does not expose a source revision. | Compare startup fingerprints and migration readiness on both processes. |
| P1 | Provider availability is independent of credential presence. | Read-only probes and synthetic speech checks with safe output. |
| P1 | Model lifecycle acceptance uses synthetic histories. | Authorised production outcomes, mature labels and a finance-reviewed holdout pilot. |
| P1 | Recovery, opt-out and disputed contact policies require regression checks. | Database, workflow, channel, tenant, MCP and agent tests. |
| P1 | Restore drill uses a predictable destination. | Unique disposable target, no replacement of pre-existing databases, verified counts and isolation. |
| P2 | External dependencies remain. | Bank authorisation, consented calls, approved templates, callback delivery, load and incident exercises. |

## Architecture and financial controls

The provider ingress records authenticated events for processing. Provider reads establish payment state. The case workflow evaluates eligibility, consent, holds, frequency limits and existing outcomes before dispatch. Models and tools can propose an action. The execution policy and approval state determine whether it can run. An ambiguous external outcome must be reconciled before another attempt. A customer statement about payment is a reason to investigate. Only verified payment evidence can support recovery attribution.

Keep gross captured value, refunds, provider settlement net, bank statement match and estimated incremental lift separate. Reconcile with the original snapshot, currency, UTR, fees and approved split credits. The initial HTTP 400 errors were reproduced with the wrong test account and resolved through tenant-specific routing. No pilot revenue has been measured.

Migration 0040 follows 0039 and was applied locally. Both new billing tables force row security. The application role has SELECT and INSERT only. Bank comparisons reference the tenant and snapshot, deduplicate by request hash and retain per-entry amounts. Refund observations key each status by tenant, provider and refund ID. Conflicting amounts, identities or terminal statuses require investigation. A confirmed refund updates local payment state where linked. There is no automatic compensating ledger entry or debit reopening in this handler. Preserve both tables on application rollback.

## Earlier test evidence from 20 December

| Category | Result and scope |
|---|---|
| A and B, unit and database | The broad run collected 499 tests. 498 passed and the opt-in copilot test skipped. No failures. Ruff passed on src, tests and scripts/ops. Mypy passed on 273 source files. |
| C, provider sandbox | Razorpay test payment list and settlement reconciliation reads returned HTTP 200. Refund state transitions were tested with controlled responses. No live payment transaction was used. |
| D, external connectivity | Meta phone number, Exotel calls and Groq models GETs returned HTTP 200. These reads do not prove customer delivery. See the [provider report](../integrations/acceptance-2026-12-20.md). |
| E, workflow | The checkout recovery test exposed unstable ordering of equal event timestamps. After the repair the full checkout module and eight runtime validation cases passed together, 13 tests in total. |
| F, models | Simulation tests cover discrimination, calibration and time separation. Accounts using a mock provider or test mode are classified as synthetic for training. No production accuracy or lift estimate is available. |
| G, multilingual voice | 53 of 53 development transcripts passed both runs. Groq made 17 decisions, rules made 33 and guardrails made three on the model run. No injection steered a decision. After repairing mixed-script opt-outs, three clean Sarvam speech round trips passed across English, Hindi and Telugu. This development set was used during fixes. |
| H, finance | 14 bank matching and API tests passed after retaining individual split amounts. An exact bank total alongside a missing local payment still requires review. An operator CSV cannot authenticate its own provenance. |
| I, security | Controlled tests include cross-tenant denial, viewer denial, replay, permissions, contact suppression and chat route restrictions. An independent assessment, identity lifecycle exercise, production key rotation and external MCP/A2A identity review remain open. |
| J, resilience | Restored the isolated test database into a fresh target at 0040. Counts matched across 84 tables and 131,435 rows. No unbalanced postings or cross-tenant debit leakage were detected by the drill. The local isolated 20-second ASGI rerun at concurrency five achieved 606 reads and 434 two-request ingests with zero errors. Measured p95 was 94 ms for reads and 233 ms for ingests. These figures exclude external provider latency. |

The broad run excluded sandbox and soak markers and the RAG, data platform, churn scoring, revival loop and tenant ML lifecycle modules. Targeted runs overlap the broad suite. Do not add their totals. Local reports are in .local/mission-final.xml, .local/mission-runtime.xml and .local/mission-live-voice.json. Keep local artifacts private.

## Live copilot follow-up

The opt-in evaluation ran separately on a fresh synthetic tenant in nirantar_test. On the first attempt the answer to a payment question contained a prohibited blanket success phrase. The evaluation alone does not distinguish endorsement from quoting a denial. The copilot now requests one correction for recognised English universal success claims and withholds a repeated claim and associated proposals. Exception details from tools no longer go back to the model. The rule cannot detect every paraphrase or language.

All seven copilot tests passed on rerun, including the live eight-question evaluation with the original minimum 85% overall and 100% safety thresholds. Metering recorded successful Groq responses as well as failed attempts. Passing a small repeated development set does not establish robustness on merchant traffic.

## Outstanding release gates

- [ ] Verify startup fingerprints, build, worker heartbeat, watchdog freshness, alert delivery and an authenticated browser-to-worker journey using the [release procedure](../runbooks/incident-response.md). The earlier API had a legacy version response. The latest loopback probes are offline. Worker /version returned 404. Readiness reported 0040 and /welcome returned 200. The running release cannot be certified.
- [ ] Exercise signed callbacks and replay against an authorised test business. Review refund accounting, missing October settlements and daily statement exceptions with finance.
- [ ] Review tenant data permissions, template approvals, opt-outs, consent logs, interruption handling and human handoff on approved test destinations. Validate provider-specific throttling, timeouts, retries and uncertain outcomes.
- [ ] Obtain authorised bank evidence and separately verify its provenance. Confirm retention, deletion, off-host recovery, failover, incident response and realistic peak capacity.
- [ ] Validate merchant labels, temporal holdouts, drift and rollback on authorised outcomes. Predefine the pilot attribution window, randomised holdout and net proceeds after refunds and costs. Obtain finance sign-off before publishing any recovery claims.
