import Link from "next/link";
import { api } from "@/lib/api";
import { ist } from "@/lib/format";
import { Badge, Card, PageHeader } from "@/components/kit";
import { Button } from "@/components/ui/button";
import { AutoRefresh, ImportButton, RazorpayForm } from "./forms";

type Step = {
  key: string;
  title: string;
  status: "done" | "todo" | "running" | "failed" | "blocked";
  detail: string;
  started_at?: string;
  finished_at?: string;
  verified_at?: string;
  href?: string;
  optional?: boolean;
  models?: {
    model: string;
    title: string;
    ready: boolean;
    gaps: Record<string, { need: number; have: number }>;
  }[];
};
type Onboarding = { profile?:{website?:string;monthly_transactions?:number;use_case?:string}; business: string; steps: Step[]; complete: boolean };

const TONE: Record<Step["status"], "good" | "warn" | "bad" | "info" | "neutral"> = {
  done: "good",
  running: "info",
  todo: "warn",
  failed: "bad",
  blocked: "neutral",
};
const LABEL: Record<Step["status"], string> = {
  done: "Done",
  running: "Running",
  todo: "To do",
  failed: "Failed",
  blocked: "Waiting",
};

export default async function SetupPage() {
  const review = process.env.NIRANTAR_LOCAL_REVIEW === "1";
  const ob = await api<Onboarding>("/v1/onboarding");
  const by = Object.fromEntries(ob.steps.map((s) => [s.key, s])) as Record<string, Step>;
  const core = ob.steps.filter((s) => !s.optional);
  const done = core.filter((s) => s.status === "done").length;
  return (
    <>
      <PageHeader
        title={`Set up ${ob.business}`}
        subtitle={process.env.NIRANTAR_DEMO==="1"?"Sandbox · Synthetic records only. External connections are disabled.":"Review connection evidence and import status before enabling recovery."}
        right={
          <div className="text-sm text-muted-foreground">
            {done} of {core.length} essential steps done
          </div>
        }
      />
      {ob.profile&&Object.keys(ob.profile).length>0&&<section className="mb-5 rounded-lg border bg-card p-4 text-sm"><h2 className="font-semibold">Business profile · Provided during setup</h2>
      {ob.profile.website&&<p>Website · {ob.profile.website}</p>}
      {ob.profile.monthly_transactions!==undefined&&<p>Estimated monthly transactions · {ob.profile.monthly_transactions.toLocaleString("en-IN")}</p>}
      {ob.profile.use_case&&<p>Initial review · {ob.profile.use_case}</p>}
      <p>These details do not verify a connection or authorize any action.</p></section>}
      {by.history?.status === "running" && <AutoRefresh />}
      <div className="mb-6 h-2 overflow-hidden rounded-full bg-muted">
        <div
          className="h-full rounded-full bg-primary transition-all"
          style={{ width: `${(done / Math.max(1, core.length)) * 100}%` }}
        />
      </div>
      <div className="mb-6 flex flex-wrap gap-4 text-sm font-medium text-primary">
        <Link href="/services?start=1">Choose services</Link>
        <Link href="/reports">Audit history →</Link>
        <Link href="/connect/mcp">Connected tools</Link>
        <Link href="/setup/events">Event failures</Link>
        <Link href="/data">Import health</Link>
        <Link href="/plans">Subscription plans</Link>
      </div>
      <ol className="space-y-4">
        {ob.steps.map((s, i) => (
          <li key={s.key}>
            <Card>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <span
                    className={`mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full text-xs font-semibold ${
                      s.status === "done" ? "bg-success-soft text-success" : "bg-muted text-muted-foreground"
                    }`}
                  >
                    {s.status === "done" ? "✓" : i + 1}
                  </span>
                  <div>
                    <div className="font-medium">
                      {s.title}
                      {s.optional && (
                        <span className="ml-2 text-xs font-normal text-muted-foreground">optional</span>
                      )}
                    </div>
                    <div className="mt-0.5 text-sm text-muted-foreground">{s.detail}</div>
                    {s.verified_at && (
                      <div className="mt-0.5 text-xs text-muted-foreground">Verified {ist(s.verified_at)}</div>
                    )}
                  </div>
                </div>
                <Badge tone={TONE[s.status]}>{LABEL[s.status]}</Badge>
              </div>
              {s.key === "payments" && s.status !== "done" && (
                <div className="mt-4 max-w-md">
                  {review ? <p>External credentials are disabled in this workspace. Use the Recovery Lab for synthetic cases.</p> : process.env.NIRANTAR_DEMO === "1" ? (
                    <p>
                      Sample mode · Provider credentials disabled. Use the seeded business to inspect mock
                      payments.
                    </p>
                  ) : (
                    <RazorpayForm />
                  )}
                </div>
              )}
              {s.href && s.status !== "done" && s.status !== "blocked" && s.key !== "payments" && (
                <div className="mt-4">
                  <Button asChild size="sm">
                    <Link href={s.href}>{s.title}</Link>
                  </Button>
                </div>
              )}
              {!review && process.env.NIRANTAR_DEMO !== "1" &&
                s.key === "history" &&
                (s.status === "todo" || s.status === "failed") && (
                  <div className="mt-4">
                    <ImportButton label={s.status === "failed" ? "Try the import again" : "Import my history"} />
                  </div>
                )}
              {s.key === "history" && s.status === "running" && (
                <p className="mt-3 text-sm text-muted-foreground">
                  Importing… this page updates by itself. Started {ist(s.started_at)}.
                </p>
              )}
              {s.key === "readiness" && s.models && s.models.length > 0 && (
                <ul className="mt-4 grid gap-2 sm:grid-cols-2">
                  {s.models.map((m) => (
                    <li key={m.model} className="rounded-lg border border-border p-3 text-sm">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium">{m.title}</span>
                        <Badge tone={m.ready ? "good" : "neutral"}>
                          {m.ready ? "Ready" : "Needs more history"}
                        </Badge>
                      </div>
                      {!m.ready && (
                        <div className="mt-1 text-xs text-muted-foreground">
                          {Object.entries(m.gaps)
                            .map(([k, g]) => `${k.replaceAll("_", " ")}: ${g.have}/${g.need}`)
                            .join(" · ")}
                        </div>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </li>
        ))}
      </ol>
    </>
  );
}
