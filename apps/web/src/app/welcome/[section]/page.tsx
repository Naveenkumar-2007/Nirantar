import { Example, Pricing } from "@/components/public/examples";
import Link from "next/link";
import { notFound } from "next/navigation";
import { catalog } from "@/lib/catalog";
import { Actions, Catalog, Industries, Connections } from "@/components/public/parts";
import { Preview } from "@/components/public/story";
import { Code } from "@/components/public/code";
const pages = {
  product: ["Recovery services", "Start with the problem your team sees most often."],
  solutions: ["Solutions by industry", "Explore a payment workflow for your business."],
  integrations: [
    "Connect your systems",
    "Availability depends on your business configuration. Sign in to verify individual connections.",
  ],
  pricing: [
    "Plan a recovery pilot",
    "Commercial pricing pending. Start with a historical audit. Agree on scope, volume and approval requirements before enabling outreach. Communication, telephony and provider fees may apply separately.",
  ],
  contact: [
    "Request a recovery audit",
    "Sign in to run a read-only report for your business. Connect your provider and import authorized history first. For an assisted audit, request access through your onboarding representative.",
  ],
  docs: ["Developer quickstart", "Start with a read-only request. Keep credentials on your server."],
  api: [
    "API reference",
    "Examples use placeholders and sample responses. Endpoint access depends on deployment and role.",
  ],
  security: [
    "Merchant controls",
    "Check permission, amounts, channel limits and opt-outs before execution. Inspect approval decisions and audit records. Pause business automation in Settings.",
  ],
  about: [
    "About Nirantar",
    "Recover missed payments. Protect recurring revenue. Nirantar works alongside your payment infrastructure to help your team investigate, review and verify recovery.",
  ],
  privacy: [
    "Privacy",
    "Final privacy policy pending. Use fictional records in the demo. For access, correction or deletion of business records, contact your business administrator or pilot representative.",
  ],
  terms: [
    "Terms",
    "Final terms pending. Pilot access, processing responsibilities and charges are subject to your agreement. Examples are illustrative and recovery outcomes vary.",
  ],
  workforce: ["Recovery workflows", "Trace decisions from a failed payment to the evidence behind a capture."],
  intelligence: [
    "Revenue intelligence",
    "Compare observed captures with a holdout before drawing conclusions about incremental recovery.",
  ],
};
export function generateStaticParams() {
  return [...Object.keys(pages), ...catalog.map((s) => s.slug)].map((section) => ({ section }));
}
export default async function Section({ params }: { params: Promise<{ section: string }> }) {
  const { section } = await params;
  const s = catalog.find((s) => s.slug === section);
  if (s)
    return (
      <main className="wrap">
        <section className="split">
          <div>
            <small>Products · {s.audience}</small>
            <h1>{s.name}</h1>
            <p className="lead">{s.benefit}</p>
            <Actions scenario={s.scenario} />
            <Link prefetch={false} className="link" href={"/services/" + s.slug}>
              Manage in workspace →
            </Link>
          </div>
          <div className="panel">
            <div className="serviceImage detailArt" style={{backgroundImage:"url(/welcome/v9/work"+catalog.indexOf(s)+".webp)"}}/><small>Example workflow · Sample data</small>
            <h3>{s.issue}</h3>
            {[s.check, s.action, "Measure · " + s.metric].map((x, i) => (
              <div className="line" key={x}>
                0{i + 1} · {x}
              </div>
            ))}
          </div>
        </section>
        <Example slug={s.slug} />
        <section className="pillars">
          <div>
            <h3>Required data</h3>
            {s.needs}
          </div>
          <div>
            <h3>Merchant review</h3>
            {s.action}. Check permissions and evidence in the workspace.
          </div>
          <div>
            <h3>Operating scope</h3>Observe {s.metric.toLowerCase()}.{" "}
            {s.href === "/recovery"
              ? "Preview eligible batches before launch."
              : "Use the dedicated review workspace."}{" "}
            Independent automatic activation is unavailable.
          </div>
        </section>
        <section>
          <small>Workspace preview</small>
          <Preview
            initial={s.slug === "reconciliation" ? 5 : s.slug === "health" ? 0 : s.slug === "retention" ? 2 : 1}
          />
        </section>
      </main>
    );
  if (!Object.hasOwn(pages, section)) notFound();
  const [title, body] = pages[section as keyof typeof pages];
  return (
    <main className="wrap">
      <section>
        <small>Nirantar</small>
        <h1>{title}</h1>
        <p className="lead">{body}</p>
        {section === "contact" ? (
          <div className="buttons">
            <Link prefetch={false} className="cta" href="/reports">
              Open recovery audit
            </Link>
            <Link prefetch={false} className="link" href="/setup">
              Connect payment history
            </Link>
          </div>
        ) : (
          <Actions />
        )}
      </section>
      <section>
        {section === "pricing" ? (
          <Pricing />
        ) : section === "contact" ? (
          <>
            <small>Read-only analysis</small>
            <h2>What your audit covers</h2>
            <div className="pillars">
              <div>
                <h3>01 · Connect</h3>Use a business account with provider access. Never share credentials by email.
              </div>
              <div>
                <h3>02 · Import</h3>Authorize the historical import in Integrations. Check its status before
                interpreting an empty report.
              </div>
              <div>
                <h3>03 · Review</h3>Choose a reporting period and inspect each failure category. Opening the report
                sends no messages.
              </div>
            </div>
          </>
        ) : section === "solutions" ? (
          <Industries />
        ) : section === "integrations" ? (
          <>
            <Connections />
            <Link prefetch={false} className="cta mt-6" href="/setup">
              Check connections
            </Link>
          </>
        ) : ["api", "docs"].includes(section) ? (
          <Docs />
        ) : section === "security" ? (
          <Link prefetch={false} className="link" href="/welcome#journey">
            Inspect a sample decision
          </Link>
        ) : (
          <Catalog />
        )}
      </section>
    </main>
  );
}
function Docs() {
  return (
    <>
      <h2>Authentication</h2>
      <p>
        Use a scoped bearer token issued for your business. With a user token, select a business using the
        X-Nirantar-Tenant header. Store tokens in server environment variables. Never embed keys in frontend code.
      </p>
      <h3>GET /v1/recovery/queue · Authenticated</h3>
      <Code value={'curl -H "Authorization: Bearer $TOKEN" "$API_URL/v1/recovery/queue"'} />
      <p>Sample response excerpt for an empty queue</p>
      <Code value={'{ "items": [], "totals": {} }'} />
      <h3>GET /v1/recovery/failure-report · Audit read</h3>
      <p>Set days from 1 to 365. Amounts are in paise. A null rate means no mature failures.</p>
      <Code value={'curl -H "Authorization: Bearer $TOKEN" "$API_URL/v1/recovery/failure-report?days=30"'} />
      <h3 id="events">POST /webhooks/razorpay/{"{tenant_id}"}</h3>
      <p>
        Connect Razorpay in Setup. Open Settings to find your webhook URL. Register the tenant-specific endpoint
        with your provider and configure the matching signing secret. Preserve the original request body. Check
        processing failures before resending any event.
      </p>
      <h3>Handle errors</h3>
      <p>
        401 — Refresh the session. 403 — Check permissions. 409 — Verify business selection and current state. 422
        — Correct the request fields before retrying.
      </p>
      <div className="buttons">
        <Link prefetch={false} className="link" href="/setup">
          Integration setup
        </Link>
        <Link prefetch={false} className="link" href="/setup/events">
          Event failures
        </Link>
        <Link prefetch={false} className="link" href="/connect/mcp">
          Review MCP grants
        </Link>
      </div>
    </>
  );
}
