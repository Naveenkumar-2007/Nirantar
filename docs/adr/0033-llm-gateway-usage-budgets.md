# ADR-0033: LLM gateway v2 — per-business usage, cost, budget and rate limit

Status: accepted (2026-10-28)

## Context

The LLM gateway (ADR-0005) recorded calls only in memory. A business could not see what its AI cost, and nothing
stopped one business (or a looping agent) from spending without limit. A free and open-source product runs on the
deployer's own API keys, so a cost limit is a safety feature, not a nicety.

## Decision

1. **Scope.** A business's AI work runs inside `llm_scope(engine, tenant_id)`: the agent conductor, dispute drafts,
   the compliance assistant, the copilot and voice understanding. Platform jobs and evals run unscoped and unmetered.
2. **Log.** Every provider attempt inside a scope is written to `ai.llm_calls` (RLS):
   - What is stored: task, provider, model, ok or error, latency, tokens, and an estimated cost in µUSD.
   - A retried call is two rows, because both cost money.
   - Only hashes of the input and output are stored, never the prompt or the customer's words. The guardrail report
     (redactions, injection rules) is kept.
3. **Price table.** `llm_routing.yaml → prices_usd_per_mtok` holds the prices. A model missing from it is costed at
   `default`, an expensive rate, never free. The provider's bill is the truth; this is an estimate for budgets.
4. **Budget and rate.** The `ai` settings namespace is versioned, with maker-checker like all settings. It holds
   `monthly_budget_usd` (default $5) and `max_calls_per_minute` (default 60).
   - Over either limit, `LLMBudgetExceeded` is raised. It is a kind of `LLMUnavailable`, so every caller falls back
     exactly as it does when no model answers: approved templates and keyword rules.
   - Recovery never stops because the AI budget ran out.
5. **Provider rate limits.** A 429 whose "retry after" is ≤ 10 s is waited out once. Otherwise the next model in the
   chain is tried.
6. **API.** `GET /v1/ai/usage` returns this month's calls, tokens, cost against the budget by task and model, the
   failure count, and p50/p95 latency.

## Consequences

- Migration `0036` adds `ai.llm_calls` and the `ai` namespace.
- Two small reads (settings and the month's sum) run before each scoped model call. That is negligible next to a
  model round-trip.
- Tests prove four things:
  - Usage is isolated per business.
  - Customer text never reaches the log.
  - Budget and rate refusals happen.
  - An over-budget business still gets its message from the template.
