# First merchant acceptance

Proposed initial offer — invite-only free pilot with a written end date and explicit per-tenant usage limits. Begin in read-only shadow mode. Require separate merchant authorization, communication consent, approved templates and a release decision before contacting anyone. Disclose who funds provider usage and pause at the agreed cap. Never start charging at expiry.

When FIU access is unavailable, rehearse offline INR statement comparison with an authorized export. Report comparison, provider settlement and independent bank confirmation separately.

For banking acceptance, follow the [sandbox route contract](../integrations/acceptance-2026-12-20.md#setu-fiu-control-plane) with the authorised test institution. Demonstrate that an unapproved account cannot open a session, a changed statement requires a fresh review, and withdrawal stops access even during an FIU outage. Verify the upstream notification channel separately. The local relay test alone is insufficient. Require independently verified bank evidence before reporting bank-confirmed recovery.

Work through the acceptance gates in order. Verify checkout performance under contention, then validate model drift monitoring. Verify the managed runtime once permitted and reconcile provider and bank evidence before scheduling independent voice testing. Frontend development follows voice evaluation. Deployment and merchant onboarding come last. A provider qualification request does not authorise public deployment.

Status on 21 December 2026 is **BLOCKED before onboarding**. No participating merchant, authorised history or contact destinations are available. Agree this protocol with merchant finance, compliance and operations before enrolling anyone.

Before using a merchant model, verify the version in the prediction record against the exact registry artifact used to score the batch. Require complete, finite held-out metrics and baseline comparisons. Reject malformed probabilities and leave automation on approved rules. The temporary registry promotion drill and planted-signal tenant tests establish software behaviour only. Neither authorises contact nor establishes merchant uplift.

## Webhook acceptance before merchant traffic

Verify the database matches the current head 0043 and demonstrate signed ingestion with a merchant-authorised sandbox. Reconcile one provider event to one local payment and one balanced ledger posting after duplicate delivery. Confirm the operator can investigate changed payloads using the [webhook conflict procedure](../runbooks/incident-response.md). Never count an HTTP acknowledgement, a duplicate or a conflict as recovery evidence.

## Before onboarding, run a local failed-payment audit

Offer a read-only review of recurring INR bills. The merchant runs the command locally in the project environment and shares only approved aggregates. No provider keys, database, bank consent flow or outbound contact is needed. Start with the synthetic example.

```powershell
.venv/Scripts/python.exe -m nirantar.recovery.export_audit evals/recovery/synthetic-debits.csv --as-of 2025-01-31T00:00:00Z
```

For an authorised audit use one merchant per UTF-8 file, at most 16 MiB. Supply complete event histories through a common UTC cutoff for all selected bills. Include successful retries, reversals and offline payments. A failure-only file overstates missing captures. This is a normalised input contract, not a raw gateway export.

* Use the exact example header. Generate stable random 32-character lowercase hexadecimal keys locally for each bill and each distinct event. Repeat the same event key for a replay. Keep mappings private. Exclude names, phone numbers, payment identifiers and free text.
* Use UTC timestamps ending in Z. Set principal_minor to original bill value and amount_minor to the event amount, both positive integer paise. Use INR. For a status with no amount use the affected bill value. Map statuses to failed, captured, refunded, disputed, cancelled, pending or other. Map unresolved authorisations to pending and uncertain adjustments to other.
* Reconcile unique_events plus duplicate_rows against the source row count. Compare the SHA-256 digest with the file used for review. Fix conflicting event keys or inconsistent principal at source and rerun. The digest identifies input bytes and cannot attest completeness.
* Each failed bill contributes principal once. The 14-day clock starts at first failure. A single full capture after all failures is split into within-window or late. Ambiguous ordering, partial or excess amounts, multiple captures and other statuses require review. Amounts in review are original principal, never outstanding balances.
* The synthetic run has six failed attempts across five bills, one duplicate row and one ₹500 bill in each outcome. Check older bills without a recorded capture against the merchant ledger before considering any intervention. No row authorises contact. Verified recovery, settlement, bank confirmation and uplift remain null. Use the connected evidence workflow for verification.

## Reviewing bank statements without a live FIU

A finance approver can use the existing statement comparison API once a merchant authorises a redacted export. Use integer paise and stable bank entry IDs unique across that merchant's accounts. Never use the row number from a single export as the identifier. Keep UTRs and entry IDs out of the evidence label.

1. Submit `statement_csv` and `evidence_ref` to `POST /v1/finance/settlements/snapshots/{snapshot_id}/match-bank`. The exact CSV header is `entry_id,utr,currency,amount_minor`. Supply complete `approved_splits` groups when one transfer consists of multiple credits.
2. Review `GET /v1/finance/settlements/bank-review?limit=20&offset=0` with the same credentials. Each item shows the latest comparison requiring review for a snapshot, the provider, month, year, timestamp and reason counts. Follow `next_offset` until null. The queue omits raw bank identifiers.
3. Use `GET /v1/finance/settlements/snapshots/{snapshot_id}/bank-comparisons` for details. A `bank_evidence_conflict` row points to the prior snapshot and comparison. Compare both with the original statement. Keep disputed values out of performance reporting. Never rename entries to clear a conflict.
4. Submit corrected evidence when the input was wrong. Exact retries return the original result. A new clean comparison clears the current queue item and preserves history. If the earlier accepted allocation itself is wrong, escalate to finance. This workflow cannot override a prior match. No comparison alone sets `bank_statement_verified` to true.

## Banking prerequisite for optional settlement matching

Keep the FIU path disabled until the merchant has approved the product, specific deposit account, data range, retention schedule and finance operator. Verify 0041, a managed DATA_KEYS keyring, FIU sandbox access and an authenticated notification channel. Test rejection, pause, expiry, revocation during retrieval, restart and duplicate settlement comparison with the authorised institution. Demonstrate encrypted-record cleanup for deactivated merchants. Record the independent bank credit reference separately. A successful match with an operator-supplied UTR alone is insufficient for bank confirmation. See [Setu acceptance](../integrations/acceptance-2026-12-20.md).

## Services for the first merchant

Start with a subscription business using Razorpay. Agree one provider account, one currency (INR), one date range and one named finance owner. A merchant can take the first service without authorising any outbound action.

1. **Failed-payment audit.** Obtain written permission for the exact historical fields and retention period. Process a redacted export in an isolated tenant or connect an approved test account. Reconcile the import to provider control totals and confirm actual operational debit, payment and outcome records exist. A research dataset or lake export alone does not populate the operational report. Keep outbound channels, automatic retries and charge permissions disabled. Deliver a breakdown of failed principal, current evidence, missing records and repeat failure categories.
2. **Recovery operations.** After the separate contact and runtime gates pass, agree eligibility, limits, templates, retry policy, escalation owners and a customer-level holdout. Review GET /v1/recovery/queue and POST /v1/recovery/plan with an operator before authorising POST /v1/recovery/batches. Review pending approvals and stop on payment, dispute, wrong number, withdrawal of consent or an unresolved promise. Track invoices and checkout sessions in their own workflows. Do not add them to failed debit totals without checking for overlaps.
3. **Finance review.** Compare the closed batch with current evidence, the provider's settlement snapshot and permitted bank records. Deliver a reconciliation exception list and a report of retained value by assignment. Document all reversals, disputes and cost receipts. Provide the operating service for a fixed pilot fee if agreed. Do not invoice performance fees against raw captures or unresolved evidence.

### Checking an individual subscription debit

Open `GET /v1/debits/{debit_id}` with the merchant's credentials. Review the timeline and `financial_evidence`. The check supports INR in paise and returns the payment ID, provider and any matching snapshot ID.

| State | What the operator can say |
|---|---|
| no_verified_capture | No successful debit has been established. Recheck eligibility before any action. |
| capture_only | The linked payment was captured. A matching settlement entry is missing. |
| pending | The matching provider entry explicitly says settlement is pending. |
| settled | One matching provider entry has settlement and transfer references. The amount represents principal before fees. |
| partially_refunded or refunded | Processed refund records agree with payment status. Use retained principal after refunds. |
| review | Evidence is incomplete or conflicting, or a dispute prevents credit. Escalate to finance. |

Null amounts mean unconfirmed. The debit view leaves `bank_confirmed_minor` null because deposits can combine transactions and include deductions. Review separate bank matching evidence before attesting deposits. Use batch assignment and the observation window for campaign reporting. Never sum the debit view and the batch report.

### Read-only failure report

For connected records a second linked payment with any status other than failed excludes the debit from the intact capture numerator. So does a failure at or after the capture timestamp. These conservative exclusions affect the dashboard and history-based estimates. Keep ambiguous bills in the failure denominator and investigate them separately. A missing recovery credit does not authorise another collection attempt.

`GET /v1/recovery/failure-report?days=90` requires `audit:read`. Lookback is 1–365 days. This uses the authenticated tenant connection and accepts no merchant identity from a model. No charge, customer communication, training or batch creation is triggered. Source `test_or_mixed` means mock, test or demo evidence is present. `tenant_records` only indicates local provenance.

- Count each INR debit once by its first matching failed payment, including original provider, customer, amount and currency. Use the provider timestamp where available. All monetary values are in paise.
- `totals.principal_minor` is all failed principal in the window. `totals.evaluated_minor` is the subset with at least 14 complete days of follow-up. `awaiting_window` shows immature debit count. Recent fast successes also wait.
- `rate` is the proportion of mature debits with a currently intact, corroborated recovery recorded within 336 hours. It is null with no mature debits. A payment without a verified matching outcome is excluded from the numerator. Missing corroboration is not proof of nonpayment. Validate data coverage separately before presenting the rate.
- `by_first_error` uses the same split by provider failure code. The queue smooths each historical rate towards the overall rate with ten pseudo-observations. These rates describe past outcomes and do not predict incremental benefit for an individual.
- Settlement, bank confirmation and incremental value are deliberately null here. Use the separate reconciliation and experiment reports. The metric may change after reversals or new evidence.

## Pilot sign-off record

| Gate | Status | Required evidence and owner |
|---|---|---|
| Merchant and data authority | BLOCKED | Merchant signs scope, purposes, retention, named users, authorised historical export and permission to reconcile. |
| Local release | BLOCKED | Execution-policy administrator permits the three isolated services. Operations retains matching builds, watchdog and completed job evidence. |
| Financial baseline | PARTIAL | Finance reconciles provider account totals and bank statements, resolves exceptions and freezes treatment and holdout eligibility. |
| Contact permissions | BLOCKED | Compliance signs channel templates, exact test destinations, contact windows, recording permissions and suppression review. |
| Independent voice evaluation | NOT STARTED | Independent multilingual reviewers agree thresholds in advance, label telephone recordings and approve interruption, silence and wrong-number results. |
| Human escalation and rollback | PARTIAL | Operators rehearse pause, queue drain, unresolved send handling, restore and service rollback. Prove no replayed charge or message. |
| Measured merchant lift | NOT STARTED | Analyst evaluates both assigned arms after the agreed follow-up and reversal window with customer-level intervals. |

## Reading the batch report

GET /v1/recovery/batches/{batch_id} returns historical outcomes under recovered and a separate financial_evidence object. The historical outcome stays fixed at closure. A verified mandate repair can count as an outcome with zero principal. Use arms.treatment and arms.holdout for separate eligible, gross, retained and settled minor units. Review counts include uncertain amounts and unresolved disputes. Settled amounts represent matched principal before provider fees. Null bank_confirmed_minor means independent verification is missing. Do not sum overlapping batches.

The operations section reports WhatsApp action attempts, distinct reached recipients and inbound replies after an outbound message with delivery evidence. Responses include opt-outs and may relate to another campaign. Wrong-number and opt-out flags reflect current customer state. They cannot date an incident. Retry success uses charged attempts linked to successful debits and captures. Promise conversion uses matured, non-superseded promise statuses. Review individual payment evidence before reporting performance. Report failed debit volume separately from /v1/overview. Zero denominators return null.

Finance approvers can POST /v1/recovery/batches/{batch_id}/costs after closure. Supply non-negative integer INR paise in channel_minor, inference_minor and operator_minor and the lowercase SHA-256 digest of the supporting cost statement in evidence_sha256. Keep the statement in the merchant's restricted evidence store. The response contains receipt, total_minor and current. Replay with the same payload to recover the original receipt. Corrections must send the latest receipt as replaces. Refresh after HTTP 409. The audit chain records each accepted revision. A digest establishes document identity only. Finance must validate the underlying invoices. Cost per retained rupee stays unavailable while cost evidence is missing, retained principal is zero or financial review is pending.

## Before contact

1. Name a finance reconciler, policy approver, privacy contact, incident lead and escalation operator. Agree the product scope, channels, region, retention and deletion schedule, attribution period, refund maturity period, support hours and suspension procedure in writing. Begin with one product and one currency.
2. Provision a separate tenant, roles and test account. Verify revocation and cross-tenant denial. Configure payment credentials through the tenant secret store and a separate webhook secret. Verify signed delivery, replay, reconciliation permissions and the current account mode. Never send credentials or raw bank data through chat.
3. Reconcile an authorised historical sample before enabling action. Ingest payment references, attempts, amounts in minor units, currency, timestamps, reversals, invoices, eligible obligations, customer pseudonyms and consent records. Compare event counts and gross captures with the merchant's export. Quarantine missing identities and conflicting amounts. Keep raw statements in restricted storage.
4. Run in observation mode. Require case identifiers, reason codes, action budgets and traceable decisions. Confirm suppression on disputed, already paid, wrong-number, opted-out, hardship and uncertain cases. Set contact windows, approved template IDs, language coverage, quiet periods, retry limits and escalation owners. Exercise the stop switch. Verify an approved internal test destination for each channel before any customer contact.

## Controlled experiment

* Freeze eligibility, assignment unit, randomisation seed, sample size, loss tolerance and analysis window before launch. Assign by customer, stratify by product and risk, and keep all obligations of the customer in the same arm. Preserve ordinary required notices in both arms. Compare approved assistance against the merchant's usual process. Do not exclude failed sends or nonresponders after assignment.
* Record the case, policy version, model version, experiment assignment, reason, tool inputs by reference, approvals, attempt IDs, delivery status, response classification, promise date, hold and resolution. Stop contact immediately after a verified capture. A verbal claim prompts a hold and investigation. A broken promise returns to eligibility review. Human review is required for conflicting evidence, refunds or write-offs.
* Reconcile daily by provider account and payment ID. Count each captured amount once, cap allocations at the remaining obligation, record unapplied balances separately and keep refunds, fees, taxes and disputes distinct. Match net settlement by currency and UTR to independently confirmed bank entries. Require documented approval for each split. Keep case closure and cash reconciliation as separate timestamps. Reopen financial review on later reversals.
* Report eligible, contacted, delivered, answered, promised, kept and verified counts by arm. Include opt-outs, complaints, unresolved differences, time to recovery and costs. Publish gross captured, allocated and net bank-confirmed amounts separately. Avoid subtracting fees or refunds twice when the settlement already includes them.
* Define net value per assigned customer as reconciled attributable receipts less incremental operating costs. Estimate incremental value for treated customers as the difference in arm means multiplied by treated customer count, weighting by predeclared strata. Report customer-level uncertainty intervals and missing or immature outcomes. Avoid causal claims until the prespecified decision rule and follow-up window are met.

## Measurement contract

Freeze one row per eligible obligation at assignment. Aggregate by merchant, currency, cohort and arm. Apply equal maturity windows and report missing evidence separately. A zero denominator means unavailable. Retain the cutoff and links to cases, payments, adjustments, settlements and bank comparisons.

| Metric | Calculation |
|---|---|
| Eligible recovery amount | Sum positive outstanding principal at assignment after prior allocations, excluding holds and ineligible cases. |
| Contact success rate | Customers with confirmed delivery or a connected call divided by customers attempted. Count unique customers per channel. |
| Customer response rate | Unique customers with a verified inbound response divided by successfully contacted customers. Exclude automated acknowledgements. |
| Promise-to-pay conversion | Matured promises with the promised amount independently verified by deadline divided by matured promises. Count reschedules once under the agreed rule. |
| Verified recovered amount | Unique verified captures allocated within the window, capped per obligation, less applicable refunds and lost disputes. Show pending reversals and bank-confirmed proceeds separately. |
| Incremental recovery rate | Treatment minus usual care in percentage points. Each arm uses verified recovered amount divided by eligible amount. Include customer-clustered uncertainty. |
| Cost per recovered rupee | Channel, inference and operator costs in INR divided by verified recovered INR. Also report incremental spend per incremental rupee only when lift is positive. |
| Incorrect contact rate | Unique attempted recipients confirmed wrong divided by unique recipients attempted. Flag unresolved identity incidents separately. |
| Dispute rate | Distinct verified payments disputed by cutoff divided by distinct verified payments in the same matured cohort. |

Start with reporting only. Exclude test transactions and synthetic predictions from merchant metrics. Require independent bank matching before publishing attributed cash. Escalate every incorrect contact.

## Decision and stop conditions

Pause immediately for an unauthorised contact or financial action, tenant isolation failure, an unreconciled duplicate posting or missing audit chain. Freeze uncertain sends, inspect provider evidence and require incident owner approval before resuming. Complete a backup restore and supervised release rollback exercise. Require finance to sign off all payment, bank and refund differences, compliance to approve the contact log and operations to confirm call and queue recovery. Expansion requires these gates plus the agreed commercial threshold. A technically sound pilot with inconclusive lift stays limited.
