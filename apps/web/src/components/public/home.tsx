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
      <section id="journey" className="wrap renewalStory">
        <a href="#services">Skip story ↓</a>
        <small>Evergreen Fitness · Fictional example</small>
        <h2>One missed renewal. One careful decision.</h2>
        <p>Strength &amp; Wellness Monthly · Member EF-1024 · Invoice EF-2401 · Card ending 4242</p>
        <ol>{[
        ["Detect","27 Dec 2026 · ₹2,499 unpaid. Last payment on 27 Nov. Next renewal on 27 Jan."],
        ["Diagnose","Insufficient funds. Membership stays active while the invoice remains open."],
        ["Decide","The provider scheduled a retry. Wait without a second debit or contact."],
        ["Validate","Later, the retry closes unpaid. Recheck consent, amount and contact limits."],
        ["Execute","The merchant reviews a payment link. Opt-out blocks contact. Try both paths below."],
        ["Verify","In the approved example a later provider event confirms ₹2,499 captured."],
        ["Reconcile","Transfer initiated. Settlement pending. No bank credit matched."],
        ["Learn","Review the event trail before attributing any revenue to an intervention."]
        ].map(([title,body])=><li key={title}><strong>{title}</strong>{body}</li>)}</ol>
        <Link href="#lab">Try this renewal in the Recovery Lab →</Link>
      </section>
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
