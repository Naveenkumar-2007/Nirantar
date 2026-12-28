"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { catalog } from "@/lib/catalog";
import { Button } from "@/components/ui/button";
const steps = [
  "Choose services",
  "Connect infrastructure",
  "Read-only audit",
  "Business policies",
  "Preview recovery",
  "Activation review",
];
export function Plan({ scope }: { scope: string | null }) {
  const key = scope ? "focus.setup." + scope : null;
  const [selected, set] = useState<string[]>([]),
    [step, go] = useState(0);
  useEffect(() => {
    if (!key) return;
    try {
      const raw = sessionStorage.getItem(key);
      if (!raw) return;
      const saved = JSON.parse(raw);
      if (
        Array.isArray(saved.services) &&
        Number.isInteger(saved.step) &&
        saved.step >= 0 &&
        saved.step < steps.length
      ) {
        const services = catalog.filter((x) => saved.services.includes(x.slug)).map((x) => x.slug);
        if (services.length) {
          const timer = window.setTimeout(() => {
            set(services);
            go(saved.step);
          }, 0);
          return () => window.clearTimeout(timer);
        }
      }
    } catch {
      /* Storage is optional. */
    }
  }, [key]);
  function save(next: number, services: string[]) {
    try {
      if (key) sessionStorage.setItem(key, JSON.stringify({ step: next, services }));
    } catch {
      /* private browsing */
    }
    set(services);
    go(next);
  }
  const chosen = catalog.filter((s) => selected.includes(s.slug));
  return (
    <section className="mb-6 rounded-xl border bg-card p-6">
      <div className="text-xs text-muted-foreground">
        Step {step + 2} of 7 · Planning only · {key ? "Resume in this tab" : "Changes stay on this page"}
      </div>
      <h2 className="my-3 text-xl font-semibold">{steps[step]}</h2>
      {step === 0 ? (
        <div className="grid gap-3 text-sm sm:grid-cols-2">
          {catalog.map((s) => (
            <label key={s.slug}>
              <input
                className="mr-2"
                type="checkbox"
                checked={selected.includes(s.slug)}
                onChange={(e) =>
                  save(step, e.target.checked ? [...selected, s.slug] : selected.filter((x) => x !== s.slug))
                }
              />
              {s.name}
            </label>
          ))}
        </div>
      ) : (
        <>
          <p className="mb-3 text-sm">
            {
              [
                "",
                "Confirm the data sources below. Import only authorized history.",
                "Inspect verified failures without contacting customers.",
                "Review channel capacity, contact restrictions, approval limits and holdouts.",
                "Check policy blocks and unresolved cases. Preview eligible items before launching a batch.",
                "Observe is the starting point for this plan. Review first uses explicit batch previews where supported. Automatic activation by service is unavailable. This plan does not change existing automation.",
              ][step]
            }
          </p>
          {chosen.map((s) => (
            <div key={s.slug} className="border-t py-3 text-sm">
              {s.name} · {[s.issue, s.needs, s.check, s.action, s.metric, "Observe"][step]}{" "}
              {step === 5 && (
                <Link className="text-primary underline" href={"/services/" + s.slug}>
                  Manage
                </Link>
              )}
            </div>
          ))}
          {step === 4 && !chosen.some((s) => s.href === "/recovery") ? (
            <p className="text-sm">Use the individual workspaces in the next step to review these services.</p>
          ) : (
            step < 5 && (
              <Link
                target="_blank"
                rel="noopener"
                className="text-sm text-primary underline"
                href={["", "/setup", "/reports", "/automations", "/recovery"][step]}
              >
                Open {steps[step].toLowerCase()} in a new tab ↗
              </Link>
            )
          )}
        </>
      )}
      <div className="mt-5 flex gap-3">
        {step > 0 && (
          <Button variant="outline" onClick={() => save(step - 1, selected)}>
            Back
          </Button>
        )}
        {step < 5 ? (
          <Button disabled={!selected.length} onClick={() => save(step + 1, selected)}>
            Continue
          </Button>
        ) : (
          <Button asChild>
            <Link href="/" onClick={() => save(0, [])}>
              Open Recovery Command Centre
            </Link>
          </Button>
        )}
      </div>
    </section>
  );
}
