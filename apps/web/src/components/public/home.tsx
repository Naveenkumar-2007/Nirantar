import { Renewal } from "./renewal";
import { Hero, Controls, Explorer } from "./focus";
import Link from "next/link";
import { ArrowRight, CreditCard, BookOpen, Network, Database } from "lucide-react";
import { Actions, Catalog } from "./parts";
import { Sandbox } from "./sandbox";
import { Voice, Evidence } from "./journey";
export function Home() {
  return (
    <main className="revenue">
      <Hero />
      <Renewal />
      <section id="services" className="wrap">
        <h2>Eight services. One recovery platform.</h2>
        <p>Explore eight example workflows. All amounts and outcomes are fictional.</p>
        <Catalog />
      </section>
      <Sandbox initial={0} embedded />
      <Evidence />
      <Voice />
      <Explorer />
      <section className="wrap systems">
        <div>
          <h2>Built around your existing stack.</h2>
          <p>Keep your payment provider. Review connection requirements before you start.</p>
          <Link href="/welcome/integrations">
            Check integrations <ArrowRight />
          </Link>
        </div>
        <div className="sources">
          {[CreditCard, BookOpen, Network, Database].map((Icon, i) => (
            <Link key={i} href="/welcome/integrations">
              <Icon />
              {["Payments", "Billing", "CRM", "ERP"][i]}
              <span>{["Razorpay setup", "Invoice records", "CSV import only", "Unavailable"][i]}</span>
            </Link>
          ))}
        </div>
      </section>
      <Controls />
      <section className="closing">
        <div className="wrap">
          <h2>Bring your revenue back into focus.</h2>
          <div>
            <a className="cta" href="/auth/login?signup=1">
              Sign up
            </a>
            <Actions />
          </div>
        </div>
      </section>
    </main>
  );
}
