# Gateway request identity and uncertain execution

Explicit idempotency keys are bound to tenant, agent, tool, case and canonical arguments. Reuse with changed request identity returns invalid and appends an audit event. This prevents an agent or delegated client from receiving an unrelated stored result.

Tools declared non-idempotent return needs_info when an earlier execution failed or its execution lease expired. The operator must reconcile the external result before retrying. The audit records reconciliation_required. A recent executing action still returns in_progress. Confirmed successful requests continue to return the original receipt.

Validation covers changed arguments, agent, tool and case, and expired or failed non-idempotent actions. Gateway, approval and security tests passed, 63 total.

Remaining work includes declaring retry semantics for every external adapter, persisting provider reconciliation decisions, and an authorized operator flow to resolve uncertain sends. The gateway currently relies on each tool declaration being accurate. This change does not establish exactly-once external delivery.
