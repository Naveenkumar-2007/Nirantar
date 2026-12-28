"use client";

import { useState, useTransition } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import { CircleCheck, CircleSlash, Eye, Loader2, Rocket, ShieldCheck, TriangleAlert } from "lucide-react";
import { Badge, Card, Table, Td, Tr } from "@/components/kit";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

import { ist } from "@/lib/format";
import { cn } from "@/lib/utils";
import { launchBatch, planBatch, type Plan } from "./actions";

export type QueueItem = {
  item_id: string;
  kind: "failed_debit" | "at_risk_debit" | "mandate";
  subject_id: string;
  customer_id: string;
  display_name: string | null;
  language: string | null;
  amount_minor: number;
  due: string | null;
  reason: string | null;
  attempts?: number;
  contacts?: number;
  last_contact_at?: string | null;
  probability: number | null;
  probability_source: string | null;
  expected_minor: number | null;
  state: string;
  why: string;
  case_id?: string | null;
  action: string | null;
};

const KIND: Record<string, string> = { failed_debit: "Declined", at_risk_debit: "At risk", mandate: "Mandate" };
const ACTION: Record<string, string> = {
  payment_link_whatsapp: "Payment link on WhatsApp",
  predebit_notice: "Pre-debit notice now",
  mandate_repair: "Mandate repair request",
};
const STATE: Record<string, { label: string; tone: "good" | "bad" | "warn" | "info" | "neutral" }> = {
  provider_hold: { label: "Provider retry hold", tone: "warn" },
  stalled: { label: "stalled", tone: "warn" },
  promise_broken: { label: "promise broken", tone: "bad" },
  promised: { label: "promised", tone: "info" },
  blocked: { label: "blocked by policy", tone: "bad" },
  needs_approval: { label: "needs approval", tone: "warn" },
  agent_working: { label: "agent working", tone: "info" },
  in_batch: { label: "in a batch", tone: "neutral" },
  at_risk: { label: "likely to fail", tone: "warn" },
  mandate_problem: { label: "mandate problem", tone: "bad" },
};
const rupees = (minor: number) => `₹${(minor / 100).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;

export function Workbench({
  items,
  initialKind = "all",
  initialQuery = "",
}: {
  items: QueueItem[];
  initialKind?: string;
  initialQuery?: string;
}) {
  const router = useRouter();
  const [tab, setTab] = useState(initialKind);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const [plan, setPlan] = useState<Plan | null>(null);
  const [name, setName] = useState(
    () => `Recovery ${new Date().toLocaleDateString("en-IN", { day: "numeric", month: "short" })}`,
  );
  const [holdout, setHoldout] = useState(20);
  const [windowDays, setWindowDays] = useState(7);
  const [previewing, startPreview] = useTransition();
  const [launching, startLaunch] = useTransition();

  const [query, setQuery] = useState(initialQuery);
  const [status, filter] = useState("");
  const [amount, setAmount] = useState("");
  const [date, setDate] = useState("");
  const [page, go] = useState(0);
  const [detail, inspect] = useState<QueueItem | null>(null);
  const reset = () => {
    go(0);
    setPicked(new Set());
  };
  const filtered = items.filter(
    (x) =>
      (tab === "all" || x.kind === tab) &&
      (!status || x.state === status) &&
      (!amount || x.amount_minor >= Math.round(Number(amount) * 100)) &&
      (!date || x.due?.slice(0, 10) === date) &&
      [x.display_name, x.case_id, x.subject_id, x.customer_id, x.reason, x.item_id, x.state].some((v) =>
        v?.toLowerCase().includes(query.trim().toLowerCase()),
      ),
  );
  const pages = Math.max(1, Math.ceil(filtered.length / 20));
  const current = Math.min(page, pages - 1);
  const shown = filtered.slice(current * 20, current * 20 + 20);
  const actionable = shown.filter((x) => x.action);
  const sel = items.filter((x) => picked.has(x.item_id));
  const selAmount = sel.reduce((s, x) => s + x.amount_minor, 0);

  const toggle = (id: string) =>
    setPicked((p) => {
      const n = new Set(p);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  const pickWhere = (f: (x: QueueItem) => boolean) =>
    setPicked(new Set(actionable.filter(f).map((x) => x.item_id)));

  const preview = () =>
    startPreview(async () => {
      const r = await planBatch([...picked]);
      if (!r.ok) {
        toast.error(r.message);
        return;
      }
      if (
        r.data.items.length !== picked.size ||
        new Set(r.data.items.map((x) => x.item_id)).size !== picked.size ||
        r.data.items.some((x) => !picked.has(x.item_id))
      ) {
        toast.error("The queue changed. Refresh and preview again.");
        return;
      }
      setPlan(r.data);
    });
  const launch = () =>
    startLaunch(async () => {
      const r = await launchBatch({
        itemIds: plan?.items.map((item) => item.item_id) ?? [],
        name,
        holdoutPct: holdout,
        windowDays,
      });
      if (!r.ok) {
        toast.error(r.message);
        return;
      }
      toast.success("Batch submitted — check the batch for execution status");
      router.push(`/recovery/batches/${r.data.batch_id}`);
    });

  const counts = { all: items.length, failed_debit: 0, at_risk_debit: 0, mandate: 0 } as Record<string, number>;
  items.forEach((x) => {
    counts[x.kind] += 1;
  });

  return (
    <Card
      title="Recovery queue"
      description="Sorted by expected recoverable rupees. Select items and preview — nothing is sent until you launch."
      action={
        <div className="flex flex-wrap gap-2 max-sm:flex-col">
          <Button
            variant="outline"
            size="sm"
            onClick={() => pickWhere((x) => ["stalled", "promise_broken"].includes(x.state))}
          >
            Select stalled
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setPicked(new Set())} disabled={picked.size === 0}>
            Clear
          </Button>
        </div>
      }
    >
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <Input
          type="search"
          className="max-w-sm"
          aria-label="Search loaded recovery queue"
          placeholder="Customer, case ID or failure reason"
          disabled={previewing || launching}
          value={query}
          onChange={(e) => {
            setQuery(e.target.value);
            reset();
          }}
        />
        <select
          aria-label="Case status"
          className="rounded-md border bg-card p-2 text-sm"
          value={status}
          onChange={(e) => {
            filter(e.target.value);
            reset();
          }}
        >
          <option value="">All statuses</option>
          {Array.from(new Set(items.map((x) => x.state))).map((x) => (
            <option key={x} value={x}>
              {STATE[x]?.label ?? x}
            </option>
          ))}
        </select>
        <Input
          className="max-w-40"
          type="number"
          min="0"
          step="0.01"
          placeholder="Minimum ₹"
          aria-label="Minimum rupees"
          value={amount}
          onChange={(e) => {
            setAmount(e.target.value);
            reset();
          }}
        />
        <label className="flex items-center gap-2 text-sm">
          Due
          <Input
            type="date"
            value={date}
            onChange={(e) => {
              setDate(e.target.value);
              reset();
            }}
          />
        </label>
        <span className="text-xs text-muted-foreground" role="status">
          {filtered.length} of {items.length} loaded items. Filtering clears selection.
        </span>
      </div>
      <div role="group" aria-label="Filter cases" className="mb-3 flex flex-wrap gap-2">
        {(["all", "failed_debit", "at_risk_debit", "mandate"] as const).map((k) => (
          <button
            type="button"
            key={k}
            aria-pressed={tab === k}
            className="rounded-md border px-3 py-2 text-sm font-medium text-foreground aria-pressed:bg-primary aria-pressed:text-primary-foreground"
            onClick={() => {
              setTab(k);
              reset();
            }}
          >
            {k === "all" ? "All" : KIND[k]} <span className="tabular-nums">{counts[k]}</span>
          </button>
        ))}
      </div>
      {!shown.length && (
        <p role="status" className="p-4 text-sm">
          No cases match your filters.
        </p>
      )}
      <div className="space-y-2 md:hidden">
        {shown.map((x) => (
          <div key={x.item_id} className="flex items-center gap-3 rounded-lg border p-3 text-sm">
            <input
              aria-label={"Select " + x.item_id}
              type="checkbox"
              disabled={!x.action}
              checked={picked.has(x.item_id)}
              onChange={() => toggle(x.item_id)}
            />
            <button className="flex-1 text-left" onClick={() => inspect(x)}>
              <strong>
                {x.display_name ?? "Customer"} · {rupees(x.amount_minor)}
              </strong>
              <br />
              {KIND[x.kind]} · {STATE[x.state]?.label ?? x.state}
              <br />
              {x.why}
            </button>
          </div>
        ))}
      </div>
      <div className="hidden md:block">
        <Table
          head={["", "Customer / issue", "Amount", "Expected", "State", "Why", "Next action", "Last contact"]}
        >
          {shown.map((x) => (
            <Tr
              key={x.item_id}
              className="cursor-pointer"
              onClick={(e) => {
                if (!(e.target as Element).closest("input,button,a")) inspect(x);
              }}
              data-state={picked.has(x.item_id) ? "selected" : undefined}
            >
              <Td>
                <input
                  type="checkbox"
                  aria-label={`select ${x.display_name ?? x.item_id}`}
                  disabled={!x.action}
                  checked={picked.has(x.item_id)}
                  onChange={() => toggle(x.item_id)}
                  className="size-4 accent-[var(--primary)]"
                />
              </Td>
              <Td>
                <button onClick={() => inspect(x)} className="font-medium text-primary hover:underline">
                  {x.display_name ?? "Customer"} ↗
                </button>
                <div className="text-xs text-muted-foreground">
                  {KIND[x.kind]}
                  {x.due ? ` · due ${x.due}` : ""}
                  {x.reason ? ` · ${x.reason}` : ""}
                </div>
              </Td>
              <Td className="tabular-nums">{rupees(x.amount_minor)}</Td>
              <Td className="tabular-nums">
                {x.expected_minor === null ? (
                  <span className="text-muted-foreground">—</span>
                ) : (
                  rupees(x.expected_minor)
                )}
                {x.probability !== null && (
                  <div className="text-xs text-muted-foreground" title={x.probability_source ?? ""}>
                    {Math.round(x.probability * 100)}% · {x.probability_source}
                  </div>
                )}
              </Td>
              <Td>
                <Badge tone={STATE[x.state]?.tone ?? "neutral"}>{STATE[x.state]?.label ?? x.state}</Badge>
              </Td>
              <Td wrap className="text-sm text-muted-foreground">
                {x.why}
              </Td>
              <Td className="text-sm">
                {x.action ? (ACTION[x.action] ?? x.action) : <span className="text-muted-foreground">watch</span>}
              </Td>
              <Td>{ist(x.last_contact_at)}</Td>
            </Tr>
          ))}
        </Table>
      </div>
      {pages > 1 && (
        <div className="mt-4 flex items-center gap-3 text-sm">
          <Button
            variant="outline"
            disabled={!current}
            onClick={() => {
              go(current - 1);
              setPicked(new Set());
            }}
          >
            Previous
          </Button>
          {current + 1} / {pages}
          <Button
            variant="outline"
            disabled={current >= pages - 1}
            onClick={() => {
              go(current + 1);
              setPicked(new Set());
            }}
          >
            Next
          </Button>
          Changing page clears selection.
        </div>
      )}
      <Dialog
        open={!!detail}
        onOpenChange={(v) => {
          if (!v) inspect(null);
        }}
      >
        {detail && (
          <DialogContent className="max-h-[90vh] overflow-auto">
            <DialogHeader>
              <DialogTitle>
                {detail.display_name ?? "Customer"} · {rupees(detail.amount_minor)}
              </DialogTitle>
              <DialogDescription>
                {KIND[detail.kind]} · {detail.reason ?? "Reason unavailable"} ·{" "}
                {STATE[detail.state]?.label ?? detail.state}
              </DialogDescription>
            </DialogHeader>
            <div className="rounded-lg bg-muted p-4 text-sm">
              <strong>{detail.action ? (ACTION[detail.action] ?? detail.action) : "Monitor only"}</strong>
              <p>{detail.why}</p>
              <p>
                Decision source ·{" "}
                {detail.probability_source ?? "No prediction available. Review payment evidence manually."}
              </p>
              {detail.probability_source?.startsWith("M1 ") && (
                <p>
                  Failure risk only. No individual uncertainty interval supplied. This score cannot authorize
                  contact.
                </p>
              )}
            </div>
            <p className="text-sm">
              {detail.action
                ? "Preview the batch for current permission checks. This recommendation does not authorize execution."
                : "No batch action proposed."}
            </p>
            <p className="text-sm">
              Due {detail.due ?? "—"} · Attempts {detail.attempts ?? "—"} · Contacts {detail.contacts ?? "—"} ·
              Last contact {ist(detail.last_contact_at)}
            </p>
            <div className="grid gap-3 text-sm text-primary">
              {detail.kind !== "mandate" && (
                <Link href={"/debits/" + encodeURIComponent(detail.subject_id)}>
                  Payment evidence and event timeline →
                </Link>
              )}
              <Link href={"/customers/" + encodeURIComponent(detail.customer_id)}>Customer history →</Link>
              <Link href={"/conversations?c=" + encodeURIComponent(detail.customer_id)}>
                Conversation history →
              </Link>
              <Link href="/compliance">Permission decisions →</Link>
            </div>
          </DialogContent>
        )}
      </Dialog>

      <div
        className={cn(
          "sticky bottom-3 z-10 mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-card/95 px-4 py-3 shadow-card backdrop-blur",
          picked.size === 0 && "hidden",
        )}
      >
        <div className="text-sm">
          <b className="tabular-nums">{picked.size}</b> selected ·{" "}
          <span className="tabular-nums">{rupees(selAmount)}</span> at stake
        </div>
        <Button onClick={preview} disabled={previewing}>
          {previewing ? <Loader2 className="animate-spin" /> : <Eye />}Preview batch
        </Button>
      </div>

      <Dialog
        open={plan !== null}
        onOpenChange={(o) => {
          if (!o) setPlan(null);
        }}
      >
        <DialogContent className="max-h-[90vh] overflow-y-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>Preview: {plan?.items.length} customers</DialogTitle>
            <DialogDescription>
              Exactly what each customer would receive, and what the Compliance Guardian decides right now. Policy
              is checked again at send time.
            </DialogDescription>
          </DialogHeader>
          {plan && (
            <>
              <div className="grid grid-cols-3 gap-3 text-sm">
                <Summary
                  icon={<CircleCheck className="text-success" />}
                  label="will be sent"
                  n={plan.counts.ALLOW ?? 0}
                />
                <Summary
                  icon={<ShieldCheck className="text-warning" />}
                  label="need a person's approval"
                  n={plan.counts.REQUIRE_APPROVAL ?? 0}
                />
                <Summary
                  icon={<CircleSlash className="text-danger" />}
                  label="refused by policy"
                  n={(plan.counts.DENY ?? 0) + (plan.counts.other ?? 0)}
                />
              </div>
              <ul className="divide-y divide-border rounded-lg border border-border">
                {plan.items.map((p) => (
                  <li key={p.item_id} className="p-3">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                      <span className="font-medium">
                        {p.display_name ?? "Customer"} · {rupees(p.amount_minor)}
                      </span>
                      <Badge tone={p.decision === "ALLOW" ? "good" : p.decision === "DENY" ? "bad" : "warn"}>
                        {p.decision.toLowerCase().replaceAll("_", " ")}
                      </Badge>
                    </div>
                    {p.message && (
                      <p className="mt-2 whitespace-pre-wrap rounded-md bg-muted/60 p-2 text-sm">
                        {p.message.replace("{link}", "‹secure payment link›")}
                      </p>
                    )}
                    {!p.message && (
                      <p className="mt-1 text-xs text-muted-foreground">{ACTION[p.action]} · approved template</p>
                    )}
                    {p.checks
                      .flatMap((c) => c.messages)
                      .map((m, i) => (
                        <p key={i} className="mt-1 flex items-start gap-1 text-xs text-muted-foreground">
                          <TriangleAlert className="mt-0.5 size-3 shrink-0" />
                          {m}
                        </p>
                      ))}
                  </li>
                ))}
              </ul>
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="space-y-1 sm:col-span-3">
                  <Label htmlFor="bn">Batch name</Label>
                  <Input id="bn" value={name} maxLength={120} onChange={(e) => setName(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <Label htmlFor="ho">Holdout (%)</Label>
                  <Input
                    id="ho"
                    type="number"
                    min={0}
                    max={50}
                    value={holdout}
                    onChange={(e) => setHoldout(Number(e.target.value))}
                  />
                  <p className="text-xs text-muted-foreground">
                    Randomly left alone, to prove what the batch added.
                  </p>
                </div>
                <div className="space-y-1">
                  <Label htmlFor="wd">Measure for (days)</Label>
                  <Input
                    id="wd"
                    type="number"
                    min={1}
                    max={30}
                    value={windowDays}
                    onChange={(e) => setWindowDays(Number(e.target.value))}
                  />
                </div>
              </div>
              <DialogFooter>
                <Button variant="outline" onClick={() => setPlan(null)}>
                  Cancel
                </Button>
                <Button
                  onClick={launch}
                  disabled={
                    launching ||
                    !name.trim() ||
                    !Number.isInteger(windowDays) ||
                    windowDays < 1 ||
                    windowDays > 30 ||
                    !Number.isInteger(holdout) ||
                    holdout < 0 ||
                    holdout > 50 ||
                    (plan.counts.ALLOW ?? 0) + (plan.counts.REQUIRE_APPROVAL ?? 0) === 0
                  }
                >
                  {launching ? <Loader2 className="animate-spin" /> : <Rocket />}Launch batch
                </Button>
              </DialogFooter>
            </>
          )}
        </DialogContent>
      </Dialog>
    </Card>
  );
}

function Summary({ icon, label, n }: { icon: React.ReactNode; label: string; n: number }) {
  return (
    <div className="flex items-center gap-2 rounded-lg border border-border p-3 [&>svg]:size-5">
      {icon}
      <div>
        <div className="text-lg font-semibold tabular-nums">{n}</div>
        <div className="text-xs text-muted-foreground">{label}</div>
      </div>
    </div>
  );
}
