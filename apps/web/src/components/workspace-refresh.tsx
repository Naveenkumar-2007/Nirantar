"use client";
import { useEffect, useState, useTransition } from "react";
import { usePathname, useRouter } from "next/navigation";
import { RefreshCw } from "lucide-react";
export function WorkspaceRefresh() {
  const router = useRouter(),
    path = usePathname();
  const [auto, setAuto] = useState(false);
  const [pending, start] = useTransition();
  const enabled = ["/", "/services", "/reports", "/approvals", "/agents", "/platform", "/payment-health"].includes(path);
  useEffect(() => {
    if (!auto || pending || !enabled) return;
    const timer = setInterval(() => {
      if (document.visibilityState === "visible" && navigator.onLine && !document.querySelector('[role="dialog"]'))
        start(() => router.refresh());
    }, 60000);
    return () => clearInterval(timer);
  }, [auto, enabled, router, pending]);
  if (!enabled) return null;
  return (
    <div className="flex items-center gap-2">
      <button
        disabled={pending}
        className="p-2 hover:text-primary"
        title="Refresh records"
        aria-label="Refresh records"
        aria-busy={pending}
        onClick={() => start(() => router.refresh())}
      >
        <RefreshCw className={pending ? "size-4 motion-safe:animate-spin" : "size-4"} />
      </button>
      <label className="hidden items-center gap-1 text-xs text-muted-foreground lg:flex">
        <input type="checkbox" checked={auto} onChange={(e) => setAuto(e.target.checked)} />
        Refresh every minute
      </label>
    </div>
  );
}
