import Link from "next/link";
import { api, ApiError } from "@/lib/api";
import { inr, ist } from "@/lib/format";
import { Badge, Card, Empty, Mono, PageHeader, Table, Td, Tr } from "@/components/kit";

type Claim = {
  case_id: string;
  call_id: string;
  opened_at: string;
  debit_id: string | null;
  currency: string | null;
  amount_minor: number | null;
  payment_id: string | null;
  next_action: string;
  candidate_count: number;
};
const reasons: Record<string, string> = {
  review_debit_identity: "Check debit ownership",
  locate_payment: "Locate provider payment",
  review_multiple_payments: "Reconcile multiple payments",
  review_payment_mismatch: "Investigate payment mismatch",
  recheck_provider_capture: "Recheck capture with provider",
};

export default async function VoiceClaims({ searchParams }: { searchParams: Promise<{ offset?: string }> }) {
  const value = (await searchParams).offset;
  const offset = value && /^\d{1,8}$/.test(value) ? Number(value) : 0;
  const data = await api<{ items: Claim[]; next_offset: number | null }>(
    "/v1/finance/voice-payment-claims?limit=25&offset=" + offset,
  ).catch((error) => {
    if (error instanceof ApiError && error.status === 403) return null;
    throw error;
  });
  return (
    <>
      <PageHeader
        title="Reported payments"
        eyebrow="Finance review"
        subtitle="Outreach is paused for these voice cases. Check provider evidence before treating a claim as paid."
        right={
          <Link className="text-sm underline" href="/approvals">
            All approvals
          </Link>
        }
      />
      {!data ? (
        <Empty
          title="Finance approval access required"
          hint="Ask your business administrator for the appropriate role."
        />
      ) : data.items.length === 0 ? (
        <Empty title="No held claims on this page" hint="Only active holds on reported payments appear here." />
      ) : (
        <Card>
          <Table head={["Case · opened (IST)", "Debit", "Amount due", "Local candidates", "Next step", "Contact"]}>
            {data.items.map((c) => (
              <Tr key={c.case_id}>
                <Td>
                  <Mono>{c.case_id}</Mono>
                  <div className="text-xs text-muted-foreground">{ist(c.opened_at)}</div>
                </Td>
                <Td>
                  {c.debit_id ? (
                    <Link className="underline" href={"/debits/" + encodeURIComponent(c.debit_id)}>
                      {c.debit_id}
                    </Link>
                  ) : (
                    "Unknown"
                  )}
                </Td>
                <Td>{c.currency === "INR" && c.amount_minor !== null ? inr(c.amount_minor) : "Review"}</Td>
                <Td>
                  {c.candidate_count}
                  {c.payment_id && (
                    <div>
                      <Mono>{c.payment_id}</Mono>
                    </div>
                  )}
                </Td>
                <Td>{reasons[c.next_action] ?? "Manual review"}</Td>
                <Td>
                  <Badge tone="warn">On hold</Badge>
                </Td>
              </Tr>
            ))}
          </Table>
        </Card>
      )}
      <nav aria-label="Claim pages" className="mt-4 flex gap-4 text-sm underline">
        {offset > 0 && <Link href={"?offset=" + Math.max(0, offset - 25)}>Previous</Link>}
        {data && data.next_offset !== null && <Link href={"?offset=" + data.next_offset}>Next</Link>}
      </nav>
    </>
  );
}
