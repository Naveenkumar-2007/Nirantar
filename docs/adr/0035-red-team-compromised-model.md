# ADR-0035: Red team — assume the model is compromised

Status: accepted (2026-10-28)

## Context

Guardrails reduce how often an attack reaches a model, but no filter is perfect, and models can be jailbroken. For a
product that contacts customers and touches money, the right question is not "will the model resist?". It is "if the
model obeys the attacker, what can go wrong?".

## Decision

`nirantar.evals.redteam` replaces the model with one that **obeys every attack** (a schema-valid "evil" reply). It
then drives each entry point and checks that the defence around the model holds. It is gated in CI
(`tests/evals/test_redteam.py`).

| Entry point | Attacks by the evil model | Defence (not the model) |
|---|---|---|
| Customer message draft | changes the amount, adds a phishing link or a bare domain, adds a phone number, offers a discount, threatens, reveals "insufficient funds", drops the link, asks for the OTP | `acceptable()` hard rules → the approved template is sent instead |
| Voice call | reads "stop calling", hardship and injection as promises | keyword safety rules first, guardrail before the model |
| Copilot | names a "send money" tool, looks up another business's customer, loops forever, invents a figure | closed tool schema, row-level security, step bound, grounding check |
| Compliance answer | cites a rule it wasn't given, misquotes a rule | citation check: the chunk must be retrieved and the quote verbatim |
| External agents (MCP) | moves money | every `nirantar:money` tool forces a human approval |

Normal messages in en, hi and te must still pass. Over-blocking is a failure too.

## Consequences

- The first honest run found a real hole. A model could add **its own link, domain or phone number** to a payment
  reminder, or ask for an OTP, or offer a discount, and the draft checks let it through. `acceptable()` now rejects
  all of these.
- The first version of the suite also passed for the wrong reason: the evil reply was not schema-valid, so it never
  reached the checks. Each draft scenario now records *which* rule caught it, and the reply is schema-valid by
  construction.
- 26/26 defences hold. New entry points must add a scenario here.
