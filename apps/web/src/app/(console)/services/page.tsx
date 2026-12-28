import { getSession } from "@/lib/auth";
import Link from "next/link";
import { catalog } from "@/lib/catalog";
import { api } from "@/lib/api";
import { inr } from "@/lib/format";
import { Badge, PageHeader } from "@/components/kit";
import { icons } from "@/components/public/parts";
import { Plan } from "./plan";
import type { QueueItem } from "../recovery/workbench";

export default async function Services({ searchParams }: { searchParams: Promise<{ start?: string }> }) {
  const start = (await searchParams).start === "1";
  const session = start ? await getSession() : null;
  const business =
    session?.tenant ??
    (session ? (await api<{ businesses: { tenant_id: string }[] }>("/v1/me")).businesses[0]?.tenant_id : null);
  const setup = await api<{ steps: { key: string; status: string }[] }>("/v1/onboarding");
  const [automation, queue, invoices, checkout, health, retention, review] = await Promise.allSettled([
    api<{ paused: boolean }>("/v1/automation"),
    api<{ items: QueueItem[] }>("/v1/recovery/queue"),
    api<{ ageing: { outstanding_minor: number } }>("/v1/invoices"),
    api<{ funnel: { open_minor: number } }>("/v1/checkout-recovery"),
    api<{ open: number }>("/v1/payment-health"),
    api<{ at_risk: { summary: { at_risk: number } } | null }>("/v1/retention/overview"),
    api<{ items: unknown[] }>("/v1/finance/settlements/bank-review?limit=20&offset=0"),
  ]);
  const count = (k: string) =>
    queue.status === "fulfilled" ? queue.value.items.filter((x) => x.kind === k).length + " in queue" : null;
  const metrics = [
    count("at_risk_debit"),
    count("failed_debit"),
    checkout.status === "fulfilled" ? inr(checkout.value.funnel.open_minor) + " open" : null,
    invoices.status === "fulfilled" ? inr(invoices.value.ageing.outstanding_minor) + " outstanding" : null,
    count("mandate"),
    health.status === "fulfilled" ? health.value.open + " open incidents" : null,
    retention.status === "fulfilled" && retention.value.at_risk
      ? retention.value.at_risk.summary.at_risk + " at risk"
      : null,
    review.status === "fulfilled" ? review.value.items.length + " bank reviews loaded" : null,
  ];
  const payments = setup.steps.find((step) => step.key === "payments");
  return (
    <>
      <PageHeader
        title="Services"
        eyebrow="Recovery"
        subtitle="Review readiness and results. Automation permissions apply across the business."
        right={
          <Link className="text-sm text-primary" href="/settings">
            {automation.status === "fulfilled"
              ? automation.value.paused
                ? "Automation paused"
                : "Automation running"
              : "Automation status unavailable"}{" "}
            · Settings →
          </Link>
        }
      />
      {start ? (
        <Plan scope={business && session ? session.sub + "." + business : null} />
      ) : (
        <Link
          className="mb-5 inline-block rounded-lg bg-primary px-4 py-2 text-sm text-primary-foreground"
          href="/services?start=1"
        >
          Choose services & plan setup
        </Link>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {catalog.map((s, i) => {
          const Icon = icons[i];
          return (
            <Link
              prefetch={false}
              key={s.slug}
              href={"/services/" + s.slug}
              className="flex flex-col gap-3 rounded-xl border bg-card p-5 shadow-sm hover:border-primary"
            >
              <div className="flex items-center justify-between">
                <Icon className="text-primary" />
                <Badge>
                  {payments && payments.status !== "done" && [0, 1, 4, 5].includes(i)
                    ? "Check connection"
                    : metrics[i] === null
                      ? "Data unavailable"
                      : "Review available"}
                </Badge>
              </div>
              <h2 className="font-semibold">{s.name}</h2>
              <p className="flex-1 text-sm text-muted-foreground">{s.benefit}</p>
              <div className="flex justify-between gap-2 border-t pt-3 text-sm">
                <span>
                  {i === 0 ? "At-risk debits · " : ""}
                  {metrics[i] ?? "No metric available"}
                </span>
                <span className="text-primary">Manage →</span>
              </div>
            </Link>
          );
        })}
      </div>
    </>
  );
}
