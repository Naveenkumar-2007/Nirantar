export const root = "/welcome";
export const nav = {
  product: "Product",
  solutions: "Solutions",
  workforce: "Intelligence",
  integrations: "Integrations",
  security: "Security",
  pricing: "Pilot access",
};
export const stages = [
  [
    "Detect",
    "A renewal falls through.",
    "A ₹2,499 gym membership payment fails. The gateway reports it twice. Nirantar opens one case. Scroll to follow the payment.",
    "At risk",
  ],
  [
    "Diagnose",
    "Identify the decline",
    "The processor reports insufficient funds. Another debit right now could create a second failure.",
    "Insufficient funds",
  ],
  [
    "Decide",
    "Compare recovery options",
    "Payment history and the failure category inform strategy. When model evidence is weak, rules take over.",
    "Reminder selected",
  ],
  [
    "Validate",
    "Check permission first",
    "Consent, time of day, contact limits and previous payments determine whether outreach can proceed.",
    "Policy passed",
  ],
  [
    "Execute",
    "Give the member a choice",
    "The member requests a secure link. A refusal would stop outreach. Opening checkout leaves the balance unpaid.",
    "Awaiting payment",
  ],
  [
    "Verify",
    "Wait for payment evidence",
    "The provider capture matches the order, amount and currency. Stop reminders and record the evidence. Settlement is still pending.",
    "Capture matched",
  ],
  [
    "Learn",
    "Measure what changed",
    "Close the recovery case. Compare outcomes against a holdout before attributing any uplift. Match bank credit separately.",
    "Case closed",
  ],
] as const;
export const pathFor = (i: number) => root + "#stage-" + [0, 0, 1, 1, 2, 3, 4, 4, 5, 6, 6][i];
