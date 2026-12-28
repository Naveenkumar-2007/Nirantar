import { api, ApiError } from "@/lib/api";
import { inr, ist } from "@/lib/format";
import { Card, Empty } from "@/components/kit";
import Link from "next/link";
import type { SettingsResponse } from "../../automations/types";
import type { QueueItem } from "../../recovery/workbench";

type Row = [string, string, string?];
async function records(slug: string, tab: number): Promise<[string, Row[]]> {
  switch (tab) {
    case 1: {
      const setup = await api<{ steps: { title: string; status: string }[] }>("/v1/onboarding");
      return ["Business connections", setup.steps.map((x) => [x.title, x.status])];
    }
    case 3: {
      const { effective } = await api<SettingsResponse>("/v1/settings");
      const p = effective.policy;
      return [
        "Current business policy",
        [
          ["Contact window", p.contact_window.join(" – ")],
          ["Contact limit per seven days", String(p.max_contacts_7d)],
          ["Pre-debit notice", p.predebit_notice_hours + " hours"],
          ["Voice registered", p.voice_registered ? "Yes" : "No"],
          ["Refund approval above", inr(p.refund_approval_above_minor)],
        ],
      ];
    }
    case 4: {
      const { items } = await api<{
        items: { key: string; channel: string; language: string; live: { version: number } }[];
      }>("/v1/templates");
      return [
        "Business templates",
        items.map((x) => [x.key.replaceAll("_", " "), x.channel + " · " + x.language + " · v" + x.live.version]),
      ];
    }
    case 5: {
      const { items } = await api<{ items: { reason: string; expires_at: string }[] }>(
        "/v1/approvals?status=pending",
      );
      return [
        "Pending across this business",
        items.map((x) => [x.reason, "Expires " + ist(x.expires_at), "/approvals"]),
      ];
    }
    case 7: {
      const { items } = await api<{ items: { at: string; action: string }[] }>("/v1/audit?limit=10");
      return ["Latest business changes", items.map((x) => [x.action, ist(x.at)])];
    }
  }
  switch (slug) {
    case "invoices": {
      const { ageing: a } = await api<{
        ageing: {
          outstanding_minor: number;
          collected_30d_minor: number;
          buckets: Record<string, { minor: number; n: number }>;
        };
      }>("/v1/invoices");
      const buckets = Object.entries(a.buckets).map(
        ([label, x]): Row => [label.replaceAll("_", " ") + " · " + x.n + " invoices", inr(x.minor)],
      );
      return [
        "Receivables",
        [
          ["Outstanding", inr(a.outstanding_minor)],
          ["Collected in 30 days", inr(a.collected_30d_minor)],
          ...buckets,
        ],
      ];
    }
    case "checkout": {
      const { funnel: f } = await api<{
        funnel: {
          checkouts: number;
          dropped_off: number;
          contacted: number;
          verified_minor: number;
          open_minor: number;
        };
      }>("/v1/checkout-recovery");
      return [
        "Checkout funnel",
        [
          ["Sessions", String(f.checkouts)],
          ["Dropped off", String(f.dropped_off)],
          ["Contacted", String(f.contacted)],
          ["Open", inr(f.open_minor)],
          ["Verified", inr(f.verified_minor)],
        ],
      ];
    }
    case "health": {
      const { incidents } = await api<{
        incidents: { issuer: string; rail: string; status: string; started_at: string }[];
      }>("/v1/payment-health");
      return [
        "Issuer incidents",
        incidents.map((x) => [x.issuer + " · " + x.rail, x.status + " · " + ist(x.started_at)]),
      ];
    }
    case "retention": {
      const { subscriptions: s } = await api<{
        subscriptions: null | { total: number; involuntary: number; voluntary: number };
      }>("/v1/retention/overview");
      return [
        "Subscriber outcomes",
        s
          ? [
              ["Subscribers", String(s.total)],
              ["Involuntary churn", String(s.involuntary)],
              ["Voluntary churn", String(s.voluntary)],
            ]
          : [],
      ];
    }
    case "reconciliation": {
      const { items } = await api<{ items: { provider: string; created_at: string; reasons: string[] }[] }>(
        "/v1/finance/settlements/bank-review?limit=20&offset=0",
      );
      return [
        "Bank review",
        items.map((x) => [x.provider + " · " + ist(x.created_at), x.reasons.join(", "), "/settlements"]),
      ];
    }
    default: {
      const { items } = await api<{ items: QueueItem[] }>("/v1/recovery/queue");
      const kind = slug === "subscriptions" ? "at_risk_debit" : slug === "payments" ? "failed_debit" : "mandate";
      const list = items.filter((x) => x.kind === kind);
      if (tab === 6)
        return [
          "Current queue · exposure only",
          [
            ["Cases", String(list.length)],
            ["Amount", inr(list.reduce((sum, x) => sum + x.amount_minor, 0))],
            ["Policy blocked", String(list.filter((x) => x.state === "blocked").length)],
            ["Pending approval", String(list.filter((x) => x.state === "needs_approval").length)],
          ],
        ];
      return [
        kind.replaceAll("_", " ") + " · current queue",
        list.map((x) => [
          x.display_name ?? x.item_id,
          inr(x.amount_minor) + " · " + x.state.replaceAll("_", " "),
          "/recovery?q=" + encodeURIComponent(x.item_id),
        ]),
      ];
    }
  }
}
export async function Records({ slug, tab }: { slug: string; tab: number }) {
  let result: [string, Row[]];
  try {
    result = await records(slug, tab);
  } catch (e) {
    if (e instanceof ApiError)
      return (
        <Empty title={e.status === 403 ? "Additional business access required" : "This data is unavailable"} />
      );
    throw e;
  }
  const [title, rows] = result;
  return (
    <Card className="mt-5" title={title}>
      {rows.length ? (
        <ul className="divide-y">
          {rows.slice(0, 10).map(([k, v, url], i) => (
            <li key={i} className="flex flex-wrap justify-between gap-3 py-3 text-sm">
              {url ? (
                <Link prefetch={false} className="text-primary" href={url}>
                  {k} ↗
                </Link>
              ) : (
                <span>{k}</span>
              )}
              <strong className="font-medium tabular-nums">{v}</strong>
            </li>
          ))}
        </ul>
      ) : (
        <Empty title="No records returned" />
      )}
      {rows.length > 10 && (
        <p className="text-xs text-muted-foreground">Showing 10 of {rows.length} loaded records</p>
      )}
    </Card>
  );
}
