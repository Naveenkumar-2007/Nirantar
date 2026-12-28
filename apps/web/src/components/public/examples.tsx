import Link from "next/link";
const examples: Record<string, [string, string, string[][], string]> = {
  subscriptions: [
    "Monthly fitness membership",
    "A renewal failed this morning. The payment provider has already scheduled another attempt.",
    [
      ["Renewal due", "₹2,499"],
      ["Retry window", "Tomorrow, 10 am"],
      ["Reminder", "On hold"],
    ],
    "Wait for the scheduled result before deciding whether to contact the member.",
  ],
  payments: [
    "Late confirmation",
    "The checkout timed out, but a payment event arrived two minutes later.",
    [
      ["09:41 · Card payment", "Timed out"],
      ["09:43 · Capture", "₹1,850 matched"],
      ["Follow-up", "Stopped"],
    ],
    "Reconcile the reference, amount and currency. Confirm settlement separately.",
  ],
  checkout: [
    "An unfinished basket",
    "A shopper reached the payment screen but left before placing an order.",
    [
      ["Basket value", "₹3,250"],
      ["Order check", "No paid order"],
      ["Reminder consent", "Missing"],
    ],
    "Keep the cart open without sending a reminder. A saved phone number alone does not establish permission.",
  ],
  invoices: [
    "Partial credit on INV-042",
    "The billing team received a transfer for one milestone of a design project.",
    [
      ["Invoice total", "₹48,000"],
      ["Confirmed credit", "− ₹30,000"],
      ["Open balance", "₹18,000"],
    ],
    "Check for a dispute or promise to pay before following up on the remaining balance.",
  ],
  mandates: [
    "Expired UPI AutoPay mandate",
    "A mandate expired before the next course instalment.",
    [
      ["Instalment", "₹4,500"],
      ["Authorization", "Expired"],
      ["Further debit", "Blocked"],
    ],
    "Review a repair request. A new authorization is separate from proof of payment.",
  ],
  health: [
    "Issuer decline spike",
    "Several customers using the same issuer saw a timeout in the same interval.",
    [
      ["Baseline failure rate", "2%"],
      ["Observed failures", "17 of 100"],
      ["Affected route", "UPI"],
    ],
    "Check the incident before retrying. Investigate late captures when the route recovers.",
  ],
  retention: [
    "Why did the membership lapse?",
    "Two members left in the same week for different reasons.",
    [
      ["Member A", "Cancelled by choice"],
      ["Member B", "Renewal declined"],
      ["Payment review", "Member B only"],
    ],
    "Separate voluntary cancellation from payment trouble when measuring retention.",
  ],
  reconciliation: [
    "What reached the bank?",
    "A provider reports a capture and settlement. The corresponding bank entry is still missing.",
    [
      ["Gross capture", "₹10,000"],
      ["Settlement after fees", "₹9,800"],
      ["Bank credit", "Unconfirmed"],
    ],
    "Keep the exception open until the settlement reference and net amount match the bank evidence.",
  ],
};
export function Example({ slug }: { slug: string }) {
  const [title, context, lines, decision] = examples[slug];
  return (
    <section className="split">
      <div>
        <small>Worked example · Sample data</small>
        <h2>{title}</h2>
        <p>{context}</p>
      </div>
      <div className="panel">
        {lines.map(([k, v]) => (
          <div key={k} className="line">
            {k}
            <b>{v}</b>
          </div>
        ))}
        <h3>Recommended next step</h3>
        <p>{decision}</p>
      </div>
    </section>
  );
}
export function Pricing() {
  return (
    <>
      <small>Commercial terms by agreement</small>
      <h2>Choose a starting point.</h2>
      <div className="tiles">
        {[
          [
            "Explore the sandbox",
            "Walk through a simulated decision without connecting an account.",
            "/welcome/demo",
            "Try a sample case",
          ],
          [
            "Audit your records",
            "Review the first failure reason, observed captures and cases still in the measurement window.",
            "/reports",
            "Open the report",
          ],
          [
            "Scope a pilot",
            "Agree with your onboarding contact on services, permitted actions, external fees and a comparison group.",
            "/welcome/contact",
            "Review prerequisites",
          ],
        ].map(([name, body, href, action]) => (
          <Link key={name} prefetch={false} href={href}>
            <h3>{name}</h3>
            <p>{body}</p>
            <strong>{action} →</strong>
          </Link>
        ))}
      </div>
      <h3>How will we measure results?</h3>
      <p>
        Compare the recovery rate against a holdout group and account for external costs. Captures alone cannot
        establish how much a pilot added.
      </p>
    </>
  );
}
