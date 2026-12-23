# ADR-0036: SMS over India's DLT, sent through Exotel

Status: accepted (2026-10-28)

## Context

The RBI e-mandate framework requires a pre-debit notice. SMS is the channel every customer has. In India every
commercial SMS falls under TRAI's TCCCPR DLT rules. It must carry:
- the sender's **DLT entity id**;
- a registered 6-letter **header** (sender id);
- the id of a **content template** registered on the DLT portal.

The text must match that template exactly, with variables only where the template has `{#var#}` (at most 30
characters each). A mismatched SMS is dropped by the operator's scrubber, and the sender is not told. Until now SMS
was "on hold", and mandatory notices went by WhatsApp template.

## Decision

1. **Provider: Exotel SMS.** It is the same account the voice agent already uses, configured with `SMS_SENDER_ID`
   and `DLT_ENTITY_ID`. `channels/sms.py` sends with `DltEntityId`, `DltTemplateId`, `SmsType` and a delivery-report
   callback.
2. **A registry of DLT templates.** `config.sms_templates` (migration `0037`) maps each registry key and language to
   the portal's template id and the exact registered text.
   - `python -m nirantar.admin sms-templates` prints the exact text to register. It is derived from Nirantar's
     approved templates, with `{placeholder}` replaced by `{#var#}`.
   - `register-sms-template` stores the id the portal issues. The stored text is derived the same way, so the two
     match by construction.
3. **Check before sending.** `ChannelSink` sends an SMS only if a registered template exists and the message text
   matches its pattern. Otherwise it raises `TemplateNotApproved` and the action is recorded as failed. For a
   mandatory notice, a loud failure is safe: the policy engine will not let the debit run without a valid notice. A
   silent drop would not be safe.
4. **Delivery reports.** `POST /webhooks/exotel-sms/{tenant}` moves an SMS we sent forward only (sent → delivered or
   failed). It cannot create a message or move one backwards, because the callback is unsigned.
5. **Channel choice is unchanged.** `notice_channel` already prefers SMS when the deployment has it, so pre-debit
   notices switch to SMS automatically once it is configured.

## Consequences

- A business must complete DLT registration first (entity, header, templates). This is a manual process with an
  operator that takes days, and it cannot be automated. Until then SMS stays off and notices go by WhatsApp.
- Tests fake Exotel. A live SMS needs the business's DLT ids and an explicit approval, like every live send.
