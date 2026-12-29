"use client";
import Link from "next/link";
import { useEffect, useRef } from "react";
import { ArrowRight, ArrowDown } from "lucide-react";

const flow = [
  [
    "Detect",
    "Three signals. One queue.",
    "A ₹2,499 renewal failed. A ₹4,999 checkout stopped. A ₹50,000 invoice has ₹20,000 paid, leaving ₹30,000 open.",
    "At risk · Review separately",
  ],
  [
    "Diagnose",
    "Read the decline.",
    "The renewal returned insufficient_funds. Check gateway health, mandate validity and the provider’s next attempt before deciding what to do.",
    "Provider retry scheduled",
  ],
  [
    "Decide",
    "Wait for the existing retry.",
    "Failure Triage identifies the reason. Retry Sequencer defers to the provider. With no validated merchant model, the schedule and policy decide.",
    "Rules fallback · No debit",
  ],
  [
    "Control",
    "A reminder needs permission.",
    "After the retry window closes, recheck the unpaid balance, channel consent, contact limits and prior attempts. Stop on opt-out or a duplicate. Otherwise request approval.",
    "Review required",
  ],
  [
    "Recover",
    "Offer a way to finish.",
    "In this example the reviewer approves a hosted payment link. The customer chooses whether to pay. Preview the conversation below without contacting anyone.",
    "Simulation only · Nothing sent",
  ],
  [
    "Verify",
    "Follow the money.",
    "A separate provider event confirms a ₹2,499 capture. Settlement follows, but bank credit still needs a matching entry. Attribution remains unproven.",
    "Captured · Bank match pending",
  ],
];
export function Engine() {
  const root = useRef<HTMLElement>(null),
    surface = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const host = root.current!,
      canvas = surface.current!;
    const media = matchMedia("(prefers-reduced-motion: reduce)");
    let dispose: (() => void) | undefined,
      version = 0;
    function boot() {
      const id = ++version;
      dispose?.();
      delete host.dataset.ready;
      if (media.matches || !window.WebGL2RenderingContext) return;
      import("./machine")
        .then(({ mount }) => {
          if (id === version) dispose = mount(host, canvas);
        })
        .catch(() => {
          delete host.dataset.ready;
        });
    }
    boot();
    media.addEventListener("change", boot);
    return () => {
      version++;
      dispose?.();
      media.removeEventListener("change", boot);
    };
  }, []);
  return (
    <section
      className="engine"
      ref={root}
      aria-label="The Nirantar Recovery Engine"
    >
      <div className="machine" aria-hidden="true">
        <div className="instrument">
          ₹2,499<small>Renewal · Retry scheduled</small>
        </div>
        <canvas ref={surface} />
      </div>
      <div className="track">
        <div className="pitch">
          <small>THE NIRANTAR RECOVERY ENGINE</small>
          <h1>
            Find revenue that’s slipping away.
            <br />
            <em>Win it back.</em>
          </h1>
          <p>
            AI revenue recovery for your existing payment stack. Review missed
            renewals, unfinished checkouts and unpaid invoices.
          </p>
          <div>
            <Link href="/welcome/demo">
              Try demo <ArrowRight size={18} />
            </Link>
            <Link href="/login">Pilot access</Link>
          </div>
          <a href="#journey">
            Follow a sample payment <ArrowDown size={16} />
          </a>{" "}
          <a href="#services">Skip to services</a>
        </div>
        {flow.map(([label, title, body, state], i) => (
          <div
            key={label}
            className="signal"
            id={i === 0 ? "journey" : undefined}
          >
            <small>EXAMPLE / {label.toUpperCase()}</small>
            <h2>{title}</h2>
            <p>{body}</p>
            <strong>{state}</strong>
            {i === 3 && (
              <Link href="/welcome/demo?scenario=0">
                Test the policy gate →
              </Link>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}
