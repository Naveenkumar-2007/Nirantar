"use client";
import { useEffect, useState } from "react";
import { outcomes, scenarios, simulate, type Outcome } from "./simulation";
import { ArrowRight, Check, RotateCcw } from "lucide-react";
import { Stat } from "@/components/kit";
export function Demo({ summary = false }: { summary?: boolean }) {
  const [scenario, select] = useState(0);
  const [outcome, setOutcome] = useState<Outcome>(outcomes[0]);
  const [approved, approve] = useState(false);
  const [tab, setTab] = useState(0);
  const events = simulate(scenario, outcome, approved);
  const [progress, setProgress] = useState(summary ? events.length : 0);
  const visible = events.slice(0, progress);
  const paid = visible.some((item) => item.verified);
  const running = progress > 0 && progress < events.length;
  const waiting = !approved && visible.at(-1)?.label === "Waiting for approval";
  const [selected, inspect] = useState<number | null>(null);
  const current = visible[selected ?? visible.length - 1];
  useEffect(() => {
    if (!running) return;
    const timer = setTimeout(() => setProgress((p) => p + 1), 850);
    return () => clearTimeout(timer);
  }, [running, progress]);
  function reset() {
    setProgress(0);
    approve(false);
    inspect(null);
    setTab(0);
  }
  return (
    <div className="wf-demo">
      <div className="wf-row">
        <strong>Elevate Fitness</strong>
        <span className="wf-label">Demo data · Isolated</span>
      </div>
      {!summary && (
        <div className="wf-controls">
          <label>
            Scenario
            <select
              value={scenario}
              onChange={(e) => {
                reset();
                select(+e.target.value);
              }}
            >
              {scenarios.map(([name], i) => (
                <option value={i} key={name}>
                  {name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Outcome
            <select
              value={outcome}
              onChange={(e) => {
                reset();
                setOutcome(e.target.value as Outcome);
              }}
            >
              {outcomes.map((o) => (
                <option key={o}>{o}</option>
              ))}
            </select>
          </label>
          {progress === 0 ? (
            <button className="wf-primary" onClick={() => setProgress(1)}>
              Run simulation <ArrowRight size={16} />
            </button>
          ) : (
            <button className="wf-secondary" onClick={reset}>
              <RotateCcw size={14} /> Reset
            </button>
          )}
        </div>
      )}
      <div className="wf-kpis">
        {["At risk", "Pending", "Verified capture"].map((label, i) => (
          <Stat
            key={label}
            label={label}
            value={(paid ? 2 : running || waiting ? 1 : 0) === i ? "₹2,499" : "₹0"}
          />
        ))}
      </div>
      <div className="wf-tabs">
        {["Case EF-2499", "Agent activity", "Audit history"].map((name, i) => (
          <button key={name} aria-pressed={tab === i} onClick={() => setTab(i)}>
            {name}
          </button>
        ))}
      </div>
      <div aria-live="polite" className="wf-detail">
        {tab === 0 ? (
          <>
            <h3>{current?.label ?? scenarios[scenario][1]}</h3>
            <p>
              {current?.detail ??
                "Choose an outcome and run the case. No money moves and no messages leave this browser."}
            </p>
          </>
        ) : visible.length ? (
          <ol>
            {visible.map((event, i) =>
              tab === 1 && ["Gateway", "Member"].includes(event.owner) ? null : (
                <li key={i}>
                  <button
                    onClick={() => {
                      inspect(i);
                      setTab(0);
                    }}
                  >
                    <Check size={13} />
                    {event.owner} · {event.label}
                  </button>
                </li>
              ),
            )}
          </ol>
        ) : (
          <p>Run the simulation to inspect events.</p>
        )}
        {waiting && (
          <button
            className="wf-primary"
            onClick={() => {
              approve(true);
              inspect(null);
              setProgress((p) => p + 1);
            }}
          >
            Simulate approval
          </button>
        )}
        {selected !== null && <button onClick={() => inspect(null)}>Return to latest event →</button>}
      </div>
      <small>{running ? "Simulation running…" : "Simulated events · No live funds or customer contact"}</small>
    </div>
  );
}
