"use client";

import { useActionState } from "react";
import { Pause, Play } from "lucide-react";
import { setAutomation } from "@/lib/automation-actions";

/** Pause / resume every agent's outreach and money movement. Confirmation is the reason field: nothing changes
 * without one, and it is written to the audit trail. */
export function AutomationSwitch({ paused, reason }: { paused: boolean; reason: string }) {
  const [state, action, pending] = useActionState(setAutomation, null);
  return (
    <form action={action} className="space-y-3">
      <p className="text-sm">
        {paused
          ? <>Automation is <strong className="text-danger">paused</strong>{reason ? <> — {reason}</> : null}. Agents and
            batches cannot contact customers or charge anyone. Payments are still recorded and verified.</>
          : <>Automation is <strong className="text-success">running</strong>. Pausing stops every agent and batch from
            contacting customers or moving money, at once. Pre-debit notices and your own replies still go out.</>}
      </p>
      <input type="hidden" name="pause" value={paused ? "0" : "1"} />
      <div className="flex flex-col gap-2 sm:flex-row">
        <label className="sr-only" htmlFor="automation-reason">Reason</label>
        <input id="automation-reason" name="reason" required minLength={3} maxLength={300}
          placeholder={paused ? "Why it is safe to resume" : "Why you are pausing"}
          className="h-9 flex-1 rounded-md border border-input bg-background px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring" />
        <button type="submit" disabled={pending}
          className={`inline-flex h-9 items-center justify-center gap-2 rounded-md px-3.5 text-sm font-medium disabled:opacity-60 ${paused
            ? "bg-primary text-primary-foreground hover:opacity-90" : "bg-danger text-white hover:opacity-90"}`}>
          {paused ? <Play className="size-4" aria-hidden /> : <Pause className="size-4" aria-hidden />}
          {pending ? "Saving…" : paused ? "Resume automation" : "Pause all automation"}
        </button>
      </div>
      {state && <p role="status" className={`text-sm ${state.ok ? "text-success" : "text-danger"}`}>{state.message}</p>}
    </form>
  );
}
