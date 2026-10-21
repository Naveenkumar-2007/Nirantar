# ADR-0031: Never race the payment provider; never keep a double payment

Status: accepted (2026-10-21)

## Context

Razorpay Subscriptions retry a failed charge by themselves: on the charge day and on each of the next three days.
Then the subscription moves to `halted` and `subscription.halted` is sent (Razorpay docs: *Subscriptions → Payment
Retries*, *Subscription States*).

Nirantar's recovery started contacting the customer right after the first failure. For a provider-run subscription
that races the provider's own retries. The customer could pay Nirantar's link **and** be charged by the provider's
retry. Nothing detected that: the second payment matched no open debit and floated unattached. `subscription.halted`
was received but ignored, although it is exactly when recovery matters most.

## Decision

1. **Respect the retry window.** For a `provider_subscription` debit whose subscription is still active,
   `retry_window_end` is the first failure plus 3 days, plus 12 hours for the last retry to report.
   - `DebitCycleWorkflow` waits in the `provider_retrying` stage (behind `workflow.patched("provider-retry-window-v1")`)
     until it ends, the payment succeeds, or the provider stops.
   - `policy.check_action` (with `debit_id`) returns DENY with `NIR-GOV-PROVIDER-RETRY-001` and a `retry_after`, so
     the Conductor waits instead of failing.
   - `gateway.create_payment_link` and `billing.send_payment_request` refuse to create a link in the window. This is
     the safety net, even if an agent tries.
2. **Halted means act.**
   - `subscription.halted`, `cancelled`, `paused`, `activated`, `resumed` and `completed` update
     `billing.subscriptions.status`.
   - The event carries the subscription's open debits. The event bridge sends their workflows `provider_stopped`, so
     recovery starts at once without waiting out the window.
3. **A double payment is never kept.**
   - A verified capture for a debit that is already paid is matched to that debit. For subscription charges this
     includes a provider retry within the retry window of the cycle the customer already paid.
   - It is booked once: DR clearing / CR `liability:overpayments`, owed to the customer. A `payment.overpaid` event is
     emitted, and an `overpayment` case is opened.
   - `POST /v1/overpayments/{case}/refund` (`approvals:decide`) refunds the duplicate at the provider with an
     idempotency key and reverses the liability. The refund is idempotent and audited.
4. **Kill switch and the new case kinds:** migrations 0034–0035.

## Consequences

- For provider-run subscriptions, customer contact starts up to about 3.5 days later than before, or immediately on
  `halted`.
- Mandate debits that Nirantar charges itself (ADR-0029) are unaffected: there, Nirantar is the one retrying.
- Overpayment refunds are a person's decision, never automatic.
