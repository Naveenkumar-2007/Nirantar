import Link from "next/link";
import { notFound } from "next/navigation";
import { getSession } from "@/lib/auth";
import { canUsePlatform } from "@/lib/platform-access";
import { BrandMark } from "@/components/brand";
import { WorkspaceRefresh } from "@/components/workspace-refresh";
const groups = [
  [
    "Business management",
    "Merchants & organizations",
    "/platform#tenants",
    "Pilot applications, service activations, usage and billing",
  ],
  [
    "Recovery operations",
    "Exceptions & approvals",
    "/platform#attention",
    "Workflow details and provider incidents",
  ],
  [
    "AI operations",
    "Model registry & training",
    "/models",
    "Platform-wide agent execution, gateway, voice, evaluations and costs",
  ],
  [
    "Infrastructure",
    "Provider events",
    "/platform#events",
    "Workers, workflow traces, storage and database diagnostics",
  ],
  [
    "Security",
    "Access boundaries",
    "/platform#access",
    "Access changes, security events, credential health and cross-business audits",
  ],
  ["Configuration", "", "", "Feature controls, provider configuration and platform policies"],
];
export async function requireOperator() {
  if (!canUsePlatform(await getSession())) notFound();
}
export async function Operator({ children }: { children: React.ReactNode }) {
  await requireOperator();
  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[265px_minmax(0,1fr)]">
      <aside className="bg-[#071934] p-6 text-white">
        <Link className="flex items-center gap-2 text-lg font-semibold" href="/platform">
          <BrandMark />
          Nirantar Admin
        </Link>
        <nav aria-label="Platform operations" className="mt-6 grid gap-4 text-sm sm:grid-cols-2 lg:grid-cols-1">
          {groups.map(([group, title, url, missing]) => (
            <div key={group}>
              <h2 className="mb-1 text-xs font-medium uppercase tracking-wider text-blue-200">{group}</h2>
              {url && (
                <Link className="block py-1 hover:underline" href={url}>
                  {title}
                </Link>
              )}
              {group === "Infrastructure" && <Link href="/platform#dead-letters">Dead-letter queue</Link>}
              <details className="mt-1 text-xs text-slate-300">
                <summary className="cursor-pointer">Unavailable</summary>
                <p className="mt-1">{missing}</p>
              </details>
            </div>
          ))}
        </nav>
      </aside>
      <main className="min-w-0 p-4 md:p-8">
        <div className="mb-6 flex flex-wrap items-center gap-4 border-b pb-4 text-sm">
          <strong>Restricted operations</strong>
          <WorkspaceRefresh />
          <Link className="ml-auto text-primary" href="/">
            Merchant workspace →
          </Link>
        </div>
        {children}
      </main>
    </div>
  );
}
