import Link from "next/link";
import { api, ApiError } from "@/lib/api";
import { inr, pct, ist } from "@/lib/format";
import { Badge, PageHeader, Stat, Table, Tr, Td, Empty, Card } from "@/components/kit";
type Cohort = {
  failures: number;
  principal_minor: number;
  evaluated: number;
  evaluated_minor: number;
  recovered: number;
  recovered_minor: number;
};
type Report = {
  totals: Cohort;
  by_first_error: Record<string, Cohort>;
  generated_at: string;
  outcome_days: number;
  source: string;
  rate: number | null;
  awaiting_window: number;
};
export default async function Reports({ searchParams }: { searchParams: Promise<{ days?: string }> }) {
  const value = Number((await searchParams).days);
  const days = [30, 90, 180, 365].includes(value) ? value : 90;
  let r: Report;
  try {
    r = await api<Report>("/v1/recovery/failure-report?days=" + days);
  } catch (e) {
    if (e instanceof ApiError && e.status === 403)
      return (
        <Empty title="Audit access required" hint="Ask your business administrator for read access to reports." />
      );
    throw e;
  }
  const t = r.totals;
  return (
    <>
      <PageHeader
        eyebrow="Finance / Reports"
        title="Recovery audit"
        subtitle={"Read-only · First verified INR failure in the last " + days + " days · " + ist(r.generated_at)}
        right={
          <Badge tone={r.source === "tenant_records" ? "info" : "warn"}>
            {r.source === "tenant_records" ? "Business records" : "Test or mixed data"}
          </Badge>
        }
      />
      <nav aria-label="Reporting period" className="mb-5 flex flex-wrap gap-2 text-sm">
        {[30, 90, 180, 365].map((d) => (
          <Link
            key={d}
            aria-current={d === days ? "page" : undefined}
            className="rounded-lg border bg-card px-3 py-2 aria-current:bg-primary aria-current:text-primary-foreground"
            href={"/reports?days=" + d}
          >
            {d} days
          </Link>
        ))}
      </nav>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <Stat label="Failed principal" value={inr(t.principal_minor)} hint={t.failures + " unique debits"} />
        <Stat
          label="Evaluated principal"
          value={inr(t.evaluated_minor)}
          hint={t.evaluated + " completed observation windows"}
        />
        <Stat
          emphasis
          label="Verified gross captures"
          value={inr(t.recovered_minor)}
          hint={t.recovered + " recovered debits"}
        />
        <Stat label="Recovery rate" value={pct(r.rate)} hint={r.awaiting_window + " awaiting full window"} />
      </div>
      <Card
        className="mt-6"
        title="First failure reason"
        description={
          "Only intact verified captures within " +
          r.outcome_days +
          " days count. Recent failures remain outside the rate until the full window passes."
        }
      >
        {!t.failures ? (
          <Empty title="No verified failures in this period" hint="Check the history import in Integrations." />
        ) : (
          <Table head={["Reason", "Failures", "Principal", "Evaluated", "Recovered", "Gross captures", "Rate"]}>
            {Object.entries(r.by_first_error).map(([code, c]) => (
              <Tr key={code}>
                <Td wrap>{code.replaceAll("_", " ")}</Td>
                <Td>{c.failures}</Td>
                <Td>{inr(c.principal_minor)}</Td>
                <Td>{c.evaluated}</Td>
                <Td>{c.recovered}</Td>
                <Td>{inr(c.recovered_minor)}</Td>
                <Td>{c.evaluated ? pct(c.recovered / c.evaluated) : "—"}</Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
      <p className="my-5 max-w-3xl text-sm text-muted-foreground">
        A capture does not establish incremental impact, settlement or bank credit. Failed principal includes later
        recoveries. Check open balances separately. Duplicate counts and outreach eligibility are unavailable in
        this report.
      </p>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {[
          ["Review eligibility and batch costs", "/recovery"],
          ["Compare holdouts", "/experiments"],
          ["Inspect bank exceptions", "/settlements"],
          ["Outstanding invoices", "/receivables"],
          ["Retention cohorts", "/retention"],
          ["Configure policies", "/automations"],
        ].map(([title, url]) => (
          <Link
            className="rounded-lg border bg-card p-4 text-sm font-medium hover:text-primary"
            href={url}
            key={url}
          >
            {title} →
          </Link>
        ))}
      </div>
    </>
  );
}
