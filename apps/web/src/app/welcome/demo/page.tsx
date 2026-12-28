import { Sandbox } from "@/components/public/sandbox";
export default async function Demo({ searchParams }: { searchParams: Promise<{ scenario?: string }> }) {
  const id = Number((await searchParams).scenario);
  return <Sandbox initial={Number.isInteger(id) && id >= 0 && id < 8 ? id : 0} />;
}
