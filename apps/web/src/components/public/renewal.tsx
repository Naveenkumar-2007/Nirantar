"use client";

import { useState } from "react";
import Image from "next/image";
import Link from "next/link";
import { ArrowLeft, ArrowRight } from "lucide-react";

const chapters = [
  ["Renewal", "A renewal comes due.", "The owner of Evergreen Fitness checks the monthly billing run. The member is active. That alone doesn’t tell us whether the invoice is paid.", "Processing", "27 Dec 2026 · Monthly renewal"],
  ["Decline", "The invoice stays open.", "The provider reports insufficient funds. A retry is already scheduled. Wait for the provider’s result without a new debit or message.", "Unpaid", "Retry scheduled · No outreach"],
  ["Review", "A reminder needs permission.", "The retry window closes with no capture. Check the latest balance, contact limits, consent and prior attempts. A reviewer can reject the reminder.", "Review first", "No duplicate attempt · No new debit"],
  ["Evidence", "What reached the bank?", "In the approved example the customer completes payment. A provider event confirms capture. Follow the transfer until separate bank evidence arrives.", "Captured", "Transfer initiated · Bank match pending"],
];

export function Renewal() {
  const [step, setStep] = useState(0);
  const [blocked, setBlocked] = useState(false);
  const [, headline, narrative, status, evidence] = chapters[step];
  const stopped = step === 2 && blocked;
  return (
    <section id="journey" aria-label="Evergreen Fitness renewal story" className="caseStory">
      <div className="wrap">
        <div className="storyTitle"><span>Illustrated story · Fictional business</span><a href="#services">Skip story ↓</a></div>
        <h2>One missed renewal. One careful decision.</h2>
        <div className="caseScene">
          <Image src="/welcome/office.webp" alt="A panda business owner reviewing a failed renewal at his office desk" width={1600} height={900} unoptimized />
          <div className="caseChapter">
            <small>Evergreen Fitness · {step + 1} / 4</small>
            <div aria-live="polite">
              <h3>{headline}</h3>
              <p>{narrative}</p>
              <div className="caseBill">
                <b>EF-2401 · ₹2,499</b><strong>{stopped ? "Blocked" : status}</strong>
                <span>{stopped ? "Opted out · No reminder permitted" : evidence}</span>
              </div>
            </div>
            {step === 2 && <label><input type="checkbox" checked={blocked} onChange={e=>setBlocked(e.target.checked)} /> Customer opted out</label>}
            <div className="storyMove">
              <button aria-label="Previous event" disabled={!step} onClick={()=>setStep(step-1)}><ArrowLeft size={18}/></button>
              {stopped ? <button onClick={()=>{setStep(0);setBlocked(false)}}>Restart story</button> :
               step < 3 ? <button onClick={()=>setStep(step+1)}>{step===2?"Follow approved example":chapters[step+1][0]} <ArrowRight size={17}/></button> :
               <Link href="/welcome/demo?scenario=0">Try the renewal <ArrowRight size={17}/></Link>}
            </div>
          </div>
        </div>
        <details><summary>Read the full billing timeline</summary>
          <p>Strength &amp; Wellness Monthly · Member EF-1024 · Card ending 4242 · Last payment 27 Nov 2026 · Next renewal 27 Jan 2027</p>
          <ol>{chapters.map(([name,,body])=><li key={name}><b>{name}</b> · {body}</li>)}</ol>
        </details>
        <Link href="#lab">Try this renewal in the Recovery Lab →</Link>
      </div>
    </section>
  );
}
