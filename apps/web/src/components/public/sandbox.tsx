"use client";
import Link from "next/link";
import { useState, useEffect } from "react";
import { catalog } from "@/lib/catalog";
import { recommendation, type Condition, evidence } from "@/lib/sample-case";

const examples = [
  [
    "Subscription renewal",
    "₹2,499",
    "Provider-reported insufficient funds",
    "scheduled",
    "Your renewal payment of ₹2,499 is pending. Would you like a payment link?",
  ],
  [
    "Abandoned checkout",
    "₹4,999",
    "Cart open · Order still unpaid",
    "eligible",
    "Would you like to resume your ₹4,999 checkout?",
  ],
  [
    "Overdue invoice",
    "₹50,000",
    "₹20,000 captured · ₹30,000 outstanding",
    "eligible",
    "Our records show a balance of ₹30,000. Do you need the invoice details?",
  ],
  [
    "Expired mandate",
    "₹4,500",
    "No permission for another debit",
    "mandate",
    "Would you like to review a new mandate?",
  ],
  [
    "Failed payment",
    "₹1,299",
    "Insufficient funds · Duplicate attempt prevented",
    "unknown",
    "The ₹1,299 payment is incomplete. Would you like a secure link?",
  ],
  [
    "Payment incident",
    "₹1,850",
    "Synthetic declines rose from 2.2% to 4.8% · Hold retries during the incident",
    "incident",
    "Service has resumed. Would you like to continue your payment?",
  ],
  ["Customer retention", "₹999", "Membership ended by choice", "cancelled", ""],
  ["Financial reconciliation", "₹2,499", "Capture verified · Transfer initiated · Settlement pending", "paid", ""],
] as const;
const firms = [
  "Evergreen Fitness",
  "CloudDesk SaaS",
  "Kaveri Store",
  "BrightPath Education",
  "Atlas B2B Software",
];
export function Sandbox({ initial,embedded=false }: { initial: number;embedded?:boolean }) {
 const Root=embedded?"div":"main"; const Heading=embedded?"h2":"h1";
  const [firm, business] = useState(0),
    [index, select] = useState(initial),
    [step, go] = useState(0),
    [session, restart] = useState(0);
  return (
    <Root id="lab" className="wrap lab">
      <section>
        <small>Demo data · Isolated sandbox</small>
        <Heading>Recovery lab</Heading>
        <p>Choose a fictional case to replay from its initial state. Switching cases resets the current simulation. No account, provider, message or payment is created.</p>
        {!embedded && <div role="group" aria-label="Demo scenarios" className="demoCases">
          {examples.map(([name,amount,,state],i)=><button key={name} aria-pressed={index===i}
            onClick={()=>select(i)}>
            <b>{name}</b>
            <span>{i===2?"₹30,000 open":amount} · {recommendation(state)[0]}</span>
          </button>)}
        </div>}
        <details>
          <summary>Explore sample workspace setup</summary>
          <p>Choose subscription recovery and failed payment recovery for this renewal.</p>
          {step < 3 ? (
            <button className="cta mt-4" onClick={() => go(step + 1)}>
              {["Create workspace", "Connect existing payment provider (read-only)", "Run recovery audit"][step]}
            </button>
          ) : (
            <div className="miniServices">
              {catalog.map((s, i) => (
                <span key={s.slug}>
                  {i < 2 ? "✓ Selected · " : "Preview · "}
                  {s.name}
                </span>
              ))}
            </div>
          )}
          {step === 3 && (
            <p>
              Sample audit · One failed renewal · Provider retry scheduled · No outreach. No services activated.
            </p>
          )}
        </details>
        <div className="split mt-6">
          {[firms, examples.map((e) => e[0])].map((list, i) => (
            <label key={i}>
              {i ? "Scenario" : "Sample business"}
              <select value={i ? index : firm} onChange={(e) => (i ? select : business)(+e.target.value)}>
                {list.map((x, j) => (
                  <option key={x} value={j}>
                    {x}
                  </option>
                ))}
              </select>
            </label>
          ))}
        </div>
        <Run key={[firm, index, session].join("-")} index={index} firm={firm} reset={() => restart(session + 1)} />
      </section>
    </Root>
  );
}
function Run({ index, firm, reset }: { index: number; firm: number; reset: () => void }) {
  const [name, amount, issue, initial, body] = examples[index];
  const [advanced, advance] = useState(false),
    [limit, set] = useState(2),
    [policy, choose] = useState<Condition>("eligible"),
    [decision, decide] = useState(""),
    [response, respond] = useState(""),
    [verified, verify] = useState(false),
    [settled, settle] = useState(false),
    [exception, record] = useState<"refund" | "dispute" | null>(null);
  const base = advanced ? "eligible" : initial;
  const condition = base==="paid" || base==="cancelled" || base==="mandate" ? base : policy !== "eligible" ? policy : limit <= 1 ? "limit" : base;
  const [status, why] = recommendation(condition);
  const renewal = index === 0;
  const balance = index === 2 ? "₹30,000" : amount;
  const waiting = status === "WAIT";
  const publicDemo = process.env.NEXT_PUBLIC_SHOWCASE === "1";
  const query = new URLSearchParams({case:String(index),advanced:String(advanced),cap:String(limit),check:policy}).toString();
  const [gate, setGate] = useState<{key:string; reason:string}|null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState(false);
  useEffect(()=>{
    if(!publicDemo)return;
    const controller=new AbortController();
    fetch("/api/replay?"+query,{signal:controller.signal}).then(async res=>{
      if(!res.ok)throw Error();
      const data=await res.json();
      if(data.demo!==true||data.stage!=="inspect"||!data.reason)throw Error();
      if(!controller.signal.aborted){setFailure(false);setGate({key:query, reason:data.reason})}
    }).catch(()=>{if(!controller.signal.aborted)setFailure(true)});
    return ()=>controller.abort();
  },[publicDemo,query]);
  async function replay(stage:string,apply:()=>void){
    if(!publicDemo){apply();return}
    if(busy||gate?.key!==query)return;
    setBusy(true);
    try{
      const result=await fetch("/api/replay?"+query+"&stage="+stage,{signal:AbortSignal.timeout(12000)});
      if(!result.ok)throw Error();
      const data=await result.json();
      if(data.demo!==true||data.stage!==stage||data.bank_matched!==false||
         data.currency!=="INR"||data.amount_minor!==Number(balance.replace(/[^0-9]/g,""))*100||
         (stage==="approve"&&data.reason!=="REVIEW")||
         (stage==="capture"&&data.captured_minor!==data.amount_minor)||
         (stage==="settle"&&data.settled!==true))throw Error();
      apply();
    }catch{setFailure(true)}finally{setBusy(false)}
  }
  return (
    <div className="split">
      <div>
        <small>
          Simulated · RC-240{index + 1} · {firms[firm]}
        </small>
        <h2>
          {name} · {amount}
        </h2>
        <p>
          {verified ? "Original event · " : ""}
          {issue}
        </p>
        {renewal && <p>Provider event 09:41 IST · Checked {advanced ? "12:30" : "10:05"} IST</p>}
        {advanced && (
          <p>
            {renewal
              ? "Later in sample replay — retry window closed. Future renewals active · This invoice still open."
              : "Status rechecked. Service available. No pending retry or late capture."}
          </p>
        )}
        <h3>Contact policy</h3>
        <label>
          Maximum reminders per week
          <select disabled={!!decision||busy} value={limit} onChange={(e) => set(+e.target.value)}>
            {[0, 1, 2, 3].map((n) => (
              <option key={n}>{n}</option>
            ))}
          </select>
        </label>
        <label>
          Customer and payment checks
          <select disabled={!!decision||busy} value={policy} onChange={(e) => choose(e.target.value as Condition)}>
            <option value="eligible">Consent recorded · No additional exclusions</option>
            <option value="opted-out">Customer opted out</option>
            <option value="paid">Matching capture found</option>
            <option value="cancelled">Voluntary cancellation</option>
            <option value="duplicate">Duplicate attempt</option>
            <option value="disputed">Disputed balance</option>
            <option value="no-consent">No consent</option>
          </select>
        </label>
        <p>One prior contact · Simulated rules only</p>
      </div>
      <div className="panel" aria-live="polite">
        {publicDemo&&<p>{failure?"Simulation unavailable. Reset the case to retry.":gate?.key===query?"Server policy · "+gate.reason:"Checking sample policy…"}</p>}
        <fieldset disabled={publicDemo&&(busy||failure||gate?.key!==query)} style={{minWidth:0,border:0,padding:0}}>
        <small>Demo data · {response === "Decline contact" ? "STOP" : decision || status}</small>
        {!decision ? (
          <>
            <h3>{status === "REVIEW" ? "Review a reminder" : status}</h3>
            <p>{why}</p>
            {waiting && (
              <button className="cta mt-5" onClick={() => advance(true)}>
                {renewal ? "Advance past retry window" : "Recheck provider status"}
              </button>
            )}
            {condition === "mandate" && (
              <p>Renewing a mandate would only authorize future activity. No payment has been collected.</p>
            )}
            {index === 7 && <p>Bank credit not yet matched. Reconciliation remains open.</p>}
            {status === "REVIEW" && (!publicDemo||gate?.key===query&&gate.reason==="REVIEW") && (
              <>
                <blockquote className="my-5 rounded-lg bg-[#edf2e7] p-5">{body}</blockquote>
                <div className="buttons">
                  <button className="cta" onClick={() => replay("approve",()=>decide("Approved"))}>
                    Approve simulation
                  </button>
                  <button className="cta outlineBtn" onClick={() => decide("Rejected")}>
                    Reject
                  </button>
                </div>
              </>
            )}
          </>
        ) : decision === "Rejected" ? (
          <p>Action rejected. No contact or payment recorded.</p>
        ) : !response ? (
          <>
            <h3>Simulated customer response</h3>
            {[
              "Complete payment",
              "Already paid",
              "Decline contact",
              "Payment fails",
              ...(index === 2 ? ["Promise to pay"] : []),
            ].map((o) => (
              <button className="line" key={o} onClick={() => respond(o)}>
                {o} →
              </button>
            ))}
          </>
        ) : response !== "Complete payment" ? (
          <p>
            {
              {
                "Already paid": "Claim awaiting evidence. Pause reminders and investigate.",
                "Decline contact": "Opt-out recorded. Stop contact.",
                "Payment fails": "No capture found. Balance remains open.",
                "Promise to pay": "A promise is not a receipt. ₹30,000 remains outstanding.",
              }[response]
            }
          </p>
        ) : !verified ? (
          <>
            <h3>Customer view · Sample link</h3>
            <p>Hosted checkout preview · {balance}. Payment pending. No payment credentials required.</p>
            <button className="cta mt-4" onClick={() => replay("capture",()=>verify(true))}>
              Simulate provider confirmation
            </button>
          </>
        ) : (
          <>
            <h3>Matched capture · {balance}</h3>
            <p>
              {settled ? "Provider settlement confirmed · SIM-ST-240" + (index + 1) : "Transfer initiated"} · Bank
              credit not yet matched. Reconciliation remains open.
            </p>
            {!settled && !exception && (
              <button className="link" onClick={() => replay("settle",()=>settle(true))}>
                Simulate settlement confirmation
              </button>
            )}
            <details>
              <summary>Inspect sample receipt</summary>
              <p>
                SIM-240{index + 1} · INR · 12:44 IST · {balance} captured
                {index === 2 ? " · Total paid ₹50,000 · Balance ₹0" : ""}
              </p>
              {renewal &&
                evidence.map(([title, t, source]) => (
                  <div className="line" key={t}>
                    {t} · {title} · {source}
                  </div>
                ))}
            </details>
          </>
        )}
        {(index === 7 || verified) && (
          <div className="exception8">
            <h3>Post-payment evidence</h3>
            {exception === "refund" ? (
              <p>
                Full refund confirmed · {balance} returned against the capture. Net retained ₹0 on this payment.
                Reconcile the refund separately.
              </p>
            ) : exception === "dispute" ? (
              <p>
                Dispute opened · {balance} under review. No loss or recovery attributed pending resolution. Hold
                contact.
              </p>
            ) : (
              <>
                <button className="line" onClick={() => replay("refund",()=>record("refund"))}>
                  Simulate full refund
                </button>
                <button className="line" onClick={() => replay("dispute",()=>record("dispute"))}>
                  Simulate dispute
                </button>
              </>
            )}
          </div>
        )}
        <details className="decisionLog" open>
          <summary>Decision trace · Simulated IST</summary>
          <ol>
            <li>09:41 · {issue}</li>
            {advanced && <li>12:30 · Rechecked unpaid status · No pending retry</li>}
            <li>{advanced?"12:31":"10:05"} · {condition.toUpperCase()} · {why}</li>
            {decision && <li>12:35 · Merchant reviewer · {decision}</li>}
            {decision==="Approved" && <li>12:36 · Reminder simulated · No delivery</li>}
            {response && <li>12:40 · Customer · {response}</li>}
            {verified && <li>12:44 · Provider capture · {balance}</li>}
            {settled && <li>13:15 · Provider settlement confirmed</li>}
            {exception && <li>14:20 · {exception} · Reconcile separately</li>}
            {(verified||index===7)&&<li>Bank credit unmatched</li>}
          </ol>
        </details>
        </fieldset><button className="link mt-6" onClick={reset}>
          Reset case
        </button>
        <Link className="link ml-6" href="/welcome">
          Exit sample
        </Link>
      </div>
    </div>
  );
}
