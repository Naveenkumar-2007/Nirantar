"use server";

import { revalidatePath } from "next/cache";
import { api } from "@/lib/api";
import type { FormResult } from "@/lib/billing-actions";

/** The kill switch. The API requires agents:operate and records a new settings version plus an audit entry. */
export async function setAutomation(_: FormResult | null, f: FormData): Promise<FormResult> {
  if(!["0","1"].includes(String(f.get("pause"))))return {ok:false,message:"Choose pause or resume."};
  const pause = f.get("pause") === "1";
  const reason = String(f.get("reason") ?? "").trim();
  if (reason.length < 3) return { ok: false, message: "say why (at least a few words) — it is recorded" };
  try {
    await api(pause ? "/v1/automation/pause" : "/v1/automation/resume", { method: "POST", body: { reason } });
    revalidatePath("/", "layout");
    return { ok: true, message: pause ? "Automation paused" : "Automation resumed" };
  } catch (e) {
    return { ok: false, message: e instanceof Error ? e.message : "failed" };
  }
}
