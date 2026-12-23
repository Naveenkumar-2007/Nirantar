# Enterprise recovery backend and first merchant pilot

## Product decision

Start with one INR subscription merchant, Razorpay provider-managed subscriptions and one merchant-approved WhatsApp template. This path already exercises tenant isolation, payment matching, retry coordination, policy, customer-level assignment and financial evidence. Pilot success means a finance operator can reconcile a closed batch to provider records and explain every contact or suppression. The existing fixture in tests/e2e/test_recovery_batch.py uses 40 synthetic subscribers and a mock provider. Its receipts are engineering evidence only.

## Keep and extend

| Component | Current evidence in the repository | Next acceptance gate |
|---|---|---|
| Event ingestion | payments/ingress, processing, PostgreSQL outbox, bridge and Temporal replay histories | Replay a merchant sandbox delivery twice, interrupt the worker after persistence and reconcile the same obligation exactly once. Scope identifiers by merchant, provider account and mode. |
| Recovery execution | DebitCycleWorkflow, RecoveryBatchWorkflow, policy gateway and approval executor | Exercise the provider's retrying, halted, already-paid, opt-out and uncertain-dispatch paths. Recheck eligibility at dispatch. Enforce a finite campaign budget and deadline across retries and approvals. |
| Money and proof | Matched captures, ledger, experiments and per-item close records | Reconcile gross captured, refunds, overpayments, chargebacks, fees and settled cash as separate measures. Investigate unmatched references in an operator queue. |
| Predictive ML | ml/gates.yaml, tenant model tests and ADR-0007 | Train from consented merchant history using features available at decision time, chronological splits and mature labels. Record data lineage, sample counts, calibration, segment error and model version. Keep the cold-start baseline when evidence is sparse. |
| Agent and language stack | Conductor, specialist agents, LLM gateway, MCP, A2A and voice adapters | Permit structured proposals from models. Resolve account, amount, payee and hosted link server-side. Apply the same tenant identity, scope and policy checks to a delegated request as to a direct tool call. |
| Operations | Service runner, incident runbook, backup and restore scripts, alert definitions | Demonstrate a restore on isolated infrastructure, replay from a checkpoint and compare the reconstructed ledger. Alert on oldest unprocessed event, unknown provider results, unreconciled amounts and sends after suppression. |

## Runtime contract

1. Verify the provider signature on the raw request bytes, map the integration to a tenant, and commit the event before acknowledging delivery. Dedupe both the delivery and the underlying financial operation. Store an event reference, observation time and source timestamp. Razorpay documents asynchronous delivery, retries and duplicate event IDs. [Provider webhook contract](https://razorpay.com/docs/webhooks/)
2. The worker links the failure to a debit. A bank incident or an active provider retry defers outreach. A verified capture closes the obligation. Conflicting provider observations trigger reconciliation. A customer can have several open obligations, so match by stable provider references before considering amount or timing.
3. Assign at customer level before intervention. Persist eligibility, assignment and model version. The model ranks permitted actions under merchant budget and channel capacity. Channel selection includes waiting. The policy gateway checks consent, local time, attempt count, disputes, promises, current balance and tenant kill switch. An uncertain external send enters reconciliation before another send.
4. The channel adapter uses an approved template and a provider-hosted payment page. Tie the external receipt to an action ID. On opt-out, suppress future contact across outstanding workflows according to the customer's preference. A dispute suspends collection and goes to an authorized merchant operator. An active promise pauses pursuit until its agreed date.
5. At batch close, retain a fixed result per customer obligation. Show assigned customers, contacted customers, verified recoveries and value by arm. Report incremental gross recovery as treatment count times the difference in mean verified value per assigned customer. Subtract incremental channel and operating costs for contribution. Show uncertainty and insufficient-sample status. A later refund or correction belongs in a dated reconciliation adjustment with a link to the original close.

## AI security and wider rollout

Use tenant-scoped retrieval, redact personal details before model calls, and keep transcripts and recordings under merchant-specific retention and access controls. Treat transcripts, uploaded invoices and retrieved passages as untrusted data. Validate structured outputs against a closed set of intents. Bind approvals to tool arguments, tenant and expiry. The gateway owns execution credentials. Record the policy decision, tool version, provider receipt, model version and correlation ID without copying secrets into logs.

Evaluate Hindi, English and Hinglish utterances separately for stop, dispute, wrong number, ambiguous amount and promise date. Send low-confidence financial commitments to an operator for confirmation. Assess latency, transcription errors and prohibited contacts alongside recovery. Extend to checkout only after cart expiry and inventory reconciliation work. Add B2B invoices after partial payment, credit-note and dispute allocation work. Enable mandate debits only after the merchant and provider validate mandate status, notice delivery and retry ownership for that rail.

## Release evidence

| Milestone | Evidence required to advance |
|---|---|
| Isolated integration | Signed provider test events through the deployed ingress, verified receipts, expired-window and duplicate tests, a restored database, cross-tenant isolation tests and an operational stop drill. |
| Merchant shadow run | Signed merchant authorization, configured test/live separation, reviewed policies and retention, matched historical balances, audited model outputs and zero customer contact. Merchant and qualified reviewers confirm the rules applicable to its payment rail and channels. |
| Bounded pilot | Merchant-selected cohort, fixed spend and contact caps, randomized holdout, consented recipients, named escalation owner, provider-confirmed payments and a finance-reviewed batch close. |
| Expansion | Replicated merchant results with uncertainty, acceptable complaint and opt-out rates, reconciled net proceeds and rollback evidence. Promote learned targeting only if it beats the existing baseline at the same contact capacity. |

Record real observations with merchant ID, environment, interval and source. Keep simulated metrics labeled in development. Merchant authorization, provider onboarding, channel approvals, real labels and a finance-reviewed reconciliation are external dependencies for a live result.

## Implementation order after the batch and account-mode changes

1. **Finance evidence.** Extend the batch report with the matched provider payment ID, currency, amount, verified capture time, settlement reference and adjustment references. The current time filter uses the payment creation time where available. An authorization created before a batch can capture during it. Preserve both clocks and test this lifecycle before quoting event-time uplift. Reconcile a closed report against a merchant export down to individual paise.
2. **Dispatch reliability.** Persist the selected account, consent revision, outstanding balance and policy version with the intended action. Coordinate stop, approval and dispatch so a queued approval cannot send after expiry. Exercise a worker crash after provider acceptance and before receipt persistence. Require a definitive provider lookup or human review before repeating an ambiguous action.
3. **Experiment integrity.** Track other workflows contacting the same customer in the measurement interval. Suppress competing discretionary outreach or record the standard-care intervention consistently in both arms. Count mandate repair separately from paid obligations. Review sample size, refund horizon and reporting window with the merchant before assignment.
4. **Model serving.** Log point-in-time features, prediction timestamps, model versions, policy decisions and delayed outcomes under a common obligation ID. Compare the tenant challenger against the current policy on identical eligible cases. Measure net recovery, opt-outs and calibration by language and payment method. Roll back automatically to the versioned baseline if a promotion gate fails.
5. **Tenant rollout.** Provision separate staging and production databases, provider accounts, webhook endpoints and channel credentials. Exercise key rotation, tenant export and erasure, audit access, restore and replay. Capture the service-level targets from merchant volume and support commitments. Run peak-load and dependency-outage tests against those targets before expanding.

The payment-mode change intentionally makes a production deployment with only a test connection report the provider as unavailable. Existing account rows with the correct mode and valid secret references continue to work. A mode switch on an existing database is insufficient isolation because historical financial rows belong to the original environment.

## India pilot policy inputs

For recurring debits, record who owns the issuer notification and what evidence the provider supplies for it. The RBI framework specifies the issuer's advance notification, required fields and opt-out facility, with rail-specific exceptions. An application-generated WhatsApp reminder alone cannot establish that the issuer fulfilled its obligation. [RBI Digital Payments E-mandate Framework](https://www.rbi.org.in/scripts/FS_Notification.aspx?Id=13374&Mode=0&fn=9)

For bulk SMS, map each merchant to its registered principal entity, sender header and content template, and verify that the provider submission carries those identifiers. Keep approval status and consent evidence appropriate to the communication category. [TRAI advice to senders](https://trai.gov.in/advice-to-senders)

## Evidence before a merchant signs up

The founder has no pilot merchant yet. Keep two evidence sets. The PostgreSQL and Temporal acceptance run exercises signed mock events, assignment, consent checks, a stop action, verified mock payments and audit integrity. The separate Razorpay sandbox suite checks the external provider contract with test credentials. Report which side of that boundary produced each number.

A local completed synthetic batch, rb_01MA6XJG480H6G9XXXM3Z35QYR, assigned 30 customers to treatment and 10 to holdout. The gateway executed 27 treatment actions and denied three. The scripted provider confirmed 14 payments of INR 499 in treatment and one in holdout. Gross test values were INR 6,986 and INR 499 respectively. Responses are scripted in the fixture, so this run validates accounting and stopping behaviour only.

For the first merchant, request a read-only export through an agreed secure channel. Minimum fields are pseudonymous customer ID, obligation ID, amount in minor units, currency, due date, provider payment ID, status timestamps, refund and settlement references, and historical outreach timestamps if available. Agree the period, deletion date and who may see the data. Deliver a reconciliation listing matched value, unmatched rows, duplicate payments and reasons. Proceed to shadow scoring only after merchant finance accepts the opening balances. Live outreach needs separate consent evidence and merchant authorization.

### Reproduce the acceptance evidence

From the repository root with the local Compose services running, run the first command against the isolated test database. Keep local provider secrets out of that run. The second command is for a configured Razorpay test account and requires network access. It creates a test-mode payment link without a customer contact address.

```powershell
$env:NIRANTAR_NO_DOTENV = '1'
.\.venv\Scripts\python.exe -m pytest -q tests/e2e/test_recovery_batch.py tests/integration/test_webhook_pipeline.py
Remove-Item Env:\NIRANTAR_NO_DOTENV
.\.venv\Scripts\python.exe -m pytest -q tests/sandbox/test_razorpay_sandbox.py -rs
```

The four external sandbox checks passed after correcting duplicate-reference lookup. They cover payment listing, link creation and reuse, rejected payment IDs, and provider-history access. A duplicate creation can be rejected before the reference is visible in the list response. The adapter repeats the read with bounded delays and checks the amount and currency before returning the existing link. This suite does not exercise a real payer, a live settlement or a WhatsApp delivery.

## Deployment and data ownership

```mermaid
flowchart LR
    PSP[Payment provider] --> API[Signed webhook ingress]
    Store[Merchant store or billing API] --> API
    API --> DB[(PostgreSQL inbox and outbox)]
    DB --> Relay[Outbox relay]
    Relay --> Bus[Redpanda]
    Bus --> Bridge[Event bridge]
    Bridge --> WF[Temporal workflow per obligation]
    WF --> Rank[Risk and action recommendation]
    Rank --> Gate[Tenant-scoped policy and approval gateway]
    Gate --> Channel[Payment and messaging adapters]
    Channel --> PSP
    PSP --> Verify[Provider status verification and reconciliation]
    Verify --> Ledger[(Ledger and experiment outcomes)]
    Ledger --> Report[Merchant batch proof]
    DB --> Lake[Bronze and validated silver data]
    Lake --> Features[Point-in-time features and mature labels]
    Features --> Eval[Training and promotion gates]
    Eval --> Rank
```

PostgreSQL owns obligations, consent, case state, provider references, experiment assignments, accounting and audit records. Temporal owns timers and workflow progression. Redpanda carries events between components. The lake stores analytical history and model inputs. Rebuild projections from durable records and retain sufficient provider evidence for finance to reproduce a close. A model timeout must leave the obligation eligible for the configured deterministic policy or human review.

Use separate worker pools for money reconciliation and customer contact so a voice backlog cannot delay recognition of a payment. Partition work by tenant and obligation, apply per-provider quotas and preserve per-obligation ordering where required. Load-test bursts of duplicate webhooks and simultaneous renewals. Measure ingress acknowledgement latency, event-to-case latency, dispatch backlog age, provider reconciliation delay, cost per assigned customer and unreconciled minor units. Establish actual operating targets from a pilot and alert before the merchant's agreed recovery window expires.
