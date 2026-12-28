import Link from "next/link";
import { ArrowRight, BadgeIndianRupee, ClipboardCheck, ShieldAlert, Wallet } from "lucide-react";
import { api } from "@/lib/api";
import { inr, pct } from "@/lib/format";
import { Badge, Card, Empty, PageHeader, Stat } from "@/components/kit";
import { Button } from "@/components/ui/button";

import type { QueueItem } from "./recovery/workbench";

async function Exposure() {
  const queue = await api<{ items: QueueItem[] }>("/v1/recovery/queue").catch(() => null);
  if (!queue)
    return (
      <p className="mb-5">
        Queue unavailable. <Link href="/recovery">Check access or retry</Link>
      </p>
    );
  const failures = queue.items.filter((x) => x.kind === "failed_debit");
  const open = failures.reduce((sum, x) => sum + x.amount_minor, 0);
  const review = failures.filter((x) => x.action);
  const waiting = failures.filter((x) => x.state === "provider_hold");
  const next = review[0] ?? waiting[0] ?? failures[0];
  return (
    <section className="mb-6 grid gap-5 rounded-xl bg-[#193c2e] p-6 text-[#fcfaf5] md:grid-cols-2">
      <div>
        <span className="text-sm">Open failed debits · {failures.length} in queue</span>
        <h2 className="my-2 font-serif text-4xl tabular-nums">{inr(open)}</h2>
        <p className="text-sm">
          {review.length} to preview · {waiting.length} provider holds ·{" "}
          {failures.filter((x) => x.state === "in_batch").length} in batches
        </p>
      </div>
      <div className="border-white/25 md:border-l md:pl-6">
        <h2 className="font-semibold">
          {next?.action ? "Preview a reminder" : next ? "Review the hold" : "No unresolved debit in the queue"}
        </h2>
        <p className="my-2 text-sm">
          {next
            ? inr(next.amount_minor) + " · " + next.why
            : "Inspect upcoming payments and mandate issues separately."}
        </p>
        <Link
          className="text-sm underline underline-offset-4"
          href={
            "/recovery?kind=failed_debit" + (next?.subject_id ? "&q=" + encodeURIComponent(next.subject_id) : "")
          }
        >
          Check eligibility and policy →
        </Link>
      </div>
    </section>
  );
}

type Inc = {
  incremental_recovery_rate: number;
  ci95: [number, number];
  incremental_value_per_customer_minor: number;
  incremental_value_total_minor: number;
  significant: boolean;
};
type Overview = {
  debits: { total: number; by_status: Record<string, { n: number; amount_minor: number }> };
  failed_debits: number;
  recovered: { count: number; amount_minor: number };
  recovery_rate: number | null;
  agent_actions_30d: Record<string, number>;
  pending_approvals: number;
  open_cases: number;
  experiment: null | {
    id: string;
    name: string;
    analysis: {
      arms: Record<string, { n: number; recovery_rate: number; value_minor: number }>;
      incremental: Record<string, Inc> | null;
      note?: string;
    };
  };
};

/* Proportion bar: thin mark, rounded data-end, value labelled in text ink (never colour-only). */
function Meter({
  label,
  value,
  max,
  display,
  series = 1,
}: {
  label: React.ReactNode;
  value: number;
  max: number;
  display: string;
  series?: number;
}) {
  const w = max > 0 && value > 0 ? Math.min(100, Math.max(2, (value / max) * 100)) : 0;
  return (
    <div className="group">
      <div className="mb-1 flex items-center justify-between gap-3 text-sm">
        <span className="min-w-0 truncate">{label}</span>
        <span className="tabular-nums text-muted-foreground">{display}</span>
      </div>
      <div className="h-2 rounded-full bg-muted" role="img" aria-label={display}>
        <div
          className="h-2 rounded-full transition-all group-hover:opacity-80"
          style={{ width: `${w}%`, background: `var(--series-${series})` }}
        />
      </div>
    </div>
  );
}

const STATUS_ORDER = ["succeeded", "attempting", "notified", "scheduled", "failed", "cancelled"];
const rank = (s: string) => (STATUS_ORDER.includes(s) ? STATUS_ORDER.indexOf(s) : 99);

type Today = {
  date: string;
  collected_today: Money;
  due_today: Money;
  due_tomorrow: Money;
  overdue: Money;
  recovered_7d: Money;
  promises_due_today: number;
  promises_broken_7d: number;
  approvals_waiting: number;
  live_incidents: number;
};
type Money = { n: number; minor: number };

function Tile({
  href,
  label,
  value,
  hint,
  alert,
}: {
  href: string;
  label: string;
  value: string;
  hint: string;
  alert?: boolean;
}) {
  return (
    <Link
      href={href}
      className={`rounded-xl border p-3 transition-colors hover:bg-accent/60 ${alert ? "border-danger/40 bg-danger-soft/40" : "border-border bg-card"}`}
    >
      <div className="text-xs text-muted-foreground">{label}</div>
      <div className="mt-1 text-lg font-semibold tabular-nums">{value}</div>
      <div className="text-xs text-muted-foreground">{hint}</div>
    </Link>
  );
}

export default async function OverviewPage() {
  const [o, t] = await Promise.all([api<Overview>("/v1/overview"), api<Today>("/v1/today")]);
  const setup =
    !o.debits.total && !o.open_cases && !o.pending_approvals
      ? await api<{ steps: { key: string; status: string }[] }>("/v1/onboarding")
      : null;
  const needsConnection = setup?.steps.some((step) => step.key === "payments" && step.status === "todo");
  const succeeded = o.debits.by_status["succeeded"];
  const exp = o.experiment;
  const arms = exp ? Object.entries(exp.analysis.arms) : [];
  const actions = Object.entries(o.agent_actions_30d).sort((a, b) => b[1] - a[1]);
  const maxAction = Math.max(0, ...actions.map(([, n]) => n));
  const statuses = Object.entries(o.debits.by_status).sort((a, b) => rank(a[0]) - rank(b[0]));
  return (
    <>
      <PageHeader
        eyebrow="Overview"
        title="Recovery Command Centre"
        subtitle="Track debit captures and recovery activity. Provider settlements and bank credits require separate evidence."
        right={
          <Button asChild variant="outline" size="sm">
            <Link href="/approvals">
              Review approvals
              <ArrowRight />
            </Link>
          </Button>
        }
      />

      {needsConnection && (
        <Card className="mb-6" title="Connect your payment stack to start identifying revenue at risk.">
          <Link className="text-primary underline" href="/setup">
            Review connection permissions and import options
          </Link>
        </Card>
      )}
      <Exposure />
      <nav className="mb-5 flex flex-wrap gap-5 text-sm font-medium text-primary">
        <Link href="/services">Explore services →</Link>
        <Link href="/reports">Read-only recovery audit →</Link>
        <Link href="/setup">Check connections →</Link>
      </nav>
      <Link
        href="/settlements"
        className="mb-6 flex items-center gap-3 rounded-xl border bg-card p-4 text-sm hover:bg-accent"
      >
        <BadgeIndianRupee className="size-5 shrink-0 text-primary" />
        Check provider settlements, refunds and unmatched bank credits{" "}
        <ArrowRight className="ml-auto size-4 shrink-0" />
      </Link>
      <section aria-label="Today" className="mb-6">
        <div className="mb-2 text-xs font-medium uppercase tracking-wider text-muted-foreground">
          Today · {t.date}
        </div>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
          <Tile
            href="/debits?status=succeeded"
            label="Captured today"
            value={inr(t.collected_today.minor)}
            hint={`${t.collected_today.n} payments`}
          />
          <Tile
            href="/debits?status=scheduled"
            label="Due today"
            value={inr(t.due_today.minor)}
            hint={`${t.due_today.n} due · tomorrow ${t.due_tomorrow.n}`}
          />
          <Tile
            href="/recovery"
            label="Overdue"
            value={inr(t.overdue.minor)}
            hint={`${t.overdue.n} to recover`}
            alert={t.overdue.n > 0}
          />
          <Tile
            href="/recovery"
            label="Promises today"
            value={String(t.promises_due_today)}
            hint={`${t.promises_broken_7d} broken this week`}
          />
          <Tile
            href="/approvals"
            label="Your decisions"
            value={String(t.approvals_waiting)}
            hint="approvals waiting"
            alert={t.approvals_waiting > 0}
          />
          <Tile
            href="/payment-health"
            label="Payment incidents"
            value={String(t.live_incidents)}
            hint={t.live_incidents ? "review affected routes" : `recovered ${inr(t.recovered_7d.minor)} this week`}
            alert={t.live_incidents > 0}
          />
        </div>
      </section>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat
          emphasis
          label="Recovered debit captures"
          icon={<BadgeIndianRupee />}
          value={inr(o.recovered.amount_minor)}
          hint={`${o.recovered.count} debits · recovery rate ${pct(o.recovery_rate)}`}
        />
        <Stat
          label="All successful debits"
          icon={<Wallet />}
          value={inr(succeeded?.amount_minor)}
          hint={`${succeeded?.n ?? 0} of ${o.debits.total} debits`}
        />
        <Stat
          label="Failed at debit"
          icon={<ShieldAlert />}
          value={o.failed_debits}
          hint="provider-reported failures"
        />
        <Stat
          label="Needs a person"
          icon={<ClipboardCheck />}
          value={o.pending_approvals}
          hint={`${o.open_cases} open cases`}
        />
      </div>

      <div className="mt-6 grid gap-4 xl:grid-cols-3">
        <Card
          title="Incremental impact"
          className="xl:col-span-2"
          description="Compare recovery rates against a randomized holdout to estimate additional captures."
          action={exp && <Badge tone="info">{exp.name}</Badge>}
        >
          {!exp ? (
            <Empty
              title="No experiment running"
              hint="Start a holdout experiment to measure what recovery actions add."
            />
          ) : (
            <div className="space-y-5">
              <div className="space-y-3">
                {arms.map(([arm, a]) => (
                  <Meter
                    key={arm}
                    series={arm === "holdout" ? 2 : 1}
                    value={a.recovery_rate}
                    max={1}
                    label={
                      <span className="flex items-center gap-2">
                        <span className="font-medium capitalize">{arm}</span>
                        <span className="text-xs text-muted-foreground">
                          {a.n} customers · {inr(a.value_minor)}
                        </span>
                      </span>
                    }
                    display={`${pct(a.recovery_rate)} recovered`}
                  />
                ))}
              </div>
              {exp.analysis.incremental && Object.keys(exp.analysis.incremental).length > 0 ? (
                Object.entries(exp.analysis.incremental).map(([arm, inc]) => (
                  <div key={arm} className="rounded-lg border border-border bg-muted/40 p-4">
                    <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                      <span className="text-2xl font-semibold tracking-tight">
                        {inc.incremental_recovery_rate >= 0 ? "+" : ""}
                        {pct(inc.incremental_recovery_rate)}
                      </span>
                      <span className="text-sm text-muted-foreground">
                        recovery points from <b className="font-medium text-foreground">{arm}</b>
                      </span>
                      <Badge tone={inc.significant ? "good" : "warn"}>
                        {inc.significant ? "significant" : "not yet significant"}
                      </Badge>
                    </div>
                    <div className="mt-1 text-sm text-muted-foreground">
                      95% CI {pct(inc.ci95[0])} to {pct(inc.ci95[1])} · ≈ {inr(inc.incremental_value_total_minor)}{" "}
                      incremental
                    </div>
                  </div>
                ))
              ) : (
                <p className="text-sm text-muted-foreground">
                  {exp.analysis.note ?? "Not enough data for an incrementality estimate yet."}
                </p>
              )}
            </div>
          )}
        </Card>

        <Card
          title="Decision activity"
          description="Last 30 days, by outcome"
          action={
            <Button asChild variant="ghost" size="sm">
              <Link href="/agents">
                Activity
                <ArrowRight />
              </Link>
            </Button>
          }
        >
          {actions.length === 0 ? (
            <Empty title="No agent actions yet" />
          ) : (
            <div className="space-y-3">
              {actions.map(([s, n]) => (
                <Meter
                  key={s}
                  value={n}
                  max={maxAction}
                  display={String(n)}
                  label={<Badge>{s.replaceAll("_", " ")}</Badge>}
                />
              ))}
            </div>
          )}
        </Card>
      </div>

      <Card title="Debits by status" className="mt-6" description={`${o.debits.total} debits in total`}>
        {statuses.length === 0 ? (
          <Empty title="No debits yet" hint="They appear once your history is imported." />
        ) : (
          <div className="grid gap-x-8 gap-y-4 md:grid-cols-2">
            {statuses.map(([s, v]) => (
              <Link key={s} href={`/debits?status=${s}`} className="-m-1 rounded-md p-1 hover:bg-accent/60">
                <Meter
                  value={v.n}
                  max={o.debits.total}
                  display={`${v.n} · ${inr(v.amount_minor)}`}
                  label={<Badge>{s}</Badge>}
                />
              </Link>
            ))}
          </div>
        )}
      </Card>
    </>
  );
}
