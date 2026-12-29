import { Bell } from "lucide-react";
import { WorkspaceRefresh } from "@/components/workspace-refresh";
import Link from "next/link";
import { cookies } from "next/headers";
import { api } from "@/lib/api";
import { getSession } from "@/lib/auth";
import { canUsePlatform } from "@/lib/platform-access";
import { switchBusiness } from "@/lib/business-actions";
import { AppSidebar } from "@/components/app-sidebar";
import { CommandMenu } from "@/components/command-menu";
import { Separator } from "@/components/ui/separator";
import { SidebarInset, SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar";

type Me = { businesses: { tenant_id: string; name: string; roles: string[] }[] };

export default async function ConsoleLayout({ children }: { children: React.ReactNode }) {
  const session = await getSession();
  const me = session ? await api<Me>("/v1/me") : null;
  const businesses = me?.businesses ?? [];
  const current =
    businesses.find((b) => b.tenant_id === session?.tenant) ??
    (businesses.length === 1 ? businesses[0] : undefined);
  const open = (await cookies()).get("sidebar_state")?.value !== "false";
  const demo = process.env.NIRANTAR_DEMO === "1";
  const automation = await api<{ paused: boolean; reason: string }>("/v1/automation").catch(() => null);
  return (
    <SidebarProvider defaultOpen={open}>
      <AppSidebar
        user={session ? { name: session.name, email: session.email } : null}
        businesses={businesses}
        current={current}
        switchAction={switchBusiness}
        demo={demo}
        platform={canUsePlatform(session)}
      />
      <SidebarInset className="min-w-0">
        <header className="sticky top-0 z-10 flex h-14 shrink-0 items-center gap-2 rounded-t-xl border-b border-border bg-background/80 px-4 backdrop-blur supports-[backdrop-filter]:bg-background/60">
          <SidebarTrigger className="-ml-1" />
          <Separator orientation="vertical" className="mr-1 data-[orientation=vertical]:h-4" />
          <span className="truncate text-sm text-muted-foreground">{current?.name ?? "Nirantar"}</span>
          <Link href="/approvals" className="ml-auto p-2 hover:text-primary" aria-label="Review pending decisions">
            <Bell size={17} />
          </Link>
          <WorkspaceRefresh />
          <CommandMenu platform={canUsePlatform(session)} />
          {demo && (
            <span
              className="inline-flex max-sm:max-w-40 items-center gap-1.5 rounded-full border border-border px-2.5 py-0.5 text-xs text-muted-foreground"
              title="Synthetic business. Mock payments; no WhatsApp message or call is ever sent. Resets on restart."
            >
              <span aria-hidden className="size-1.5 rounded-full bg-amber-500" />
              Demo · synthetic data · nothing is sent
            </span>
          )}
        </header>
        {process.env.NIRANTAR_LOCAL_REVIEW === "1" && (
          <div className="bg-[#f3e7cb] px-5 py-3 text-sm text-[#382810]">
            {process.env.NIRANTAR_AWS_PILOT === "1" ? "AWS private pilot" : "Local workspace"} · Test data only · Business setup is saved. Provider connections, financial actions and outreach are disabled.
          </div>
        )}
        {automation?.paused && (
          <div
            role="alert"
            className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-border bg-danger-soft px-4 py-2 text-sm text-danger md:px-8"
          >
            <strong>Automation is paused.</strong>
            <span>
              No agent or batch will contact customers or charge anyone
              {automation.reason ? ` — ${automation.reason}` : ""}.
            </span>
            <Link href="/settings" className="underline underline-offset-2">
              Resume in Settings
            </Link>
          </div>
        )}
        <div className="min-w-0 flex-1 px-4 py-6 md:px-8">{children}</div>
      </SidebarInset>
    </SidebarProvider>
  );
}
