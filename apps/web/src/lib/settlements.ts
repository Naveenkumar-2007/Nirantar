import { inr } from "./format";

export type Entry = {
  entity_id: string;
  debit_id: string | null;
  type: string;
  currency: string;
  amount: number;
  settled: boolean;
  match: string;
  settlement_id: string | null;
};
export type Report = {
  provider: string;
  year: number;
  month: number;
  items: Entry[];
  totals_by_currency: Record<
    string,
    { credit_minor: number; debit_minor: number; net_minor: number; fee_minor: number; tax_minor: number }
  >;
  observed_at?: string;
};

export function period(value: unknown) {
  if (typeof value !== "string" || !/^[2-9]\d{3}-(0[1-9]|1[0-2])$/.test(value)) return null;
  const [year, month] = value.split("-").map(Number);
  return { year, month };
}
export function classify(row: Entry) {
  if (
    !(
      (row.type === "payment" && row.match === "matched") ||
      (row.type === "refund" && row.match === "refund_matched")
    )
  )
    return "Review";
  if (!row.settled) return "Pending";
  return row.settlement_id?.trim() ? "Matched" : "Review";
}
export function money(amount: number, currency: string) {
  if (!Number.isSafeInteger(amount)) return "Unavailable";
  return currency === "INR" ? inr(amount) : amount.toLocaleString("en-IN") + " " + currency + " minor units";
}
