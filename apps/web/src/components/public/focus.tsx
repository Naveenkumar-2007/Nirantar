"use client";
import Link from "next/link";
import Image from "next/image";
import { useState, useEffect, useRef } from "react";
import { Search, Layers, ClipboardCheck, CheckCircle2, ShoppingBag } from "lucide-react";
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

export function Hero() {
  const [step, go] = useState(0),
    [paused, pause] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = root.current!,
      media = matchMedia("(prefers-reduced-motion: reduce)");
    let timer: number | undefined,
      visible = false;
    const update = () => {
      window.clearInterval(timer);
      if (visible && !paused && !media.matches && !document.hidden)
        timer = window.setInterval(() => go((s) => (s + 1) % 4), 3400);
    };
    const ob = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      update();
    });
    ob.observe(el);
    media.addEventListener("change", update);
    document.addEventListener("visibilitychange", update);
    return () => {
      window.clearInterval(timer);
      ob.disconnect();
      media.removeEventListener("change", update);
      document.removeEventListener("visibilitychange", update);
    };
  }, [paused]);
  return (
    <div ref={root} className="focusHero">
      <div className="copy">
        <h1>
          Find revenue
          <br />
          that’s slipping
          <br />
          away.
          <br />
          <em>Win it back.</em>
        </h1>
        <p>Recover missed payments, protect recurring revenue and understand what actually reaches your business.</p>
        <div>
          <Link href="/welcome/demo" className="cta">
            Explore interactive demo
          </Link>
          <Link className="cta outlineBtn" href="/welcome/contact">
            Request recovery audit
          </Link>
        </div>
        <a className="storyJump" href="#journey">Follow the panda’s renewal story ↓</a>
      </div>
      <div className="desk">
        <Image
          src="/welcome/v8/desk.webp"
          alt="A billing laptop, parcel and checkout phone, and invoice tablet connected to one recovery console"
          width={1672}
          height={941}
          preload
          unoptimized
        />
        <Link
          className="posTerminal"
          href="/welcome/demo?scenario=4"
          aria-label="Payment declined · Inspect ₹1,299 failed payment"
        >
          <Image src="/welcome/v9/terminal.webp" width={354} height={349} unoptimized alt="Payment declined" />
        </Link>
        {["SaaS billing", "Cart", "B2B invoice"].map((t, i) => (
          <Link className={"device d" + i} key={t} href={"/welcome/demo?scenario=" + i}>
            {i === 1 && <ShoppingBag />}
            {t}
            <b>{["₹2,499", "₹4,999", "₹30,000"][i]}</b>
            <span>{[["Failed", "Retry pending", "Review", "Captured"][step], "Review", "Open"][i]}</span>
          </Link>
        ))}
        <svg className="pipes8" aria-hidden="true" viewBox="0 0 1672 941">
          {[
            "M750 351 Q750 390 796 390 H1023 Q1067 390 1067 420",
            "M1084 341 V420",
            "M1419 350 Q1419 390 1378 390 H1145 Q1100 390 1100 420",
          ].map((d, i) => (
            <path key={i + "-" + step} d={d} pathLength="1" />
          ))}
        </svg>
        <div className="hub">
          <strong>Recovery Command Centre</strong>
          <div>
            {[Search, Layers, ClipboardCheck, CheckCircle2].map((Icon, i) => (
              <button
                key={i}
                aria-pressed={i === step}
                onClick={() => {
                  go(i);
                  pause(true);
                }}
              >
                <Icon />
                {["Detect", "Diagnose", "Review", "Verify"][i]}
              </button>
            ))}
          </div>
          <div>
            <span>
              {
                [
                  "Renewal declined · ₹2,499 unpaid",
                  "Native retry pending · Wait",
                  "Retry closed · Reminder needs approval",
                  "Later capture verified · Bank match pending",
                ][step]
              }
            </span>
            <button onClick={() => pause(!paused)}>{paused ? "Resume" : "Pause"}</button>
          </div>
        </div>
      </div>
      <div className="sectors8">
        {[0, 1, 3, 2, 4].map((i) => (
          <Link key={i} href={"#industry-" + industries[i][0]}>
            {industries[i][1]}
          </Link>
        ))}
        <i>Illustrative sample data</i>
      </div>
    </div>
  );
}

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
