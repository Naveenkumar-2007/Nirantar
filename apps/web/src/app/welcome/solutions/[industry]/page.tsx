import { industries, catalog, product } from "@/lib/catalog";
import { notFound } from "next/navigation";
import Link from "next/link";
import { Actions } from "@/components/public/parts";
import { Preview } from "@/components/public/story";
export function generateStaticParams() {
  return industries.map(([industry]) => ({ industry }));
}
export default async function Industry({ params }: { params: Promise<{ industry: string }> }) {
  const { industry } = await params;
  const row = industries.find(([slug]) => slug === industry);
  if (!row) notFound();
  const [, title, issue, flow, i] = row,
    s = catalog[i];
  return (
    <main className="wrap">
      <section>
        <small>Industry solutions</small>
        <h1>{title}</h1>
        <div className="split">
          <div>
            <h2>{issue}</h2>
            <p className="lead">{flow}</p>
            <Actions scenario={s.scenario} />
            <Link className="link" href={product(s.slug)}>
              Explore {s.name}
            </Link>
          </div>
          <Preview initial={1} />
        </div>
      </section>
    </main>
  );
}
