"use client";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="rounded-xl border border-border bg-card p-6">
      <h2 className="text-base font-semibold">Couldn&apos;t load this page</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        The workspace couldn&apos;t load. Check your connection and business access. Before repeating a payment action, review its latest status.
      </p>
      {error.digest && <p className="mt-3 text-xs">Support reference {error.digest}</p>}
      <button onClick={reset} className="mt-4 rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-primary-foreground">
        Try again
      </button>
    </div>
  );
}
