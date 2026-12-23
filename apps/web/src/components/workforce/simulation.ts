export const scenarios = [
  [
    "Subscription renewal",
    "Insufficient funds",
    "Avoid an immediate debit. Offer a secure payment link.",
    "Your Elevate Fitness membership renewal of ₹2,499 couldn’t be completed. You can securely update your payment whenever convenient.",
  ],
  [
    "Abandoned checkout",
    "Session expired without payment",
    "Confirm the cart is open and unpaid. Offer a checkout link.",
    "Your cart is still available. Would you like to resume checkout?",
  ],
  [
    "Overdue invoice",
    "Invoice past due",
    "Check for recent credits and disputes before reminding the billing contact.",
    "Our records show an outstanding invoice. If you’ve already paid, let us know so we can check.",
  ],
  [
    "Recurring mandate",
    "Mandate expired",
    "Block automatic debit. Ask the customer to review a new authorization.",
    "Your mandate has expired. You can review a new authorization through the secure portal.",
  ],
  [
    "Gateway failure",
    "Processor timed out",
    "Check for a late capture before offering another payment route.",
    "We checked the original attempt. Would you like to try again through a secure link?",
  ],
] as const;
export const outcomes = [
  "Verified payment",
  "Payment unsuccessful",
  "Contact declined",
  "Human approval required",
] as const;
export type Outcome = (typeof outcomes)[number];
export type Event = { owner: string; label: string; detail: string; verified?: boolean };
export function simulate(scenario: number, outcome: Outcome, approved: boolean): Event[] {
  const [, failure, plan, message] = scenarios[scenario];
  const steps: Event[] = [
    { owner: "Gateway", label: failure, detail: "EF-2499 · ₹2,499 outstanding. Duplicate event check passed." },
    {
      owner: "Decision engine",
      label: "Strategy selected",
      detail: plan + " Policy simulation · No live model score.",
    },
    {
      owner: "Policy checks",
      label: "Policy reviewed",
      detail: "No prior capture found. Automatic retries paused.",
    },
  ];
  if (outcome === "Contact declined")
    return [
      ...steps,
      {
        owner: "Communications",
        label: "Opt-out respected",
        detail: "Customer declined contact. All automated outreach stopped.",
      },
    ];
  if (outcome === "Human approval required") {
    steps.push({
      owner: "Policy checks",
      label: "Waiting for approval",
      detail: "Contact paused. A reviewer must authorize the reminder.",
    });
    if (!approved) return steps;
    steps.push({
      owner: "Reviewer",
      label: "Reminder approved",
      detail: "Permission applies to this reminder only.",
    });
  }
  steps.push(
    {
      owner: "Communications",
      label: "Reminder delivered",
      detail: "WhatsApp simulation · Consent, hours and frequency checked. “" + message + "”",
    },
    { owner: "Member", label: "Secure link requested", detail: "Yes, please send me the payment link." },
    {
      owner: "Policy checks",
      label: "Hosted checkout opened",
      detail: "One-time link issued. Waiting for the provider response.",
    },
  );
  if (outcome === "Payment unsuccessful")
    return [
      ...steps,
      {
        owner: "Gateway",
        label: "Payment declined",
        detail: "No verified capture. Retry limit reached. Case held for review.",
      },
    ];
  return [
    ...steps,
    {
      owner: "Gateway",
      label: "Capture verified",
      detail: "Simulated event CAP-2499 matched order EF-2499, INR and ₹2,499. No duplicate.",
      verified: true,
    },
    {
      owner: "Policy checks",
      label: "Recovery closed",
      detail: "Outreach stopped. Settlement pending. Bank credit unconfirmed.",
    },
  ];
}
