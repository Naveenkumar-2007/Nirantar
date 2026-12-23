# Enterprise product delivery inventory

Voice payment claim triage is available through `GET /v1/finance/voice-payment-claims` for finance approvers. It lists held claims and local reconciliation exceptions without changing financial state. The read-only /approvals/voice-claims screen now builds and awaits authenticated runtime verification. No migration is needed.

The [public recovery experience](../../apps/web/WORKFORCE.md) shows a simulated transaction across seven stages of a Three.js network. It includes an isolated simulator, device voice preview, and supporting product pages. Authenticated runtime and physical-device testing remain open.

[Offline INR conversion and volunteer recording](../integrations/acceptance-2026-12-20.md#local-comparison-and-voice-rehearsal) work without provider keys. No schema change.

The acceptance database is at 0043 after a verified restore and migration rehearsal. Managed endpoints remain offline. The [October review](../integrations/acceptance-2026-12-20.md#october-settlement-exceptions) found two confirmed sandbox captures and no corresponding settlement evidence.

Checkout event ingestion and four dashboard reads now authenticate API keys inside the tenant transaction used for the operation. Permission and revocation checks still run on each request. The overview reads headline counts in one database statement. See the [latest measurements](production-acceptance.md).

Tenant drift monitoring compares individual feature distributions without computing correlations. The synthetic tenant lifecycle passed with runtime warnings treated as errors. Merchant performance remains unverified.

**22 December 2026.** Migration 0043 adds indexes for debit evidence and experiment exposure. Concurrent lake writers now have bounded handling for rejected commits and tests for uncertain outcomes and stale tenant partitions. Local restore and migration rollback passed on the soak database. During the full suite, 16 checkout clients met latency targets while 32 missed them. See [current measurements](production-acceptance.md). Managed runtime, external provider acceptance and merchant traffic remain blocked.

The controlled backend demonstration covers failed subscriptions, checkout recovery, mandate repair and retries, overdue invoices, payment promises, provider outages and consented win-back. Shared financial checks now appear in both subscription debit detail and batch reporting. See [run instructions](production-acceptance.md).

The binary prediction logger pins the resolved MLflow version across concurrent champion changes and validates every probability pair before writing. The offline registry checks for missing and non-finite evaluation metrics. A local promotion race is covered by a temporary two-model registry in `tests/integration/test_serving.py`.

Webhook handling includes signed duplicate detection, conflict records for changed content, worker-side digest verification and bounded retries. Webhook conflict records require 0042. Current schema head is 0043. See the [incident runbook](../runbooks/incident-response.md) for response codes and reconciliation.

Local replay covers broker acknowledgement loss, a failed replay reopening for review, concurrent operator requests and duplicate detection with Redis after recreating the consumer. After earlier 32-client latency misses, two 120-second runs with shorter dashboard transactions passed at 16 clients per synthetic tenant. They used a fixed ten-connection pool and in-process requests. Network and worker capacity, supervised failover and rollback remain open.

## Backend capability checks for the first business service

Each row has five checks. Scores describe the listed scope. They do not estimate effort, certify security or predict a successful pilot. Earlier implementation estimates used different criteria. Frontend work and deployment are outside this score.

| Area | Passed | Completed checks | Open checks |
|---|---:|---|---|
| Merchant API and operations | 4/5 | Tenant onboarding, scoped keys, import validation, failure report | Signed-in merchant acceptance |
| Checkout and subscriptions | 4/5 | Webhook validation, replay handling, checkout recovery, bounded mandate retries | Authorised provider journey |
| Receivables | 4/5 | Invoice ageing, partial allocation, promise tracking, dispute escalation | Merchant accounting tie-out |
| Payment accounting | 4/5 | Capture verification, duplicate charge handling, refund evidence, dispute exclusions | Resolve both October settlement exceptions |
| Setu banking | 2/5 | Seven sandbox finance routes, encrypted consent and account binding, credit review, changed-statement rejection, internal relay and revocation checks | Hosted FIU linking, authenticated provider notification lifecycle, independently confirmed bank credit |
| Data engineering | 4/5 | Public data integrity, isolated tenant pipelines, time-aware windows, reproducible evaluation | Authorised merchant history |
| ML and MLOps | 3/5 | Synthetic promotion and rollback, drift checks, public and offline benchmarks | Merchant calibration, prospective channel and timing validation |
| GenAI and RAG | 4/5 | Structured responses, retrieval, citation validation, unsupported amount suppression | Repeated live evaluation after tool changes |
| Agent orchestration | 4/5 | Triage, eligible action selection, approval boundary, dispatch checks | Interrupted provider journey on a running release |
| MCP | 4/5 | Discovery, scope enforcement, idempotency, client integration | Merchant client acceptance |
| A2A | 4/5 | Trusted identity, replay rejection, task binding, controlled interoperability | Independent partner verification |
| Non-voice messaging | 3/5 | Template handling, opt-out persistence, controlled callbacks | Approved test delivery, signed provider callback trace |
| AI and platform security | 4/5 | Tenant separation, access control, compromised-model tests, import boundaries | Independent security review |
| Reliability | 4/5 | Workflow replay, isolated restore, mock worker soak, repeated two-tenant checkout load at 16 + 4 clients | Supervised failover and rollback |
| Service runtime | 2/5 | Infrastructure preflight, in-process API tests | Running API, running worker, matching release and watchdog trace |
| Voice (deferred) | 2/5 | Development speech evaluation, conservative suppression | Independent speaker evaluation, live interruption handling, authorised carrier acceptance |

The first 15 rows cover 54 of 75 checks. Voice is excluded until the next phase. Unresolved mandatory approval, consent or financial gates block release regardless of the total. See [pilot services](first-merchant-pilot.md) and [acceptance evidence](production-acceptance.md).

## Delivery status on 21 December 2026

The [acceptance report](production-acceptance.md) controls release decisions. Earlier inventory entries record history. The product is **BLOCKED** for merchant contact.

| Surface | Status | Evidence and outstanding work |
|---|---|---|
| Payment evidence | PARTIAL | Checkout verifies before posting, rejects conflicting replays and preserves capture against late failures. Overview deduplicates debit outcomes. Closed batches retain gross outcomes and expose current settlement, refund and dispute evidence. Two October traces and independent bank proof remain open. |
| Merchant operations | PARTIAL | Batch detail displays delivery, replies, retry, promise, dispute, opt-out, incorrect-contact and cost measures. The cost endpoint accepts finance attestations. The signed-in UI journey is still blocked. |
| Platform console | PARTIAL | The server checks the OIDC issuer, subject, session lifetime and demo mode before presenting the platform credential. Sidebar and search hide the page for other users. Require a live role-separated browser check. |
| FIU and communications | PARTIAL | The trusted FIU client supports pending consent, renewal, session creation, current consent, revocation and review. WhatsApp commits message deduplication, consent changes and outbox together. No bank onboarding, account-linking evidence or authorised outbound carrier test. |
| AI and models | PARTIAL | Registered models must match tenant, model and feature set. Unavailable models or invalid predictions fall back to an eligible version or prior. Predictions record failure classes. No merchant-specific probability, channel, timing or uplift results. |
| Voice | BLOCKED | Optional Sarvam WebSocket recognition processes interim text on bounded audio. Exotel default client stays disabled until reviewed. Independent speech data and full-duplex telephone testing are missing. |
| Reliability | PARTIAL | Automated restore, isolated traffic and supervised worker tests succeeded. Competing training workloads exceeded latency limits. Service-level failover and release rollback still need approval. |

### Public research data and model benchmarks

**Cart follow-up.** The separate [October 2019 cart report](../../evals/results/public_research_v1/cart_metrics.json) uses Mikhail Kechinov's [eCommerce Events History in Cosmetics Shop](https://www.kaggle.com/datasets/mkechinov/ecommerce-events-history-in-cosmetics-shop) from [REES46](https://rees46.com/). The original authors retain rights. Keep the raw data local for research. The public-data importer is separate from production authorisations.

Run `python -m nirantar.ml.public_cart --fetch` once from the repository root. Subsequent offline runs use `python -m nirantar.ml.public_cart` or the manual Dagster asset `public_cart_benchmark`. The downloaded archive is pinned to version 6 and checked before parsing. Only aggregate metrics are saved. A temporary CSV is removed after evaluation.

The unit is the first observed item added by each shopper in October. Simultaneous first items are resolved by lowest product ID. Purchases or removals of that item in the first 30 minutes exclude the shopper. The target is a purchase of that same item after 30 minutes through hour 24, including across sessions. October 1–20 supplied 93,665 training examples. October 21 separated the outcome windows. October 22–30 supplied 15,965 test examples. October 31 lacked full follow-up. Features use only the first 30 minutes. No customer identifiers enter the estimator.

There were 1,402 positives in the test period. Observed purchase rates changed from 4.23% to 8.78%. ROC AUC was 0.703 and Brier was 0.0807 versus 0.0822 for training prevalence. The gain is modest. Cart additions do not establish checkout or failed payment, and this dataset has no intervention assignment. No recovery attribution, consent or customer contact follows from the benchmark.

The [version 1 report](../../evals/results/public_research_v1/metrics.json) records two independent public-data experiments. These inputs never enter merchant tables, recovery metrics, policy settings, the tenant model registry or agent tools. Both models train in memory and exit after evaluation. The separate Dagster asset in `src/nirantar/data/public_job.py` has no schedule or tenant partitions.

| Data and treatment | Result on later observations |
|---|---|
| [Online Retail II](https://doi.org/10.24432/C5CG6D), D. Chen (2012). Of 1,067,371 lines, 19,494 were cancellation lines and 243,007 lacked a customer ID. Counts can overlap. Excluded cancellations, incomplete lines and nonpositive quantities or prices. Removed 776 repeated order aggregates across workbook sheets. | 36,969 eligible orders. Fit logistic regression on 3,349 customers at March 2011 and test on 2,772 at September 2011. Predict a positive order over 90 days from the previous 180 days. ROC AUC 0.732, Brier 0.232 versus 0.272 for constant training prevalence. Calibration error 0.174 limits use of individual scores. Customers may recur across windows. |
| [Online Shoppers Purchasing Intention](https://doi.org/10.24432/C5F88Q), C. Sakar and Y. Kastro (2018). Only arrival attributes enter training. Excludes page value, bounce and exit measures, durations and other within-session information. | 12,330 sessions. Train on 7,605 earlier sessions and test on 4,725 November and December sessions. ROC AUC 0.599, Brier 0.166 versus 0.171. The label describes purchase within a session. There is no checkout-start or retry label. |
| [PhonePe Pulse](https://github.com/PhonePe/pulse/tree/1239e9fa2c930c9a985c8bc9ab7d68da23e0b71c). National registration and transaction totals from 2018 Q1 through 2026 Q3. | [35 quarters](../../evals/results/public_research_v1/india_quarterly.csv). Merchant registrations are snapshots. Avoid summing them across quarters. The counts cannot identify individual merchants, failed payments or recoveries. |

The UCI datasets are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Preserve [source attribution](../../evals/results/public_research_v1/SOURCES.txt) and the [Pulse licence](../../evals/results/public_research_v1/pulse-LICENSE) when sharing outputs. The monthly UK table has partial coverage in December 2011. Brier measures probability error, with lower scores preferred. A seasonal shift in purchase rates affects both experiments. Neither measures incremental recovered money.

Run from the repository root with the data and ML extras installed.

```text
uv sync --locked --all-extras
python -m nirantar.ml.public_research --fetch
python -m nirantar.ml.public_research
python -m pytest tests/ml/test_public_research.py
```

The first invocation fetches missing files. The second uses the local cache only. The importer checks the pinned digest for all 73 inputs before fitting. Keep the raw cache under `data/raw/public_research` outside Git. Aggregate reports go to `data/processed/public_research`. For a new source release, review attribution, schemas, coverage and checksums before changing the snapshot pin. No private merchant access or billing is required.

### Backend follow-up before voice and UI work

| Change | Operational limits |
|---|---|
| Failure and churn training | M1 uses first-attempt time, M6 requires a mature 60-day window for both classes and M13 uses the churn event. Outcomes reaching the next window are excluded. A smaller LightGBM candidate competes on the selection window. Mandatory offline and online gates still apply. |
| Capture timing ML | Offline multinomial logistic regression estimates cumulative first capture within 1, 7 and 30 days after a failed first attempt. Uses method, failure category and local time. A later refund does not erase the historical capture. This cannot certify retained revenue or settlement. |
| Action timing ML | Separate logistic models evaluate observed WhatsApp inbound activity within 24 hours and retry capture corroborated by payment identity, provider, customer, amount, currency and debit. These are historical associations. Neither authorises a retry or chooses an optimal channel. |
| Copilot and recovery orchestration | The daily trend uses the overview's intact capture query. A payment link alone no longer creates a communication exposure. Cited tools must have succeeded. Rule identifiers must come from retrieved rules. INR-prefixed amounts require minor-unit evidence. This does not establish semantic correctness of all generated text. |
| Agency updates | Internal callers must bind customer_id on the lender's outbound handoff and pass the signed update to record_agency_attempt. The helper authenticates it, so do not call accept separately for that update. An active task must match the reporting agency and skill. A fresh signature for the same task, channel and timestamp cannot add a second contact. No financial posting occurs. |

#### Offline evaluation

Run the following only with an isolated synthetic tenant or an authorised tenant in the configured database and lake. Replace TENANT_ID with its identifier. The commands use the existing database and lake configuration. Neither persists a production model nor dispatches an action.

```text
python -m nirantar.ml.recovery_curve --tenant TENANT_ID
python -m nirantar.ml.action_eval --tenant TENANT_ID
```

Outputs are aggregate JSON. Exit 1 and status `not_ready` indicate missing evidence for one or more models. Test time starts at the 80th percentile of eligible prediction times. Training labels must be known strictly before that boundary. Both reports require at least 100 training and 30 test observations plus outcome coverage. These are development minimums. Baseline Brier uses the training prevalence. Compare with held-out Brier, calibration error, ROC AUC and average precision. No new database migration is required.

The WhatsApp metric includes any reply, including opt-outs, and excludes overlapping sends. Never optimise it as a stand-alone business objective. Randomised channel and timing allocation with consent and a holdout is still needed to measure incremental effects. Source labels reflect the tenant configuration and do not prove merchant authorisation.

### Data flow

```mermaid
flowchart LR
    Provider --> Ingress --> Outbox --> Redpanda --> Temporal
    Temporal --> Policy --> Approval --> Channel
    Channel --> Callback --> Suppression
    Provider --> Verification --> Ledger --> Report
    Provider --> Snapshot --> Comparison --> Report
    Bank --> Consent --> Comparison
    Report --> Merchant
    Report --> Finance
```

The worker resolves the owning account. The gateway checks tenant and tool permissions. Outreach requires a valid policy decision. A model cannot establish payment or bank evidence. Reported captures, subsequent adjustments and bank credit have separate evidence paths.

## Earlier delivery boundaries on 20 December 2026

| Component | Implemented | Remaining gate |
|---|---|---|
| Collections | Retry sweeps isolate provider failures. Signed events route by recorded provider. Repeated refund approvals check the stored refund ID. | Reconcile uncertain issuance before resubmission. Verify reversals and absent settlements. |
| Finance | Payment recheck compares saved snapshots. Pending settlement rows stay visible. Disputes reject conflicting identity, amount and terminal state. | Independent bank evidence and dispute cash adjustments. |
| Banking | Trusted Setu reconciliation checks consent twice and records denials and comparisons. | FIU onboarding, authenticated notification delivery and real statements. |
| Voice | Interrupted or ambiguous requests trigger review. A model alone cannot schedule a callback or promise-based payment link. | Independent recordings and live telephone interruptions. Keep automated outbound disabled. |
| ML | Training checks tenant, provenance, labels, unique cycles, timestamps and finite values. Serving excludes incompatible features and blocks registered synthetic models for live accounts before rollout retires them. | Authorised historical and prospective cohorts including contact optimisation. Validate priors separately. |
| Operations | Redis marker errors retry. Evidence reads verify tenant, bucket and digest. Release verification includes API docs and schema. | Approved launch, signed-in journey, alert routing and supervised recovery. |

See the [latest results](production-acceptance.md) for current evidence and earlier observations.

Updated 20 December 2026. Scope includes backend, merchant operations, platform administration, demo, AI and frontend. Production readiness requires evidence from a merchant environment.

See the [acceptance matrix and evidence](production-acceptance.md), [account checks](../integrations/acceptance-2026-12-20.md) and [release procedure](../runbooks/incident-response.md). Local verification and production acceptance are tracked separately.

## Revision 0040

The [latest verification](production-acceptance.md) and [first merchant protocol](first-merchant-pilot.md) supersede earlier local runtime observations. The three historical Razorpay sandbox captures are verified. Two still lack provider settlement evidence. The latest checkout has no verified running release.

* POST /v1/finance/payments/{payment_id}/recheck accepts a local payment ID and requires finance approval permission. It selects the tenant's connected provider, checks the provider reference, currency, amount and status, then appends payment.rechecked to the audit trail. Inspect capture_matches, requires_review, reason and evidence_hash. A match does not establish settlement or authorise a refund.
* Late WhatsApp failures cannot downgrade read or delivered messages. Production Exotel terminal callbacks require a matching call lookup. All-zero PCM bypasses Sarvam transcription. The Setu session adapter is contract-tested only and requires independently validated consent and bank references.
* Excess invoice credits post to liability:unallocated_receipts and trigger a finance warning. Refund observations, unallocated amounts and absent settlement evidence require finance review.

* Signed refund events trigger authenticated provider lookups. The handler records observations and flags inconsistencies. Finance must resolve reversals and subsequent ledger corrections.
* GET /v1/finance/settlements/snapshots/{snapshot_id}/bank-comparisons returns tenant-scoped, newest-first history with actor, evidence reference, timestamp and result. Use finance approval permission. The limit defaults to 20 with a maximum of 100. Offset starts at zero. The POST described below returns comparison_id and created_at. Replaying the same statement, reference and split instructions for the same snapshot returns the original comparison.
* Inspect amount_minor_by_entry for each split. Check requires_review and local_exceptions even when all_matched is true. Watchdog checks include outstanding bank reviews and dead provider events.
* Concurrent carts sharing a customer now serialize customer creation. Event IDs cannot be reused across sessions. Checkout history breaks timestamp ties by receipt time and event ID.
* External tenant chat requires provider-specific authorisation. Calls have stream duration and inactivity bounds. Synthetic speech testing identified mixed-script opt-out handling that is now covered in the voice evaluation.

| Workstream | Implemented foundation | Remaining acceptance work |
|---|---|---|
| Merchant identity | Tenant accounts, OIDC, API roles and row isolation | Exercise invitation, revocation, credential rotation and tenant offboarding through the operator flows |
| Payments | Razorpay adapter, signed ingestion, deduplication, reconciliation and ledger | Settlement import, fee and refund reconciliation, capture timestamps and unmatched payment resolution |
| Recovery | Subscription, checkout, invoice, mandate and promise workflows | Coordinate campaign suppression across workflows, approval expiry and dispatch crash recovery |
| Merchant operations | Queue, batch launch, approval, inbox and proof APIs | Finance export, historical import validation and exception ownership |
| Administration | Business provisioning, role keys, configuration and incident tools | Privileged access review, support access audit, tenant quotas and onboarding status |
| Demo service | Synthetic business, mock provider, guarded presenter sessions, scenario selection, key expiry, reset and overview labels | Show labels throughout the frontend and verify the presenter journey |
| ML | Tenant features, training, calibration, promotion and drift rollback | Real merchant labels, label maturity checks and demonstrated incremental recovery |
| Agents and GenAI | Specialists, conductor, structured LLM gateway and evaluation fixtures | Versioned release evidence across language, tenant policy and dependency failures |
| MCP and A2A | Tool gateway, scoped tools and protocol tests | External client interoperability and delegated identity acceptance tests |
| Voice | Speech adapters, approved scripts, intent gates, case holds, wrong-number suppression and call replay protection | Consented calls with live audio, interruptions and independent multilingual evaluation |
| Security | Roles, tenant isolation, policy gateway, audit, secrets and security tests | Deployment threat review, retention enforcement and operational access review |
| Operations | Compose stack, workers, alerts, runbooks, local restore and load tests | Production capacity, off-host restoration, failover and rollout rehearsal |
| Frontend | Existing Next.js merchant and customer surfaces | Validate all screens against final APIs, role behavior, accessibility, empty states and failure recovery |
| Business service | Recovery measurement and provider integrations | Merchant agreement, pricing assumptions, support ownership and a finance-reviewed pilot |

## Completion assessment

An overall percentage would imply equal weight for unequal tasks and verified production behavior that has not been established. The product has broad implementation coverage and a tested subscription recovery path. Enterprise acceptance remains open for every workstream above. Track completion by evidence and dependencies.

## Delivery sequence

1. Finish financial evidence and reconciliation. Add per-item provider references, explicit payment observation and capture times, settlement records, adjustments and traceable finance exports. A finance operator must reconcile every reported amount.
2. Finish action execution reliability. Persist dispatch intent, enforce current consent and campaign bounds at execution, reconcile uncertain provider results and verify simultaneous stop, approval and payment events.
3. Finish merchant and administrator operations. Provide backend-supported onboarding, account health, restricted support actions, import review, exception assignment and tenant lifecycle controls.
4. Finish AI release evidence. Run language and intent evaluations, model baseline comparisons, provider failure tests and release rollback tests. Record versions and data provenance.
5. Finish a repeatable demo service. Create isolated synthetic tenants, scenario playback, reset and visible environment identity. Demonstrate provider sandbox connectivity separately with external receipts.
6. Complete the frontend against those APIs and run complete merchant, admin and demo journeys.
7. Validate deployed operations and conduct a merchant pilot with agreed cohort, contact limits, holdout and reconciliation.

## Current implementation increment

The batch proof API now includes payment evidence for each debit item, including provider ID, amount, currency, current provider status, provider creation time, first observation time and source event ID. These are live evidence records. The previously stored closed recovery outcome remains the batch close result. Settlement and capture timestamps still require their own records and lifecycle semantics.

## Finance export and policy precedence

The authenticated GET /v1/recovery/batches/{batch_id}/export.csv endpoint exports the tenant-scoped batch proof with source payment references and timestamps. Recovery value appears once per item even when several payment attempts are present. Spreadsheet formula prefixes are escaped. Responses prohibit caching.

Tools configured to always require approval retain DENY and REQUIRE_MORE_INFORMATION decisions from policy. Approval is requested only when the underlying policy permits the action or independently requests approval. Regression coverage verifies that the contact window denial is enforced in both preview and execution.

This increment adds traceability and policy enforcement. Settlement allocation and uncertain-action operator resolution remain open requirements.


## Verified backend increments

- Operator resolution is available through GET /v1/actions/uncertain and POST /v1/actions/{action_id}/resolve. Review permission, tenant isolation, evidence references, active-execution protection, idempotent resolution and approval rechecking have regression coverage. An operator attestation changes action state only.
- GET /v1/finance/settlements reads Razorpay's monthly report through the tenant provider account, matches payment references and reports net provider credits by currency. Refund references are matched separately. Bank statement verification and durable reconciliation snapshots remain outstanding.
- The Sarvam live benchmark completed its external speech requests using synthetic clean audio. Intent agreement was 3/3 Telugu, 2/3 Hindi and 3/3 English. One Telugu reply turn took 1333 ms. These samples are too small to establish general accuracy. The benchmark's Windows output encoding failure was corrected after the result file was saved.

Settlement adapter reference https://razorpay.com/docs/api/settlements/fetch-recon


## Bank matching acceptance

POST /v1/finance/settlements/snapshots/{snapshot_id}/match-bank accepts an evidence reference and normalized bank credit entries. It requires finance approval permission. Matching uses exact UTR, currency and net settlement credit. Duplicate bank IDs are rejected, multiple credits sharing a reference are ambiguous, and missing provider references remain exceptions. The audit records the submitted evidence reference and match result. Input is explicitly operator-supplied, with no claim of direct bank authentication.

The initial implementation supports positive bank credits and exact references. Bank feed ingestion, signed statement authenticity, split transfers and exception assignment remain open.


## Case ownership and membership lifecycle

GET /v1/cases lists tenant-scoped operational cases with status filtering. POST /v1/cases/{case_id}/assign records an operator label and note, checks the expected previous assignment under a row lock, and audits reassignment. Assignment leaves workflow and financial state intact. Assignee labels currently support external operational identities and do not grant access.

DELETE /v1/team/members/{user_sub} disables the tenant membership, audits removal and protects the last active owner. OIDC authentication reloads memberships for subsequent requests. Service API keys remain independent credentials and require their own revocation.

## Local runtime acceptance

The isolated worker uses NIRANTAR_NO_DOTENV, separate PostgreSQL and Redis databases, TEMPORAL_NAMESPACE, NIRANTAR_KAFKA_TOPIC_PREFIX and NIRANTAR_BRIDGE_GROUP. A scheduled synthetic debit committed to PostgreSQL reached a running Temporal workflow through the relay, Redpanda and the bridge. Demo onboarding rejects external payment credentials before calling the provider.

Batch measurement uses capture observation time when present and falls back to the earlier timestamp logic for legacy rows. The window measures gross captured value, including payments that later reached a refund state. Net receipts belong to reconciliation. Batch dispatch checks stop, expiry and payment status between external steps. The WhatsApp handler verifies debit ownership and status before sending. An already accepted external request still needs provider reconciliation.

Tenant administration supports atomic key replacement with the existing principal and expiration. The response returns the replacement credential once, and the rotation audit contains only key IDs.

## Presenter sessions

Use a dedicated local demo database with migrations applied and a separate worker namespace. Run these commands from a clean PowerShell session with no provider credentials. The seeder returns bearer keys once. Keep the terminal private and avoid redirecting the output to a log.

```powershell
$env:NIRANTAR_NO_DOTENV = "1"
$env:NIRANTAR_DEMO = "1"
.venv/Scripts/python.exe -m nirantar.demo.seed --session-hours 2 --customers 10 --scenario recovery
.venv/Scripts/python.exe -m nirantar.demo.seed --session-hours 2 --customers 10 --scenario unrecovered --reset
```

Set DATABASE_URL and REDIS_URL to the dedicated services before use. Reset prompts for the current presenter owner key. It creates a different tenant, revokes the old tenant's existing API keys and preserves the old audit and ledger. It does not delete records or terminate independent OIDC sessions. The four scenarios are mixed, recovery, unrecovered and on_time. They control simulated subscription events. Checkouts run independently. GET /v1/overview includes demo and demo_scenario. No scenario establishes merchant revenue or incremental lift.

## Review and evidence

* A voice report of hardship, disputed payment or prior payment places a hold on nonmandatory contact evaluated by the shared contact policy. POST /v1/cases/{case_id}/release-contact-hold requires approval permission and an evidence_ref. It releases only the specified case hold. It does not settle a payment, reinstate consent or close a dispute. A wrong number blocks voice, WhatsApp and SMS to that customer record.
* POST /v1/finance/settlements/snapshots/{snapshot_id}/match-bank accepts either credits or statement_csv plus evidence_ref. Use the exact CSV header `entry_id,utr,currency,amount_minor` and positive integer amounts in minor units. Optional approved_splits is a list of groups of entry IDs. Each group must include all entries for a single UTR and currency. A matched split requires equality with the net provider amount. The SHA-256 digest identifies the submitted evidence. Bank authenticity remains unverified.
* Run `.venv/Scripts/python.exe -m nirantar.evals.voice --rules-only --out .local/voice.json` for transcript checks. Reports record dataset and code fingerprints. Accuracy gates apply separately to English, Hindi and Telugu. A model evaluation must use the model for at least one decision. This development set was used to tune rules and cannot estimate field performance.
* ML training uses NIRANTAR_ML_THREADS to bound each LightGBM fit, defaulting to two threads. Training rejects unusable temporal windows. Rollout compares predictions made at the same time and excludes conflicting labels and outcomes unavailable by the evaluation cutoff.
