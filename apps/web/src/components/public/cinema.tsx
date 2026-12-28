"use client";
import { useEffect, useState, useRef } from "react";
import { CommandCentre } from "./command";
import { Voice } from "./journey";
import { catalog, product } from "@/lib/catalog";
import Link from "next/link";
import planes from "@/lib/performance-plane.json";

const names = [
  "Renewal",
  "Laptop",
  "Failure",
  "Question",
  "Setup",
  "Diagnosis",
  "Review",
  "Evidence",
  "Workspace",
];
const stops = [0, 10, 24, 36, 52, 61, 72, 82, 92];
const cuts = [4, 18, 31, 47, 60, 69, 75, 89, 100];
function frameAt(p: number) {
  const range = (start: number, end: number, a: number, b: number) =>
    Math.round(a + ((b - a) * (p - start)) / (end - start));
  if (p < 10) return range(0, 10, 167, 184);
  if (p < 19) return range(10, 19, 1, 33);
  if (p < 24) return range(19, 24, 146, 166);
  if (p < 36) return 166;
  if (p < 39) return range(36, 39, 166, 146);
  if (p < 45) return range(39, 45, 34, 68);
  if (p < 52) return range(45, 52, 69, 96);
  if (p >= 92 && p < 99) return range(92, 99, 97, 145);
  return -1;
}
// Map an 800 by 450 CSS surface onto the four Blender screen vertices.
function projection([x, y, r, t, u, v, l, b]: number[], w: number, h: number) {
  const a = r - u,
    c = l - u,
    d = t - v,
    e = b - v,
    s = x - r + u - l,
    q = y - t + v - b;
  const g = (s * e - c * q) / (a * e - c * d),
    k = (a * q - s * d) / (a * e - c * d);
  return (
    "matrix3d(" +
    [
      ((r - x + g * r) * w) / 800,
      ((t - y + g * t) * h) / 800,
      0,
      g / 800,
      ((l - x + k * l) * w) / 450,
      ((b - y + k * b) * h) / 450,
      0,
      k / 450,
      0,
      0,
      1,
      0,
      x * w,
      y * h,
      0,
      1,
    ].join(",") +
    ")"
  );
}
function Lens({ frame, p, still }: { frame: number; p: number; still: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null),
    surface = useRef<HTMLDivElement>(null);
  const images = useRef(new Map<number, HTMLImageElement>());
  const projected = frame <= 45 || (frame >= 146 && frame <= 166);
  useEffect(() => {
    const target = canvas.current!,
      plane = surface.current;
    let active = true;
    function load(i: number) {
      let image = images.current.get(i);
      if (!image) {
        image = new Image();
        image.src = "/welcome/performance/" + i + ".webp";
        images.current.set(i, image);
      }
      return image;
    }
    const image = load(frame);
    function align() {
      if (plane) plane.style.transform = projection(planes[frame], target.clientWidth, target.clientHeight);
    }
    function paint() {
      if (!active) return;
      target.parentElement?.classList.remove("missingFrame");
      target.getContext("2d")?.drawImage(image, 0, 0);
      target.dataset.painted = String(frame);
      align();
      if (plane) plane.style.visibility = "visible";
    }
    const observer = new ResizeObserver(() => {
      if (target.dataset.painted === String(frame)) align();
    });
    observer.observe(target);
    image.onerror = () => {
      if (active) target.parentElement?.classList.add("missingFrame");
    };
    if (image.complete && !image.naturalWidth) image.onerror(new Event("error"));
    else if (image.complete && image.naturalWidth) paint();
    else image.onload = paint;
    if (!still) for (let i = Math.max(1, frame - 4); i <= Math.min(184, frame + 6); i++) load(i);
    for (const i of images.current.keys()) if (Math.abs(i - frame) > 10) images.current.delete(i);
    return () => {
      active = false;
      image.onload = null;
      image.onerror = null;
      observer.disconnect();
    };
  }, [frame, still]);
  return (
    <div className="lens">
      <canvas
        width="640"
        height="360"
        ref={canvas}
        role="img"
        aria-label={
          frame >= 167 || frame < 24
            ? "A panda merchant typing at a laptop"
            : projected
              ? "The merchant’s laptop"
              : frame < 108
                ? "The merchant pauses in concern"
                : "The merchant relaxes"
        }
      />
      {projected && (
        <div ref={surface} className="projected">
          <div className="billing8">
            <strong>Evergreen Fitness</strong>
            <aside>
              {["Overview", "Members", "Memberships", "Billing", "Reports"].map((label) => (
                <span key={label}>{label}</span>
              ))}
            </aside>
            <div>
              <b>Member EF-1024　·　Strength &amp; Wellness Monthly</b>
              <p className={p < 28 ? "pending8" : "failed8"}>
                {p < 28 ? "Renewal payment pending" : "Payment failed · Insufficient funds"}
              </p>
              <dl>
                {[
                  ["Subscription", "Active"],
                  ["Billing history", "27 Nov · Paid"],
                  ["Due date", "27 Dec 2026"],
                  ["Next renewal", "27 Jan 2027"],
                  ["Payment method", "•••• 4242"],
                ].map(([key, value]) => (
                  <div key={key}>
                    <dt>{key}</dt>
                    <dd>{value}</dd>
                  </div>
                ))}
              </dl>
              <div className="invoice8">
                <div>
                  Invoice EF-2401 · {p < 28 ? "Open" : "Unpaid"}
                  <b>₹2,499 due</b>
                </div>
                <div>
                  {p < 28 ? "Awaiting provider result" : "Provider retry scheduled"}
                  <b>No outreach · No new debit</b>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
function Decision({ p, blocked, toggle }: { p: number; blocked: boolean; toggle: () => void }) {
  const setup = p < 61,
    diagnose = p >= 61 && p < 72,
    review = p >= 72 && p < 82;
  const title =
    blocked && p >= 72
      ? "Contact suppressed."
      : setup
        ? "Set up Nirantar."
        : diagnose
          ? p < 65
            ? "Recovery Command Centre"
            : "Wait for the provider."
          : review
            ? p < 78
              ? "Review before contact."
              : "Reminder approved."
            : "Evidence, not assumptions.";
  const rows = setup
    ? [
        ["Organization", "Evergreen Fitness"],
        ["Industry", "Memberships"],
        ["Payment events", "Read-only sample import"],
        ["Recovery mode", "Review first · Approval required"],
      ]
    : diagnose
      ? [
          ["Renewal", "₹2,499 · Unpaid"],
          ["Provider event", "Insufficient funds"],
          ["Native retry", "Scheduled"],
          ["Nirantar", "No duplicate debit or contact"],
        ]
      : review
        ? [
            ["Retry window", "Closed · Invoice still unpaid"],
            ["Reminder consent", blocked ? "Opted out" : "Granted · No opt-out"],
            ["Contact limit", "1 of 2 available"],
            ["Duplicate check", "No previous reminder"],
          ]
        : [
            ["Payment capture", "₹2,499 confirmed"],
            ["Transfer", p < 86 ? "Pending" : "Initiated"],
            ["Provider settlement", "Pending"],
            ["Bank credit", "Unmatched"],
          ];
  return (
    <div className="decision">
      <div>
        <small>Evergreen Fitness · RC-2401</small>
        <h2>{title}</h2>
        <p>
          {setup
            ? "Choose a workspace and review its permissions. No live account connected."
            : diagnose
              ? "The provider has already scheduled another attempt. A second debit could charge the customer twice."
              : review
                ? "Future renewals are active. The earlier invoice still needs payment. Check permission before offering a payment link."
                : "A capture confirms the payment. Settlement needs a provider record and bank credit needs a separate match."}
        </p>
        {review && (
          <>
            <button className="refuse8" onClick={toggle}>
              {blocked ? "Reset example" : "Simulate channel opt-out"}
            </button>
            {!blocked && <Voice compact />}
          </>
        )}
      </div>
      <div className="ledger">
        {diagnose && p < 65 ? (
          <div className="routes">
            {catalog.map((s) => (
              <Link key={s.slug} href={product(s.slug)}>
                {s.name} ↗
              </Link>
            ))}
          </div>
        ) : (
          rows.map(([key, value], i) => (
            <div key={key} className={setup ? (p < 53 + i * 2 ? "next" : "selectedStep") : ""}>
              <span>{key}</span>
              <b>{setup && p < 53 + i * 2 ? "Awaiting selection" : value}</b>
            </div>
          ))
        )}
        <strong>
          {blocked && review
            ? "Blocked · No reminder sent"
            : setup
              ? p < 59
                ? "Sample registration"
                : "Sample workspace ready · Read-only access"
              : diagnose
                ? "Subscription recovery · Failed payment recovery"
                : review
                  ? p < 78
                    ? "Awaiting merchant review"
                    : "Approved simulation · Nothing sent"
                  : "Verified capture · No bank match"}
        </strong>
      </div>
    </div>
  );
}
export function Journey() {
  const [near, setNear] = useState(false);
  const [blocked, block] = useState(false);
  const section = useRef<HTMLElement>(null);
  const [progress, setProgress] = useState(0),
    [still, setStill] = useState(false);
  useEffect(() => {
    const element = section.current!;
    const media = matchMedia("(prefers-reduced-motion: reduce), (max-width: 700px)");
    let raf = 0;
    function measure() {
      raf = 0;
      const { top, height } = element.getBoundingClientRect();
      setStill(media.matches);
      setProgress(Math.round(1000 * Math.max(0, Math.min(1, -top / (height - window.innerHeight)))) / 10);
    }
    function update() {
      if (!raf) raf = requestAnimationFrame(measure);
    }
    measure();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    media.addEventListener("change", update);
    const observer = new ResizeObserver(update);
    observer.observe(element);
    const visibility = new IntersectionObserver(([entry]) => setNear(entry.isIntersecting), {
      rootMargin: "450px",
    });
    visibility.observe(element);
    return () => {
      observer.disconnect();
      visibility.disconnect();
      cancelAnimationFrame(raf);
      window.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
      media.removeEventListener("change", update);
    };
  }, []);
  const index = stops.filter((s) => progress >= s).length - 1;
  const p = still
    ? progress >= 92 && progress < 99
      ? 97
      : progress >= 78 && progress < 82
        ? 80
        : cuts[index]
    : progress;
  const frame = frameAt(p),
    wide = frame >= 167 || (frame >= 54 && frame <= 145);
  function seek(n: number) {
    const el = section.current!;
    window.scrollBy({
      top: el.getBoundingClientRect().top + ((el.clientHeight - window.innerHeight) * cuts[n]) / 100,
      behavior: "instant",
    });
  }
  return (
    <section
      ref={section}
      id="journey"
      aria-label="One missed renewal"
      className="cinema"
      data-progress={progress}
      data-scene={names[index]}
      data-frame={frame}
    >
      <div className="cineStage">
        <div className="filmBar">
          <span>nirantar.　·　Illustrative sample</span>
          <a href="#services">Skip story ↓</a>
        </div>
        <div className={"shot " + (wide ? "wide " : "") + (p < 10 ? "day" : "")}>
          {blocked && p >= 82 ? (
            <div className="wrap">
              <h2>Opt-out respected.</h2>
              <p>The reminder was blocked. No capture evidence is available for this branch.</p>
              <button
                className="refuse8"
                onClick={() => {
                  block(false);
                  seek(6);
                }}
              >
                Return to review
              </button>
            </div>
          ) : p >= 99 ? (
            <div className="endScreen">
              <CommandCentre captured />
            </div>
          ) : frame >= 0 ? (
            <>
              {wide && (
                <h2>
                  {p < 10 ? (
                    <>
                      One missed renewal. <br />
                      One recovery journey.
                    </>
                  ) : p < 52 ? (
                    p < 49 ? (
                      "How do I recover this?"
                    ) : (
                      "A read-only review could help."
                    )
                  ) : (
                    "Payment captured. Bank match pending."
                  )}
                </h2>
              )}
              {near && <Lens frame={frame} p={p} still={still} />}
            </>
          ) : (
            <Decision p={p} blocked={blocked} toggle={() => block(!blocked)} />
          )}
        </div>
        <div className="filmSteps">
          <div style={{ width: progress + "%" }} />
          {names.map((name, i) => (
            <button
              key={name}
              aria-current={index === i ? "step" : undefined}
              onClick={() => seek(i)}
              aria-label={name}
            >
              <span>{i + 1}</span>
              <b>{name}</b>
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}
