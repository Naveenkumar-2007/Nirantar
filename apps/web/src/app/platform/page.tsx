import { api } from "@/lib/api";
import { notFound } from "next/navigation";
import { getSession } from "@/lib/auth";
import { canUsePlatform } from "@/lib/platform-access";
import { ist } from "@/lib/format";
import { Badge, Card, Empty, Mono, PageHeader, Stat, Table, Td, Tr } from "@/components/kit";

type Health = {
  tenants: number;
  outbox_unpublished: number;
  outbox_oldest_unpublished_s: number;
  provider_events: Record<string, number>;
  dead_letter_events: number;
  pending_approvals: number;
  failed_actions_24h: number;
  open_discrepancies: number;
};
type Tenant = {
  tenant_id: string;
  name: string;
  status: string;
  created_at: string;
  customers: number;
  debits: number;
  actions: number;
};
type Dead = {
  tenant_id: string;
  raw_event_id: string;
  provider: string;
  event_type: string;
  attempts: number;
  last_error: string | null;
  received_at: string;
};

export default async function PlatformPage({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  if (!canUsePlatform(await getSession())) notFound();
  const raw = (await searchParams).q;
  const q = typeof raw === "string" ? raw.trim().slice(0, 100) : "";
  const [h, t, d] = await Promise.all([
    api<Health>("/platform/health", { kind: "platform" }),
    api<{ items: Tenant[] }>("/platform/tenants", { kind: "platform" }),
    api<{ items: Dead[] }>("/platform/dead-letters", { kind: "platform" }),
  ]);
  const filtered = t.items.filter((x) =>
    [x.name, x.tenant_id].some((v) => v.toLowerCase().includes(q.toLowerCase())),
  );
  return (
    <>
      <PageHeader
        title="Platform console"
        subtitle="Cross-tenant operational health for the Nirantar operator (counts only — no tenant data contents)"
      />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Tenants" value={h.tenants} />
        <Stat
          label="Outbox backlog"
          value={h.outbox_unpublished}
          hint={`oldest ${Math.round(h.outbox_oldest_unpublished_s)} s`}
        />
        <Stat label="Dead-letter webhooks" value={h.dead_letter_events} />
        <Stat
          label="Failed actions (24h)"
          value={h.failed_actions_24h}
          hint={`${h.open_discrepancies} open discrepancies`}
        />
      </div>
      <section
        id="attention"
        aria-label="Operator attention"
        className="mt-6 flex flex-wrap items-center gap-4 rounded-xl border bg-card p-4 text-sm"
      >
        <strong>Operator attention</strong>
        <span>{h.pending_approvals} pending approvals</span>
        <span>{h.open_discrepancies} open discrepancies</span>
        <a className="ml-auto font-medium text-primary underline" href="#dead-letters">
          Inspect delivery failures
        </a>
      </section>
      <div id="events" />
      <Card title="Provider events by status" className="mt-6">
        <div className="flex flex-wrap gap-3">
          {Object.entries(h.provider_events).map(([s, n]) => (
            <span key={s} className="text-sm">
              <Badge>{s}</Badge> <span className="tabular-nums">{n}</span>
            </span>
          ))}
        </div>
      </Card>
      <div id="tenants" />
      <Card title="Tenants" className="mt-6">
        <form className="mb-4 flex flex-wrap gap-3" action="/platform">
          <input
            type="search"
            name="q"
            aria-label="Search loaded tenants"
            placeholder="Business name or ID"
            maxLength={100}
            defaultValue={q}
            className="rounded-lg border bg-background px-3 py-2"
          />
          <button className="font-medium text-primary">Search</button>
          {q && (
            <a href="/platform" className="self-center underline">
              Clear
            </a>
          )}
        </form>
        {!filtered.length && <Empty title="No matching businesses in this list" />}
        <Table head={["Tenant", "Name", "Status", "Customers", "Debits", "Agent actions", "Created"]}>
          {filtered.map((x) => (
            <Tr key={x.tenant_id}>
              <Td>
                <Mono>{x.tenant_id.slice(0, 14)}…</Mono>
              </Td>
              <Td>{x.name}</Td>
              <Td>
                <Badge>{x.status === "active" ? "ok" : x.status}</Badge>
              </Td>
              <Td className="tabular-nums">{x.customers}</Td>
              <Td className="tabular-nums">{x.debits}</Td>
              <Td className="tabular-nums">{x.actions}</Td>
              <Td className="text-xs text-muted-foreground">{ist(x.created_at)}</Td>
            </Tr>
          ))}
        </Table>
      </Card>
      <div id="dead-letters" className="scroll-mt-20" />
      <Card title="Dead-letter queue" className="mt-6">
        {d.items.length === 0 ? (
          <Empty title="No dead-lettered provider events" />
        ) : (
          <Table head={["Received", "Provider", "Event", "Attempts", "Last error"]}>
            {d.items.map((x) => (
              <Tr key={x.raw_event_id}>
                <Td className="text-xs">{ist(x.received_at)}</Td>
                <Td>{x.provider}</Td>
                <Td>{x.event_type}</Td>
                <Td>{x.attempts}</Td>
                <Td wrap className="text-xs">
                  {x.last_error ? "Review restricted logs" : "Unavailable"} <Mono>{x.raw_event_id}</Mono>
                </Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
      <section id="access" className="mt-6 rounded-xl border bg-card p-5 text-sm">
        <h2 className="font-semibold">Operator access</h2>
        <p>
          Platform data requires an allowlisted identity. Model changes also require the selected business’s policy
          permissions. Tenant membership alone grants no platform access.
        </p>
      </section>
    </>
  );
}
