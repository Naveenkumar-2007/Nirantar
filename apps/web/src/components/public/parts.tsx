import Link from "next/link";
import {
  RefreshCw,
  CreditCard,
  ShoppingBag,
  ReceiptText,
  ShieldCheck,
  Activity,
  Users,
  Landmark,
  ArrowUpRight,
  ArrowRight,
} from "lucide-react";
import { catalog, industries, product, solution } from "@/lib/catalog";
export const icons = [RefreshCw, CreditCard, ShoppingBag, ReceiptText, ShieldCheck, Activity, Users, Landmark];
export function Catalog() {
  return (
    <div className="tiles services">
      {catalog.map((s, i) => {
        const Icon = icons[i];
        return (
          <Link href={product(s.slug)} key={s.slug}>
            <div
              className={"serviceImage work" + i}
              style={{ backgroundImage: "url(/welcome/v9/work" + i + ".webp)" }}
            >
              <span>
                {[
                  "₹2,499 · Retry scheduled",
                  "₹1,299 declined · Check status",
                  "₹4,999 · Checkout incomplete",
                  "₹50,000 less ₹20,000 paid · ₹30,000 open",
                  "Expired · Debit blocked",
                  "Declines 2.2% → 4.8% · Hold retries",
                  "Voluntary cancellation · Stop",
                  "₹2,499 captured · Bank match pending",
                ][i]
                  .split(" · ")
                  .map((line, j) => (
                    <b key={j}>{line}</b>
                  ))}
              </span>
            </div>
            <Icon />
            <h3>{s.name}</h3>
            <p>{s.benefit}</p>
            <strong>
              {s.check} <ArrowUpRight size={15} />
            </strong>
          </Link>
        );
      })}
    </div>
  );
}
export function Industries() {
  return (
    <div className="tiles">
      {industries.map(([slug, title, issue]) => (
        <Link key={slug} href={solution(slug)}>
          <h3>{title} ↗</h3>
          <p>{issue}</p>
        </Link>
      ))}
    </div>
  );
}
export function Actions({ scenario = 0 }: { scenario?: number }) {
  return (
    <div className="buttons">
      <Link className="cta" href={"/welcome/demo?scenario=" + scenario}>
        Try interactive demo <ArrowRight size={18} />
      </Link>
      <Link className="cta outlineBtn" href="/welcome/contact">
        Request a recovery audit
      </Link>
    </div>
  );
}
export function Connections() {
  return (
    <div className="tiles">
      {[
        ["Payments", "Razorpay", "Connect your account and import history."],
        ["Communication", "WhatsApp, SMS & voice", "Channel configuration and customer permission required."],
        ["Business systems", "Customer CSV", "Review customer records before importing."],
        ["Billing", "Plans and invoices", "Use the business workspace to review balances."],
        ["CRM & ERP", "Direct sync unavailable", "Use supported imports where appropriate."],
        ["Banking & finance", "Bank comparisons", "Provide statement evidence for settlement review."],
        ["Developers", "API, webhooks & MCP", "Use scoped credentials and review grants."],
      ].map(([type, title, body]) => (
        <div key={type}>
          <small>{type}</small>
          <h3>{title}</h3>
          <p>{body}</p>
          <strong>{type === "CRM & ERP" ? "Unavailable" : "Requires setup"}</strong>
        </div>
      ))}
    </div>
  );
}
