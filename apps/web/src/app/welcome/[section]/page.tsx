import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowUpRight } from "lucide-react";
import { root, pathFor } from "@/components/workforce/story";
import { Demo } from "@/components/workforce/demo";

const pages: Record<string, [string, string, string[][]]> = {
  product: [
    "One case, from failure to evidence.",
    "Track the money, the customer conversation and each approval in one place.",
    [
      [
        "Recovery overview",
        "Follow open cases, failed debits, approvals and verified recovery. The merchant console uses your business records.",
        "/",
      ],
      [
        "Payment health",
        "Investigate declines and gateway degradation. Keep automatic retries on hold when the outcome is uncertain.",
        "/payment-health",
      ],
      ["Agent activity", "Review the actions proposed, blocked and executed by the workforce.", "/agents"],
      ["Conversations", "Review messages and customer responses with access controls.", "/conversations"],
      ["Model monitoring", "Inspect model versions and performance before changing routing.", "/models"],
      ["Approvals & policy", "Review exceptions before any privileged action.", "/approvals"],
      ["Audit history", "Trace the evidence behind each decision.", "/audit"],
      ["Connections", "Manage payment and communication integrations.", "/setup"],
      [
        "Recovery analytics",
        "Check a recovery against a comparison group before claiming uplift.",
        "/experiments",
      ],
    ],
  ],
  workforce: [
    "How agents coordinate.",
    "Each case records the proposed action, policy decision and outcome.",
    [
      ["Decision engine", "Classify the event and compare a reminder with waiting or escalation.", pathFor(4)],
      ["Policy checks", "Respect permissions, prior payments, budgets and consent.", pathFor(3)],
      ["Communication", "Offer a permitted follow-up and stop on refusal.", pathFor(4)],
      ["Verification", "Check provider evidence before counting a capture.", pathFor(8)],
    ],
  ],
  intelligence: [
    "Evidence behind each recommendation.",
    "Review model versions and data quality before relying on a score. Merchant results require authorized data.",
    [
      ["Data readiness", "Check coverage and sync problems before training.", "/data"],
      ["Model registry", "Review training results, versions and available benchmarks.", "/models"],
      [
        "Incremental impact",
        "Use holdout experiments to separate recovery from natural repayment.",
        "/experiments",
      ],
    ],
  ],
  health: [
    "See when payments degrade.",
    "Investigate changes before scheduling another attempt.",
    [
      ["Payment health", "Review failure categories and incidents.", "/payment-health"],
      ["Affected debits", "Trace payment status and history.", "/debits"],
      ["Reconciliation", "Keep late responses separate from settlement evidence.", "/settlements"],
    ],
  ],
  about: [
    "Built for payment operations.",
    "Nirantar brings merchants, finance reviewers and recovery teams into one auditable workflow.",
    [
      ["Approach", "Start with a single failure and prove each step.", "/welcome/docs"],
      ["Pilot", "Validate controls in a limited environment before enabling outreach.", "/welcome/contact"],
    ],
  ],
  privacy: [
    "Privacy overview",
    "This product summary is pending legal review. Pilot terms must define access and retention before customer data is shared.",
    [
      ["Public demo", "Fictional scenarios run in this browser. Voice preview uses local voices where available."],
      [
        "Merchant records",
        "Authorized business users can access operational payment and communication records under role controls.",
      ],
      [
        "Requests",
        "Contact your business administrator or pilot contact for access, correction and deletion requests.",
      ],
    ],
  ],
  terms: [
    "Pilot terms overview",
    "This overview is for evaluation. A separate agreement is required before live merchant use.",
    [
      ["Simulation", "The public experience moves no funds and offers no guarantee of recovery."],
      ["Authority", "Businesses must have permission to connect accounts and communicate with customers."],
      ["Access", "Usage limits, provider fees, support and retention must be agreed before activation."],
    ],
  ],
  api: [
    "API reference",
    "Selected authenticated read operations. Use your assigned environment and business credentials on a trusted server. Never embed credentials in browser code.",
    [
      ["GET /v1/overview", "Debit counts, recovery rates and experiment summaries."],
      ["GET /v1/agents/activity", "Agent activity with limit and cursor pagination."],
      ["GET /v1/payment-health", "Business payment health and incident data."],
      [
        "GET /v1/finance/settlements",
        "Read provider records with year and month parameters. A settlement is separate from bank confirmation.",
      ],
      [
        "Access errors",
        "Renew an expired session on 401. Request the required role on 403. Never switch to a privileged fallback key.",
      ],
    ],
  ],
  solutions: [
    "Where does revenue slip away?",
    "Choose a workflow to explore the customer experience and the controls behind it.",
    [
      [
        "Subscription businesses",
        "Fitness studios, SaaS and memberships with failed renewals.",
        root + "/subscriptions",
      ],
      ["Online stores", "Abandoned checkout sessions and incomplete payments.", root + "/checkout"],
      ["B2B services", "Overdue invoices and promises to pay.", root + "/invoices"],
      ["Payments teams", "Processor failures, delayed responses and duplicate prevention.", root + "/payments"],
    ],
  ],
  subscriptions: [
    "Keep renewals moving.",
    "Handle recurring payment failures without repeated blind retries.",
    [
      ["Diagnose", "Separate low balance, provider outages and revoked mandates."],
      ["Choose", "Wait, request new authorization or offer a secure link with consent."],
      ["Verify", "Match the capture before stopping reminders. Track settlement separately."],
    ],
  ],
  checkout: [
    "Help shoppers pick up where they left off.",
    "Return to an unfinished checkout without chasing completed orders.",
    [
      ["Identify", "Wait for the abandonment window and check the order is unpaid."],
      ["Remind", "Send an approved reminder only when the shopper permits contact."],
      ["Stop", "A completed order, opt-out or contact limit ends outreach."],
    ],
  ],
  invoices: [
    "A clearer path to payment.",
    "Help finance teams manage outstanding invoices and partial payments.",
    [
      ["Age the balance", "Review due dates and credits before contacting the billing team."],
      ["Track commitments", "Record promised dates and hold disputed invoices for review."],
      ["Reconcile", "Apply verified payments to the outstanding balance and investigate exceptions."],
    ],
  ],
  payments: [
    "Recover a failed payment safely.",
    "An uncertain gateway response needs investigation before another charge.",
    [
      ["Monitor", "Group gateway errors and detect elevated failure rates."],
      ["Protect", "Pause repeat attempts while checking for a late capture."],
      ["Reconcile", "Review the amount, currency, order and provider evidence."],
    ],
  ],
  integrations: [
    "Connect the systems you trust.",
    "Availability depends on provider approval, configuration and consent.",
    [
      ["Razorpay", "Sandbox captures tested. Settlement evidence is tracked separately."],
      ["Sarvam", "Synthetic speech and intent tests passed. Independent speaker evaluation remains open."],
      ["Exotel", "Voice gateway integrated. Outbound traffic remains restricted pending acceptance."],
      ["WhatsApp & SMS", "Adapters require approved senders, templates and consent. Demo delivery is simulated."],
      ["Setu", "Sandbox onboarding pending. Authorized statement comparison is available separately."],
      ["Email", "Planned for this communication journey. No demo messages leave your browser."],
    ],
  ],
  security: [
    "Control stays with your business.",
    "Protect customer choice and keep a record of every permitted action.",
    [
      ["Access", "Tenant-scoped access and role checks protect financial operations."],
      ["Contact controls", "Opt-outs, wrong numbers and uncertain calls stop automation for review."],
      [
        "Money movement",
        "A model cannot verify a payment. Provider evidence and reconciliation have separate checks.",
      ],
      ["Assurance", "Independent security and compliance reviews remain required before deployment."],
    ],
  ],
  pricing: [
    "Explore first. Pilot with limits.",
    "Our proposed pilot has no platform subscription fee. Access is by invitation, subject to onboarding and agreed usage limits.",
    [
      [
        "Interactive demo",
        "Free to explore. No account, payment method or customer data required.",
        root + "/demo",
      ],
      [
        "Merchant pilot",
        "Start with read-only analysis. Agree on duration, usage caps and provider costs before activation.",
        root + "/contact",
      ],
      ["Future plans", "Paid subscriptions are not open. No automatic upgrade or billing at pilot expiry."],
    ],
  ],
  docs: [
    "How recovery works.",
    "Trace one illustrative case, or open the authenticated tools with your business account.",
    [
      ["Developer API", "Review authenticated read operations.", root + "/api"],
      ["01 · Detection", "Validate the event and check for duplicates.", pathFor(1)],
      ["02 · Decisions", "Compare permitted recovery strategies.", pathFor(4)],
      ["03 · Customer contact", "Respect preferences, opt-outs and quiet hours.", pathFor(6)],
      ["04 · Evidence", "Distinguish verified capture from settlement and bank credit.", pathFor(8)],
    ],
  ],
  contact: [
    "Plan your pilot.",
    "We are onboarding by invitation. No public application is collected here.",
    [
      ["Existing merchant", "Sign in to manage your business or speak to your onboarding contact.", "/login"],
      [
        "New business",
        "Explore the demo first. Share your business type and target workflow with your Nirantar inviter. Never send customer data or keys.",
        root + "/demo",
      ],
    ],
  ],
};
export async function generateMetadata({ params }: { params: Promise<{ section: string }> }) {
  const item = pages[(await params).section];
  return { title: item?.[0], description: item?.[1] };
}
export function generateStaticParams() {
  return Object.keys(pages).map((section) => ({ section }));
}
export const dynamicParams = false;
export default async function Overview({ params }: { params: Promise<{ section: string }> }) {
  const { section } = await params;
  if (!Object.hasOwn(pages, section)) notFound();
  const [title, intro, cards] = pages[section];
  return (
    <main className="wf-inner">
      <div className="wf-kicker">
        <i />
        Nirantar · {section}
      </div>
      <h1>{title}</h1>
      <p>{intro}</p>
      {section === "product" && <Demo summary />}
      <div className="wf-grid">
        {cards.map(([name, body, href], i) => {
          const content = (
            <>
              <small>{String(i + 1).padStart(2, "0")}</small>
              <h2>
                {name}
                {href && <ArrowUpRight size={19} />}
              </h2>
              <p>{body}</p>
            </>
          );
          return href ? (
            <Link prefetch={false} key={name} href={href}>
              {content}
            </Link>
          ) : (
            <article key={name}>{content}</article>
          );
        })}
      </div>
      <Link href={root + "/demo"} className="wf-primary">
        Try Interactive Demo <ArrowUpRight size={18} />
      </Link>
    </main>
  );
}
