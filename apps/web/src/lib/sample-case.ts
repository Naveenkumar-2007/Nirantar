export type Condition =
  | "scheduled"
  | "eligible"
  | "opted-out"
  | "paid"
  | "disputed"
  | "cancelled"
  | "duplicate"
  | "incident"
  | "mandate"
  | "limit"
  | "no-consent"
  | "unknown";
export function recommendation(condition: Condition) {
  switch (condition) {
    case "scheduled":
      return ["WAIT", "The provider has scheduled a retry. No outreach or second debit."];
    case "incident":
      return ["WAIT", "Issuer degradation detected. Hold attempts until service and payment status are checked."];
    case "unknown":
      return ["WAIT", "Check for delayed confirmation before taking another action."];
    case "eligible":
      return ["REVIEW", "Still unpaid. Consent and contact limit checked. Review a payment-link reminder."];
    case "mandate":
      return ["HOLD", "Authorization expired. No debit allowed. Review a new authorization request separately."];
    case "disputed":
      return ["STOP", "A person must resolve the dispute before follow-up."];
    case "paid":
      return ["STOP", "A matching capture exists. Do not request a second payment."];
    case "opted-out":
      return ["STOP", "Contact refused. No further outreach."];
    case "duplicate":
      return ["STOP", "A matching attempt already exists."];
    case "cancelled":
      return ["STOP", "Voluntary cancellation. Exclude from automated recovery."];
    case "limit":
      return ["STOP", "Blocked by the weekly contact limit."];
    case "no-consent":
      return ["STOP", "No permission for this channel."];
  }
}
export const evidence = [
  ["Payment failed", "09:41", "Provider event", "₹2,499 · Insufficient funds"],
  ["Retry scheduled", "09:42", "Provider status", "Wait · No outreach sent"],
  ["Retry window closed", "12:30", "Invoice check", "Future renewals active · This invoice still open"],
  ["Reminder approved", "12:36", "Merchant review", "Contact permitted · Sample link only"],
  ["Capture confirmed", "12:44", "Provider receipt", "₹2,499 matched to invoice EF-2401"],
  ["Transfer initiated", "15:20", "Settlement record", "Provider transfer pending completion"],
  ["Bank credit not yet matched", "16:00", "Bank comparison", "No matching credit · Reconciliation open"],
] as const;
