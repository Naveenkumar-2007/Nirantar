"use client";
import Link from "next/link";
import { useState, useEffect, useRef } from "react";
import { catalog, solution, product } from "@/lib/catalog";
import { recommendation, type Condition } from "@/lib/sample-case";

const industries = [
  [
    "saas",
    "SaaS",
    "Keep recurring revenue moving.",
    "Check whether the billing provider already has a retry scheduled before intervening.",
    "₹2,499 · Renewal missed",
    "Provider retry scheduled",
    [0, 1, 6, 7],
  ],
  [
    "commerce",
    "Ecommerce",
    "Turn interrupted checkouts into completed orders.",
    "Verify the order and payment status before offering a return link with permission.",
    "₹4,999 · Checkout incomplete",
    "Consent review required",
    [2, 1, 6, 7],
  ],
  [
    "memberships",
    "Memberships",
    "Protect every eligible renewal.",
    "Check authorization and payment status before a member loses access.",
    "₹2,499 · Renewal pending",
    "Mandate expired · Debit blocked",
    [0, 4, 6, 7],
  ],
  [
    "education",
    "Education",
    "Make fee recovery clear and respectful.",
    "Record agreed payment dates and confirm the balance before sending a reminder.",
    "₹12,000 · Fee due",
    "Promise recorded · Still due",
    [3, 4, 7],
  ],
  [
    "b2b",
    "B2B services",
    "Know what is outstanding. Follow through with evidence.",
    "Allocate partial payments and reconcile the balance against settlement records.",
    "₹50,000 · Invoice issued",
    "₹20,000 paid · ₹30,000 open",
    [3, 1, 7],
  ],
] as const;

export function Controls() {
  const [state, set] = useState<Condition>("eligible"),
    [approved, approve] = useState(false);
  const [result, reason] = recommendation(state);
  return (
    <section className="guard">
      <div className="wrap">
        <h2>Intelligence you can control</h2>
        <p>Follow a sample reminder from diagnosis to decision. Only a provider event can confirm payment.</p>
        <div className="branches">
          {(["eligible", "opted-out", "duplicate", "scheduled"] as const).map((s, i) => (
            <button
              key={s}
              aria-pressed={state === s}
              onClick={() => {
                set(s);
                approve(false);
              }}
            >
              {["Eligible", "Opted out", "Duplicate", "Retry scheduled"][i]}
            </button>
          ))}
        </div>
        <div className="flow8" key={state + String(approved)}>
          <div>
            <small>01　Detect</small>
            <h3>Renewal failed</h3>₹2,499 unpaid
          </div>
          <div>
            <small>02　Failure Triage</small>
            <h3>Insufficient funds</h3>Propose a reminder
          </div>
          <div>
            <small>03　Policy gate</small>
            <h3>{approved ? "Approved" : result}</h3>
            {state === "eligible" && !approved && <button onClick={() => approve(true)}>Approve sample</button>}
          </div>
          <div role="status">
            <small>04　Evidence</small>
            <h3>{approved ? "Approval recorded" : result === "STOP" ? "Contact blocked" : "No action taken"}</h3>
            Capture unverified
          </div>
        </div>
        <p>{approved ? "No reminder sent. The Verifier still needs capture evidence." : reason}</p>
        <div className="principles">
          {["You set the boundaries", "Every action needs evidence", "Trace the financial outcome"].map((t, i) => (
            <div key={t}>
              <h3>{t}</h3>
              {
                [
                  "Limit tool access and require approval before contact. Stop a workflow when circumstances change.",
                  "Recheck payment status, authorization, consent, contact limits and duplicate attempts.",
                  "Compare captures with provider settlements and bank credits. Keep missing matches open.",
                ][i]
              }
            </div>
          ))}
        </div>
        <Link href="/welcome/security">Review merchant controls →</Link>
      </div>
    </section>
  );
}

export function Explorer() {
  const [index, set] = useState(0);
  const tabs = useRef<HTMLDivElement>(null);
  useEffect(() => {
    function read() {
      const i = industries.findIndex(([slug]) => location.hash === "#industry-" + slug);
      if (i >= 0) set(i);
    }
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);
  function select(i: number) {
    set(i);
    history.replaceState(history.state, "", "#industry-" + industries[i][0]);
    tabs.current?.querySelectorAll("button")[i].focus({ preventScroll: true });
  }
  const [slug, name, title, description, event, next, links] = industries[index];
  return (
    <section className="explorer">
      <div className="wrap">
        <h2>Recovery, built around your business.</h2>
        <div className="branches" ref={tabs} role="tablist" aria-label="Industry">
          {industries.map(([s, t], i) => (
            <button
              key={s}
              role="tab"
              id={"industry-" + s}
              aria-controls="sectorPanel"
              tabIndex={i === index ? 0 : -1}
              aria-selected={i === index}
              onClick={() => select(i)}
              onKeyDown={(e) => {
                const target = (
                  { ArrowRight: (i + 1) % 5, ArrowLeft: (i + 4) % 5, Home: 0, End: 4 } as Record<string, number>
                )[e.key];
                if (target !== undefined) {
                  e.preventDefault();
                  select(target);
                }
              }}
            >
              {t}
            </button>
          ))}
        </div>
        <div id="sectorPanel" role="tabpanel" aria-labelledby={"industry-" + slug} tabIndex={0}>
          <div className="sectorScene" key={slug}>
            <div>
              <h3>{title}</h3>
              <p>{description}</p>
              <Link href={solution(slug)}>Explore {name} solutions →</Link>
            </div>
            <div style={{ backgroundImage: "url(/welcome/v8/sector" + index + ".webp)" }}>
              <span>
                Example · {event}
                <b>{next}</b>
              </span>
            </div>
          </div>
          <div className="capabilities">
            {links.map((i) => (
              <Link key={i} href={product(catalog[i].slug)}>
                {catalog[i].name} ↗
              </Link>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
