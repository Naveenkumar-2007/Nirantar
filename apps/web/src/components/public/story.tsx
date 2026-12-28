"use client";
import { useState } from "react";
const views = [
  ["Overview", "Failed renewals", "₹2,499", "Verified captures", "₹0"],
  ["Recovery centre", "Asha Rao", "₹2,499", "Insufficient funds", "Check retry schedule"],
  ["Services", "Subscriptions", "Review first", "Payment health", "Observe"],
  ["Approvals", "WhatsApp reminder", "Pending", "Contact permission", "Confirmed"],
  ["Conversations", "Asha Rao", "Delivered", "Can I pay tomorrow?", "Awaiting review"],
  ["Reports", "Capture matched", "₹2,499", "Bank credit", "Pending"],
];
export function Preview({ initial = 0 }: { initial?: number }) {
  const [tab, set] = useState(initial);
  const [title, a, b, c, d] = views[tab];
  return (
    <div>
      <div className="buttons">
        {views.map(([v], i) => (
          <button className="chip" key={v} aria-pressed={i === tab} onClick={() => set(i)}>
            {v}
          </button>
        ))}
      </div>
      <div className="panel" key={title}>
        <small>Sample data · Elevate Fitness</small>
        <h3>{title}</h3>
        <div className="line">
          {a}
          <b>{b}</b>
        </div>
        <div className="line">
          {c}
          <b>{d}</b>
        </div>
      </div>
    </div>
  );
}
