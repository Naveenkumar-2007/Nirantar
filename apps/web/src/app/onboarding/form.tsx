"use client";

import { useActionState } from "react";
import { createBusiness, type CreateResult } from "./actions";

const SEGMENTS: [string, string][] = [
  ["subscription", "Consumer subscriptions"],
  ["saas", "Software / SaaS"],
  ["edtech", "Education"],
  ["media", "Media & content"],
  ["fitness", "Fitness & wellness"],
  ["commerce", "Ecommerce / D2C"],["b2b","B2B services"],

  ["other", "Something else"],
];

export function BusinessForm() {
  const [state, action, pending] = useActionState<CreateResult | null, FormData>(createBusiness, null);
  return (
    <form action={action} className="space-y-4">
      <label className="block">
        <span className="text-sm font-medium">Business name</span>
        <input name="name" placeholder="Business or trading name" required minLength={2} maxLength={80} autoComplete="organization"
          className="mt-1 block w-full rounded-md border border-border bg-transparent px-3 py-2 text-sm outline-none focus:border-ring" />
      </label>
      <label className="block">
        <span className="text-sm font-medium">What do you sell?</span>
        <select name="segment" defaultValue="subscription"
          className="mt-1 block w-full rounded-md border border-border bg-card px-3 py-2 text-sm outline-none focus:border-ring">
          {SEGMENTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
        </select>
      </label>
      <label className="block text-sm">Company website (optional)
        <input name="website" type="url" placeholder="https://company.in" autoComplete="url" className="mt-1 block w-full rounded-md border bg-transparent px-3 py-2"/>
      </label>
      <label className="block text-sm">Typical monthly transactions (optional)
        <input name="monthly_transactions" type="number" placeholder="Approximate count" min="0" max="1000000000" step="1" className="mt-1 block w-full rounded-md border bg-transparent px-3 py-2"/>
      </label>
      <label className="block text-sm">What would you like to review first?
        <select name="use_case" className="mt-1 block w-full rounded-md border bg-card px-3 py-2">
          <option value="">Choose later</option>
          {["renewals","payments","checkout","invoices","mandates","health","retention","reconciliation"].map((k,i)=><option key={k} value={k}>{["Subscription renewals","Failed payments","Interrupted checkouts","Open invoices","Mandate issues","Payment health","Customer retention","Reconciliation"][i]}</option>)}
        </select>
      </label>
      <p className="text-sm text-muted-foreground">Start in observe mode. Select your workflows next. Registration alone cannot initiate a payment or contact a customer.</p>
      <button disabled={pending}
        className="w-full rounded-md bg-primary px-4 py-2.5 text-sm font-medium text-primary-foreground disabled:opacity-50">
        {pending ? "Creating…" : "Create business"}
      </button>
      {state && !state.ok && <p role="alert" className="text-sm text-danger">{state.message}</p>}
    </form>
  );
}
