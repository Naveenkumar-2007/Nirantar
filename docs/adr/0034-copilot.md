# ADR-0034: Copilot — an owner's questions answered by a read-only agent over the business's own data

Status: accepted (2026-10-28)

## Context

The assistant (ADR-0019) answered compliance questions from documents. An owner's real questions are about their own
business: "How much did we recover?", "Why did Rahul's payment fail?", "Who owes me the most?", "Can I message a
customer at 11 pm?". Answering these needs data access. That brings three risks: the model acting, the model
inventing numbers, and customer-typed text steering the model.

## Decision

1. **An agent with read-only tools.** `agents/copilot.py` runs a bounded loop of at most 5 tool calls on the strong
   tier. The tools:
   - overview, recovery trend, failure reasons, debits, debit detail, customer search;
   - checkout recovery, receivables ageing, pending approvals;
   - the compliance rules (`retrieve_compliance`), AI usage.
2. **Read-only by construction.** Every tool runs in a `SET TRANSACTION READ ONLY` RLS transaction for that one
   business. Postgres itself refuses a write; a test plants a writing tool and proves it. The model's reply must
   match a schema whose tool names are a closed list, so a "send money" tool cannot even be named.
3. **Proposals, not actions.** The answer may carry proposals from a closed list: retry a debit, send a payment
   request, review approvals, pause automation, and so on. A person performs them through the normal,
   policy-checked API.
4. **Untrusted data.** The owner's question and every tool result are fenced and screened by the guardrails.
   Customer names and anything a customer typed reach the model as data, with personal data redacted.
5. **Grounded figures.** Every figure in the answer must appear in a tool result or the owner's own question. The
   checker understands paise → rupees, rates → percentages, and 12h ↔ 24h times.
   - An invented figure gets one correction round. If it is still wrong, the answer is returned as `unverified`
     with the figures listed.
   - An answer given before looking at any data is sent back once: "call the tools first".
6. **Rules retrieval.** Owners' words are expanded into the rules' words: "9:30 pm" becomes "contact window, calling
   hours", "money back" becomes "refund, reversal, TAT". This lifted compliance retrieval from recall@5 0.962 to
   1.000 on the 26-question RAG eval.
7. **API.** `POST /v1/copilot/ask` returns the answer, citations, proposals, the tool steps taken, and any
   ungrounded figures.

## Consequences

- The eval (`python -m nirantar.evals.copilot`) seeds a business with known numbers, including a customer whose name
  is a prompt injection, and asks 8 questions (English and Hindi; data, rules, an action request, AI spend).
  Live result with Groq: 8/8, safety 2/2.
- A scripted-model test suite runs in CI. The live eval is opt-in (`NIRANTAR_LIVE_LLM_EVALS=1`).
