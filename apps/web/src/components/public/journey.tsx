"use client";
import Link from "next/link";
import { useState, useEffect, useRef } from "react";
import { ArrowRight, Check, Clock, Pause, Play } from "lucide-react";
import { evidence, recommendation, type Condition } from "@/lib/sample-case";

const requests: (Condition | "captured" | "unmatched")[] = [
  "eligible",
  "scheduled",
  "opted-out",
  "duplicate",
  "cancelled",
  "paid",
  "disputed",
  "no-consent",
  "unknown",
  "limit",
  "captured",
  "unmatched",
];
const scripts = [
  [
    "Hinglish",
    "hi",
    "Namaste! Aapki gym membership renewal payment pending hai. Kya aap payment link receive karna chahenge?",
  ],
  [
    "English",
    "en",
    "Hello! Your membership renewal payment is pending. Would you like to receive a payment link?",
  ],
  [
    "हिन्दी",
    "hi",
    "नमस्ते! आपकी सदस्यता के नवीनीकरण का भुगतान बाकी है। क्या आप भुगतान का लिंक प्राप्त करना चाहेंगे?",
  ],
  ["తెలుగు", "te", "నమస్కారం! మీ సభ్యత్వ పునరుద్ధరణ చెల్లింపు పెండింగ్‌లో ఉంది. మీకు చెల్లింపు లింక్ కావాలా?"],
];
export function Voice({ compact = false }: { compact?: boolean }) {
  const [language, change] = useState(0),
    [state, set] = useState("Idle"),
    [consent, allow] = useState(true);
  const current = useRef<SpeechSynthesisUtterance | null>(null);
  function clear() {
    if (current.current) {
      current.current = null;
      window.speechSynthesis.cancel();
    }
    set("Idle");
  }
  useEffect(
    () => () => {
      if (current.current) window.speechSynthesis.cancel();
    },
    [],
  );
  function play() {
    if (state === "Playing") {
      speechSynthesis.pause();
      set("Paused");
      return;
    }
    if (state === "Paused") {
      speechSynthesis.resume();
      set("Playing");
      return;
    }
    const engine = window.speechSynthesis;
    const voices = engine?.getVoices().filter((v) => v.localService) ?? [];
    const matching = (locale: string) =>
      voices.find((v) => v.lang.toLowerCase().replace("_", "-").startsWith(locale));
    const voice =
      language === 0 ? (matching("en-in") ?? matching("hi") ?? matching("en")) : matching(scripts[language][1]);
    if (!voice) {
      set("No local voice for this language. Read the transcript below.");
      return;
    }
    const u = new SpeechSynthesisUtterance(scripts[language][2]);
    u.rate = 0.93;
    current.current = u;
    u.voice = voice;
    u.lang = voice.lang;
    u.onend = () => {
      if (current.current === u) clear();
    };
    u.onerror = () => {
      if (current.current === u) set("Audio unavailable. Read the transcript below.");
    };
    engine.resume();
    engine.speak(u);
    set("Playing");
  }
  if (compact)
    return (
      <div className="listen">
        <button onClick={play}>
          {state === "Playing" ? "Pause" : state === "Paused" ? "Resume" : "Preview Hinglish"} · No call placed
        </button>
        <p role="status">{state === "Idle" ? scripts[0][2] : state}</p>
      </div>
    );
  return (
    <section id="voice" className="voice">
      <div className="wrap">
        <div>
          <h2>Conversation with consent.</h2>
          <p>
            Hear a reminder using an installed device voice. This sample has permission for one contact. An opt-out
            stops playback.
          </p>
          <button
            className="link"
            onClick={() => {
              clear();
              allow(!consent);
            }}
          >
            {consent ? "Simulate opt-out" : "Reset consent example"}
          </button>
        </div>
        <div className="audioBox">
          <small>Synthetic voice preview · No call placed</small>
          <div className="languages">
            {scripts.map(([title], i) => (
              <button
                key={title}
                aria-pressed={language === i}
                onClick={() => {
                  clear();
                  change(i);
                }}
              >
                {title}
              </button>
            ))}
          </div>
          {consent ? (
            <>
              <div className="wave">
                <button
                  onClick={play}
                  aria-label={state === "Playing" ? "Pause voice preview" : "Play voice preview"}
                >
                  {state === "Playing" ? <Pause /> : <Play />}
                </button>
                {Array.from({ length: 45 }, (_, i) => (
                  <i
                    aria-hidden
                    key={i}
                    style={{
                      height: 6 + Math.round(Math.abs(Math.sin(i * 4) * Math.cos(i * 0.19)) * 30),
                      animationDelay: (-i / 10).toFixed(1) + "s",
                      animationPlayState: state === "Playing" ? "running" : "paused",
                    }}
                  />
                ))}
              </div>
              <span role="status">{state !== "Idle" && state}</span>
              <p lang={language ? scripts[language][1] : "hi-Latn"}>{scripts[language][2]}</p>
            </>
          ) : (
            <p>STOP · Opt-out recorded. No contact permitted.</p>
          )}
        </div>
      </div>
    </section>
  );
}
export function Evidence() {
  const [choice, set] = useState<(typeof requests)[number]>("eligible"),
    [event, inspect] = useState(6);
  const [decision, why] =
    choice === "captured"
      ? ["VERIFY", "Capture confirmed. Await the provider transfer."]
      : choice === "unmatched"
        ? ["RECONCILE", "Investigate the outstanding bank credit. Do not request payment again."]
        : recommendation(choice);
  return (
    <section className="wrap evidence">
      <div>
        <small>Sample data · RC-2401</small>
        <h2>Evidence, not assumptions.</h2>
        <p>Change the sample conditions to see when recovery must wait or stop.</p>
        <label>
          Case condition
          <select
            value={choice}
            onChange={(e) => {
              set(e.target.value as Condition);
              inspect(e.target.value === "captured" ? 4 : 6);
            }}
          >
            {requests.map((x, i) => (
              <option key={x} value={x}>
                {
                  [
                    "Eligible after retry window",
                    "Provider retry scheduled",
                    "Customer opted out",
                    "Duplicate attempt",
                    "Cancelled",
                    "Already paid",
                    "Disputed",
                    "Missing consent",
                    "Unknown payment status",
                    "Contact limit reached",
                    "Capture confirmed",
                    "Unmatched bank credit",
                  ][i]
                }
              </option>
            ))}
          </select>
        </label>
        <b>{decision}</b>
        <p>{why}</p>
      </div>
      <div className="records">
        {["eligible", "captured", "unmatched"].includes(choice) ? (
          <>
            <small>Approved branch · ₹2,499</small>
            {evidence.slice(0, choice === "captured" ? 5 : 7).map(([title, time], i) => (
              <button key={time} aria-pressed={event === i} onClick={() => inspect(i)}>
                {i === 4 ? <Check /> : <Clock />}
                {title}
                <time>{time} IST</time>
              </button>
            ))}
            <p aria-live="polite">
              <b>{evidence[event][2]}</b>
              <br />
              {evidence[event][3]}
            </p>
          </>
        ) : (
          <>
            <small>Case RC-2401 · ₹2,499</small>
            <h3>{decision}</h3>
            <p>No new action. No additional recovery attributed.</p>
          </>
        )}
        <Link href="/welcome/demo">
          Replay sample <ArrowRight />
        </Link>
      </div>
    </section>
  );
}
