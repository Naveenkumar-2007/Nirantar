"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, Pause, Play, ArrowUpRight, ShieldCheck, AudioLines, ChartNoAxesCombined } from "lucide-react";
import { root, stages } from "./story";
import { Dialogue } from "./dialogue";
import { Demo } from "./demo";
import { RefreshCw, CreditCard, ShoppingBag, ReceiptText, CirclePlay } from "lucide-react";

const services = [
  { title: "Subscriptions", detail: "Bring back missed renewals", page: "subscriptions", Icon: RefreshCw },
  { title: "Failed payments", detail: "Resolve payment declines", page: "payments", Icon: CreditCard },
  { title: "Checkout recovery", detail: "Resume abandoned carts", page: "checkout", Icon: ShoppingBag },
  { title: "Invoice recovery", detail: "Follow up on overdue bills", page: "invoices", Icon: ReceiptText },
];

function Introduction() {
  return (
    <div className="nf-opening">
      <section className="nf-welcome nf-wrap" aria-labelledby="intro-heading">
        <div>
          <div className="wf-kicker">AI revenue recovery</div>
          <h1 id="intro-heading">
            Find missed
            <br />
            payments.
            <br />
            <em>Win them back.</em>
          </h1>
          <p>
            From failed renewals to overdue invoices, Nirantar helps you choose the right follow-up and verify what
            gets paid.
          </p>
          <div className="wf-actions">
            <a className="wf-primary" href="#stage-0">
              <CirclePlay size={19} /> See how it works
            </a>
            <Link className="nf-pilot" href={root + "/contact"}>
              Explore a pilot <ArrowUpRight size={16} />
            </Link>
          </div>
        </div>
        <div
          className="nf-panda"
          role="img"
          aria-label="A small panda working at a laptop beside a violet payment card and rupee coins"
        />
      </section>
      <nav className="nf-products nf-wrap" aria-label="Recovery services">
        {services.map(({ title, detail, page, Icon }) => (
          <Link key={page} href={root + "/" + page}>
            <Icon size={21} aria-hidden="true" />
            <span>
              <strong>
                {title}
                <ArrowUpRight size={14} />
              </strong>
              <small>{detail}</small>
            </span>
          </Link>
        ))}
      </nav>
    </div>
  );
}
export function Film() {
  const track = useRef<HTMLElement>(null),
    canvas = useRef<HTMLCanvasElement>(null);
  const [index, setIndex] = useState(0),
    [ready, setReady] = useState(false),
    [paused, pause] = useState(false);
  const [, speaker] = useState(-1);
  useEffect(() => {
    const el = track.current!,
      target = canvas.current!,
      media = matchMedia("(prefers-reduced-motion: reduce)");
    let dead = false,
      started = false,
      visible = false,
      p = 0,
      last = 0,
      frame = 0;
    let scene: ReturnType<typeof import("./office").network> | undefined;
    function stop() {
      cancelAnimationFrame(frame);
      frame = 0;
      scene?.dispose();
      scene = undefined;
      setReady(false);
    }
    function draw(t: number) {
      frame = 0;
      if (dead || !scene || !visible || media.matches || paused) return;
      if (t - last >= (innerWidth < 760 ? 32 : 15)) {
        try {
          scene.draw(p, t / 1000);
          last = t;
        } catch {
          stop();
          return;
        }
      }
      frame = requestAnimationFrame(draw);
    }
    function update() {
      const box = el.getBoundingClientRect();
      visible = box.bottom > 0 && box.top < innerHeight && !document.hidden;
      const distance = ((box.height - el.firstElementChild!.getBoundingClientRect().height) * 6) / stages.length;
      p = Math.max(0, Math.min(6, ((72 - box.top) / Math.max(1, distance)) * 6));
      setIndex(Math.floor(p + 0.004));
      if (!visible || paused || media.matches) return;
      if (!started) {
        started = true;
        import("./office")
          .then(({ network }) => {
            if (dead || media.matches) return;
            scene = network(target);
            scene.draw(p, 0);
            setReady(true);
            update();
          })
          .catch(stop);
      }
      if (scene && !frame) frame = requestAnimationFrame(draw);
    }
    function preference() {
      if (media.matches) {
        stop();
        started = false;
      } else update();
    }
    update();
    window.addEventListener("resize", update);
    window.addEventListener("scroll", update, { passive: true });
    document.addEventListener("visibilitychange", update);
    media.addEventListener("change", preference);
    target.addEventListener("webglcontextlost", stop);
    return () => {
      dead = true;
      cancelAnimationFrame(frame);
      scene?.dispose();
      window.removeEventListener("resize", update);
      window.removeEventListener("scroll", update);
      document.removeEventListener("visibilitychange", update);
      media.removeEventListener("change", preference);
      target.removeEventListener("webglcontextlost", stop);
    };
  }, [paused]);
  const step = stages[index];
  function go(i: number) {
    const el = track.current!;
    const y = el.getBoundingClientRect().top + scrollY - 72;
    window.scrollTo({
      top: y + Math.ceil(((el.offsetHeight - el.firstElementChild!.clientHeight) * i) / stages.length) + 1,
      behavior: "instant",
    });
  }
  return (
    <main>
      <Introduction />
      <section className="nf-track" ref={track} data-ready={ready && !paused} data-chapter={index}>
        <div className="nf-pin">
          <div className="nf-wrap nf-scene">
            <div className="nf-copy">
              <div className="wf-kicker">{"0" + (index + 1) + " / " + step[0] + " · Elevate Fitness"}</div>
              <h2>{step[1]}</h2>
              <p>{step[2]}</p>
              <div className="wf-actions">
                <Link className="wf-primary" href={root + "/demo"}>
                  Try the demo <ArrowRight size={17} />
                </Link>
                <a href="#product" className="nf-skip">
                  Skip to product <ArrowUpRight size={16} />
                </a>
              </div>
            </div>
            <div className="nf-visual">
              <canvas ref={canvas} aria-hidden="true" />
              <div className="nf-fallback" aria-hidden>
                <b>N</b>
                <span>Payment → Policy → Evidence</span>
              </div>
              <div className="nf-monitor" aria-live="polite">
                <div>
                  <small>Simulation · EF-2499</small>
                  <strong>₹2,499</strong>
                </div>
                <b data-tone={index >= 5 ? "good" : index < 2 ? "risk" : "work"}>{step[3]}</b>
              </div>
            </div>
            <div className="nf-steps" aria-label="Recovery stages" role="group">
              {stages.map(([stage], i) => (
                <button key={stage} onClick={() => go(i)} aria-pressed={index === i}>
                  <small>0{i + 1}</small>
                  <span>{stage}</span>
                </button>
              ))}
              <button onClick={() => pause(!paused)} aria-label={paused ? "Resume motion" : "Pause motion"}>
                {paused ? <Play size={16} /> : <Pause size={16} />}
              </button>
            </div>
          </div>
        </div>
        {stages.map(([s], i) => (
          <span key={s} id={"stage-" + i} className="nf-anchor" style={{ top: i * 32 + "svh" }} />
        ))}
      </section>
      <section className="nf-wrap nf-section" id="product">
        <div className="wf-kicker">The recovery console</div>
        <h2>One payment. A complete record.</h2>
        <p className="nf-intro">
          Follow a simulated renewal from the first decline to a matching capture. Inspect the actions and the
          audit trail.
        </p>
        <Demo summary />
      </section>
      <section className="nf-strip">
        <div className="nf-wrap nf-section">
          <div className="wf-kicker">Recovery intelligence</div>
          <h2>Decisions your team can review.</h2>
          <div className="nf-links">
            {[
              [
                ChartNoAxesCombined,
                "Prioritize cases",
                "Compare payment history, model evidence and retry options.",
                "intelligence",
              ],
              [
                ShieldCheck,
                "Check permission",
                "Enforce retry limits, quiet hours and approval requirements.",
                "security",
              ],
              [
                AudioLines,
                "Coordinate outreach",
                "Review consent before queuing a reminder or a call.",
                "workforce",
              ],
            ].map(([Icon, label, text, path]) => (
              <Link key={String(path)} href={root + "/" + path}>
                <Icon size={24} />
                <h3>{String(label)} ↗</h3>
                <p>{String(text)}</p>
              </Link>
            ))}
          </div>
        </div>
      </section>
      <section className="nf-wrap nf-section nf-split">
        <div>
          <div className="wf-kicker">Voice preview</div>
          <h2>Let the customer choose.</h2>
          <p className="nf-intro">
            Explore a scripted conversation with local device audio. A refusal stops automated follow-up.
          </p>
        </div>
        <Dialogue onSpeaker={speaker} />
      </section>
      <section className="nf-end">
        <div className="nf-wrap nf-section">
          <h2>Start with one workflow.</h2>
          <div className="wf-actions">
            <Link className="wf-primary" href={root + "/solutions"}>
              Explore solutions <ArrowRight size={17} />
            </Link>
            <Link href={root + "/contact"}>Plan a pilot ↗</Link>
          </div>
        </div>
      </section>
    </main>
  );
}
