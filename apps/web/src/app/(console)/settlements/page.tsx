import Link from "next/link";
import { Landmark, ArrowUpRight } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { day, ist } from "@/lib/format";
import { period, classify, money, type Report } from "@/lib/settlements";
import { Badge, Card, Empty, Mono, PageHeader, Stat, Table, Td, Tr } from "@/components/kit";
import { Button } from "@/components/ui/button";

type Query = { period?: string; snapshot?: string; offset?: string };
type Review = {
  snapshot_id: string;
  provider: string;
  year: number;
  month: number;
  created_at: string;
  reasons: Record<string, number>;
};
const base = "/v1/finance/settlements";

async function Queue({ offset }: { offset: number }) {
  const data = await api<{ items: Review[]; next_offset: number | null }>(
    base + "/bank-review?limit=20&offset=" + offset,
  ).catch((error) => {
    if (error instanceof ApiError && error.status === 403) return null;
    throw error;
  });
  if (!data)
    return (
      <Empty
        title="Bank review requires approval access"
        hint="You can still request a monthly provider report above."
      />
    );
  return (
    <>
      {!data.items.length ? (
        <Empty
          title="No comparisons awaiting review on this page"
          hint="Only saved comparisons appear here. Missing bank evidence can still exist."
        />
      ) : (
        <ul className="divide-y">
          {data.items.map((row) => (
            <li key={row.snapshot_id}>
              <Link
                className="flex flex-wrap items-center gap-4 py-4 hover:text-primary"
                href={"/settlements?snapshot=" + encodeURIComponent(row.snapshot_id)}
                prefetch={false}
              >
                <div className="min-w-44">
                  <strong>
                    {row.provider} · {row.year}-{String(row.month).padStart(2, "0")}
                  </strong>
                  <p className="text-xs text-muted-foreground">
                    {day(row.created_at)} · {ist(row.created_at)} IST
                  </p>
                </div>
                <div className="flex flex-1 flex-wrap gap-2">
                  {Object.entries(row.reasons).map(([reason, count]) => (
                    <Badge key={reason} tone="warn">
                      {count} {reason.replaceAll("_", " ")}
                    </Badge>
                  ))}
                </div>
                <span className="flex items-center gap-1 text-sm">
                  Inspect snapshot <ArrowUpRight size={15} />
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
      <nav aria-label="Exception pages" className="flex justify-between text-sm text-primary underline">
        {offset > 0 && <Link href={"/settlements?offset=" + Math.max(0, offset - 20)}>Previous</Link>}
        {data.next_offset !== null && <Link href={"/settlements?offset=" + data.next_offset}>Next</Link>}
      </nav>
    </>
  );
}

async function Evidence({ query }: { query: Query }) {
  const date = period(query.period);
  const id = query.snapshot;
  if (id !== undefined && (typeof id !== "string" || !/^[a-zA-Z0-9_-]{1,100}$/.test(id)))
    return <Empty title="Invalid snapshot reference" />;
  if (!date && !id) return <Empty title="Choose a valid month from January 2000 onward" />;
  const path = id ? base + "/snapshots/" + id : base + "?year=" + date!.year + "&month=" + date!.month;
  let report: Report;
  try {
    report = await api<Report>(path);
  } catch (error) {
    if (!(error instanceof ApiError)) throw error;
    const messages: Record<number, string> = {
      403: "Your role cannot view this report.",
      404: "This snapshot is unavailable for this business.",
      409: "Check provider setup and the settlement records.",
      502: "The provider did not return a report. Try again later.",
    };
    return (
      <Empty title="Report unavailable" hint={messages[error.status] ?? "Check your session and try again."} />
    );
  }
  if (date && !id && (report.year !== date.year || report.month !== date.month))
    return <Empty title="The report period does not match your request" />;
  const rows = report.items;
  const counts = rows.reduce(
    (a, row) => {
      a[classify(row)]++;
      return a;
    },
    { Matched: 0, Review: 0, Pending: 0 },
  );
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-semibold">
          {report.provider} · {report.year}-{String(report.month).padStart(2, "0")}
        </h2>
        <Badge tone="info">{id ? "Saved snapshot · " + day(report.observed_at) : "Provider report"}</Badge>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label="Matched and settled" value={counts.Matched} hint="Payment and refund entries" />
        <Stat label="Pending settlement" value={counts.Pending} hint="Local evidence matched" />
        <Stat label="Needs review" value={counts.Review} hint="Missing proof or a difference" />
      </div>
      {Object.entries(report.totals_by_currency).map(([currency, t]) => (
        <Card
          key={currency}
          title={"Provider totals · " + currency}
          description="Includes all settled entries, even those requiring review. Net is credits less debits. Fees and taxes are shown separately."
        >
          <dl className="grid grid-cols-2 gap-4 md:grid-cols-5">
            {Object.entries({
              Net: t.net_minor,
              Credits: t.credit_minor,
              Debits: t.debit_minor,
              Fees: t.fee_minor,
              Tax: t.tax_minor,
            }).map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs text-muted-foreground">{label}</dt>
                <dd className="font-semibold tabular-nums">{money(value, currency)}</dd>
              </div>
            ))}
          </dl>
        </Card>
      ))}
      <Card
        title="Settlement entries"
        description="Bank credit is unconfirmed in this report. Open a linked debit to review payment history."
      >
        {!rows.length ? (
          <Empty title="No provider entries for this month" />
        ) : (
          <Table head={["Event", "Amount", "Local evidence", "Provider", "Review status", "Debit"]}>
            {rows.map((row) => (
              <Tr key={JSON.stringify([row.type, row.entity_id, row.settlement_id])}>
                <Td>
                  {row.type}
                  <br />
                  <Mono>{row.entity_id}</Mono>
                </Td>
                <Td>{money(row.amount, row.currency)}</Td>
                <Td>{row.match.replaceAll("_", " ")}</Td>
                <Td>
                  {row.settled ? "Settled" : "Pending"}
                  <br />
                  <Mono>{row.settlement_id ?? "No reference"}</Mono>
                </Td>
                <Td>
                  <Badge tone={classify(row) === "Matched" ? "good" : "warn"}>{classify(row)}</Badge>
                </Td>
                <Td>
                  {row.debit_id ? (
                    <Link
                      className="text-primary underline"
                      href={"/debits/" + encodeURIComponent(row.debit_id)}
                      prefetch={false}
                    >
                      {row.debit_id}
                    </Link>
                  ) : (
                    "Unlinked"
                  )}
                </Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
    </div>
  );
}

export default async function Settlements({ searchParams }: { searchParams: Promise<Query> }) {
  const query = await searchParams;
  const offset = typeof query.offset === "string" && /^\d{1,8}$/.test(query.offset) ? Number(query.offset) : 0;
  return (
    <>
      <PageHeader
        eyebrow="Finance"
        title="Settlements"
        subtitle="Trace each payment from a local capture to a provider settlement and separate bank evidence."
        right={
          <Link className="text-sm text-primary underline" href="/audit">
            Audit trail
          </Link>
        }
      />
      <section className="mb-6 flex flex-wrap items-center justify-between gap-5 rounded-2xl bg-[#0a1c38] p-6 text-[#ffffff]">
        <div className="max-w-lg">
          <Landmark className="mb-3 text-[#76dcca]" />
          <h2 className="font-semibold text-2xl">Reconcile a month</h2>
          <p className="mt-2 text-sm text-[#b6cce9]">
            Request a read-only report from the connected provider. This won’t move funds or create a snapshot.
          </p>
        </div>
        <form action="/settlements" className="flex flex-wrap items-end gap-2">
          <label className="grid gap-2 text-sm">
            Report month
            <input
              type="month"
              name="period"
              required
              min="2000-01"
              max="9999-12"
              defaultValue={period(query.period) ? query.period : ""}
              className="h-10 rounded-lg bg-white px-3 text-black scheme-light"
            />
          </label>
          <Button type="submit" className="h-10 bg-[#9cebdc] text-[#26180e] hover:bg-[#ccfff2]">
            View report
          </Button>
        </form>
      </section>
      {query.snapshot !== undefined || query.period !== undefined ? (
        <>
          <Link href="/settlements" className="mb-5 inline-block text-sm text-primary underline">
            Back to bank review
          </Link>
          <Evidence query={query} />
        </>
      ) : (
        <Card
          title="Bank review queue"
          description="Latest saved comparisons that need attention. Review the source records before treating funds as received."
        >
          <Queue offset={offset} />
        </Card>
      )}
    </>
  );
}
