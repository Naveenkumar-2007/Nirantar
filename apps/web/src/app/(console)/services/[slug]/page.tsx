import { Records } from "./records";
import Link from "next/link";
import { notFound } from "next/navigation";
import { catalog } from "@/lib/catalog";
import { api } from "@/lib/api";
import { Card, PageHeader } from "@/components/kit";
export default async function Service({
  params,
  searchParams,
}: {
  params: Promise<{ slug: string }>;
  searchParams: Promise<{ tab?: string }>;
}) {
  const { slug } = await params,
    s = catalog.find((x) => x.slug === slug);
  if (!s) notFound();
  const status = await api<{ paused: boolean }>("/v1/automation");
  const queue = s.href === "/recovery";
  const cases = queue
    ? "/recovery?kind=" +
      (slug === "subscriptions" ? "at_risk_debit" : slug === "payments" ? "failed_debit" : "mandate")
    : s.href;
  const tabs = [
    ["Overview", s.issue, s.check + ". " + s.action + ".", cases, "Open workspace"],
    [
      "Configuration",
      s.needs,
      "Check business connections and import status. Individual service switches are unavailable.",
      "/setup",
      "Check setup",
    ],
    [
      "Eligible cases",
      s.check,
      queue
        ? "Preview the policy decision before launching. Queue membership alone does not establish eligibility."
        : "Review the source records and their current status. A separate eligibility list is unavailable.",
      cases,
      "Review records",
    ],
    [
      "Business rules",
      "Business-wide controls",
      "Review the rules for all services before changing limits or thresholds.",
      "/automations",
      "Review policies",
    ],
    [
      "Communication",
      "Message templates",
      "Review approved wording and language variants across this business.",
      "/automations/templates",
      "Open templates",
    ],
    [
      "Approvals",
      "Business approval queue",
      "Check the action, amount and expiry before deciding.",
      "/approvals",
      "Review requests",
    ],
    [
      "Performance",
      s.metric,
      queue
        ? "Check batch outcomes and holdout comparisons. No separate service attribution is assumed."
        : "Inspect results and exceptions in the source workspace.",
      s.href,
      "View results",
    ],
    [
      "Activity history",
      "Business audit log",
      "Inspect recorded decisions and changes across services.",
      "/audit",
      "Inspect history",
    ],
  ];
  const index = Number((await searchParams).tab ?? 0);
  if (!Number.isInteger(index) || !tabs[index]) notFound();
  const [, title, body, href, action] = tabs[index];
  return (
    <>
      <Link className="text-sm text-primary" href="/services">
        ← Services
      </Link>
      <PageHeader title={s.name} subtitle={s.benefit} />
      <nav className="mb-6 flex flex-wrap gap-2 text-sm">
        {tabs.map(([name], i) => (
          <Link
            prefetch={false}
            className="rounded-lg border bg-card px-3 py-2 aria-current:bg-primary aria-current:text-primary-foreground"
            aria-current={index === i ? "page" : undefined}
            key={name}
            href={"/services/" + slug + "?tab=" + i}
          >
            {name}
          </Link>
        ))}
      </nav>
      <Card title={title} description={body}>
        <Link className="text-sm font-medium text-primary" href={href}>
          {action} →
        </Link>
      </Card>
      <Records slug={slug} tab={index} />
      <div className="mt-5 flex flex-wrap gap-4 text-sm">
        <strong>Business automation · {status.paused ? "Paused" : "Running"}</strong>
        <Link className="text-primary" href="/settings">
          Review {status.paused ? "resume" : "pause"} for all services →
        </Link>
      </div>
    </>
  );
}
