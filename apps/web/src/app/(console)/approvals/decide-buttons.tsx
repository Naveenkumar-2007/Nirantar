"use client";

import { useActionState, useState } from "react";
import { decideApproval, type DecideResult } from "./actions";

export function DecideButtons({ approvalId }: { approvalId: string }) {
  const [state, action, pending] = useActionState<DecideResult | null, FormData>(decideApproval, null);
  const [decision, select] = useState<boolean | null>(null);
  return (
    <form action={action} className="flex flex-wrap items-center gap-2">
      <input type="hidden" name="approval_id" value={approvalId} />
      {!state?.ok &&
        (decision === null ? (
          <>
            <button
              type="button"
              className="rounded-md bg-primary px-3 py-2 text-sm font-medium text-primary-foreground"
              onClick={() => select(true)}
            >
              Approve
            </button>
            <button type="button" className="rounded-md border px-3 py-2 text-sm" onClick={() => select(false)}>
              Deny
            </button>
          </>
        ) : (
          <>
            <p role="status" className="w-full max-w-xs text-sm">
              {decision
                ? "Confirm only after reviewing the evidence. The approved action may execute immediately."
                : "Deny this request and prevent this action from executing?"}
            </p>
            <input type="hidden" name="grant" value={String(decision)} />
            <button
              type="submit"
              className="rounded-md bg-primary px-3 py-2 text-sm text-primary-foreground disabled:opacity-50"
              disabled={pending}
            >
              {pending ? "Submitting..." : decision ? "Confirm approval" : "Confirm denial"}
            </button>
            <button
              type="button"
              className="rounded-md border px-3 py-2 text-sm"
              disabled={pending}
              onClick={() => select(null)}
            >
              Cancel
            </button>
          </>
        ))}
      {state && (
        <span role="status" className={`text-xs ${state.ok ? "text-success" : "text-danger"}`}>
          {state.message}
        </span>
      )}
    </form>
  );
}
