import { api } from "@/lib/api";
import { ist } from "@/lib/format";
import { Card, PageHeader, Empty, Table, Tr, Td } from "@/components/kit";
import Link from "next/link";
type Failure = {
  event_id: string;
  consumer: string;
  event_type: string;
  attempts: number;
  created_at: string;
  replayed_at: string | null;
};
export default async function Events() {
  const { items } = await api<{ items: Failure[] }>("/v1/events/dead-letters");
  return (
    <>
      <PageHeader
        title="Event processing failures"
        eyebrow="Integrations"
        subtitle="Latest 200 consumer failures for this business. Replay time records a retry request. Successful delivery requires separate confirmation."
        right={
          <Link href="/settings" className="text-sm text-primary">
            Webhook configuration →
          </Link>
        }
      />
      <Card>
        {!items.length ? (
          <Empty title="No event failures returned" />
        ) : (
          <Table head={["Recorded", "Event", "Consumer", "Attempts", "Replayed", "Reference"]}>
            {items.map((x) => (
              <Tr key={x.event_id + x.consumer}>
                <Td>{ist(x.created_at)}</Td>
                <Td>{x.event_type}</Td>
                <Td>{x.consumer}</Td>
                <Td>{x.attempts}</Td>
                <Td>{ist(x.replayed_at)}</Td>
                <Td>{x.event_id}</Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
    </>
  );
}
