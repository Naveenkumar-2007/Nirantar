"use server";

import { api } from "@/lib/api";
import { switchBusiness } from "@/lib/business-actions";

export type CreateResult = { ok: boolean; message: string };

const SEGMENTS = ["subscription", "saas", "edtech", "media", "fitness", "commerce", "b2b", "other"];

/** Create the person's business; the API makes them its owner. */
export async function createBusiness(_: CreateResult | null, formData: FormData): Promise<CreateResult> {
  const name = String(formData.get("name") ?? "").trim();
  const segment = String(formData.get("segment") ?? "subscription");
  if (name.length < 2 || name.length > 80) return { ok: false, message: "Business name must be 2–80 characters" };
  if (!SEGMENTS.includes(segment)) return { ok: false, message: "Choose what kind of business this is" };
  const website=String(formData.get("website")??"").trim()
  const volume=String(formData.get("monthly_transactions")??"").trim()
  const useCase=String(formData.get("use_case")??"")
  if(website){
    try{
      const url=new URL(website)
      if(!["https:","http:"].includes(url.protocol)||url.username||url.password||url.search||url.hash||url.pathname!=="/")throw Error()
    }catch{return {ok:false,message:"Use a homepage such as https://company.in without paths or sign-in details."}}
  }
  if(volume&&(!/^\d+$/.test(volume)||Number(volume)>1_000_000_000))return {ok:false,message:"Use a whole monthly transaction count between 0 and 1,000,000,000."}
  const profile={website:website||undefined,monthly_transactions:volume?Number(volume):undefined,use_case:useCase||undefined}
  let tenant: string;
  try {
    tenant = (await api<{ tenant_id: string }>("/v1/businesses", { method: "POST", body: { name, segment, ...profile } })).tenant_id;
  } catch (e) {
    return { ok: false, message: e instanceof Error ? e.message : "failed" };
  }
  const fd = new FormData();
  fd.set("tenant_id", tenant);
  fd.set("return_to", "/services?start=1");
  await switchBusiness(fd);              // act in the new business and continue with its setup
  return { ok: true, message: "created" };
}
