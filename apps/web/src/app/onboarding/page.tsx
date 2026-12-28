import Link from "next/link";
import { redirect } from "next/navigation";
import { api } from "@/lib/api";
import { BusinessForm } from "./form";

type Me = {
  sub: string;
  email: string | null;
  name: string | null;
  businesses: { tenant_id: string; name: string }[];
};

export default async function OnboardingPage({ searchParams }: { searchParams: Promise<{ new?: string }> }) {
  const me = await api<Me>("/v1/me");
  if (me.businesses.length > 0 && (await searchParams).new !== "1") redirect("/");
  return (
    <main className="businessSetup">
      <aside><Link href="/welcome">nirantar.</Link><h2>Start with a read-only review.</h2>
      <ol aria-label="Workspace setup"><li aria-current="step">Business and recovery goals</li><li>Select services</li><li>Connect a payment source</li><li>Review permissions and confirm</li></ol>
      <p>Only the first step creates your workspace. You can return to Setup to connect a source later.</p></aside>
      <div className="setupFields">
        <div className="mb-6">
          <div className="text-sm text-muted-foreground">
            {me.name ? `Welcome, ${me.name.split(" ")[0]}` : "Welcome"}
          </div>
          <h1 className="mt-1 text-2xl font-semibold tracking-tight">Set up your business</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            {process.env.NIRANTAR_DEMO === "1"
              ? "Sandbox · New workspaces are empty. Live payment connections are disabled."
              : "Register your workspace, select workflows and review provider permissions."}
          </p>
        </div>
        <div className="rounded-xl border border-border bg-card p-6 shadow-sm">
          {me.email && <p className="mb-4 text-sm">Work email · {me.email}</p>}
          <BusinessForm />
        </div>
      </div>
    </main>
  );
}
