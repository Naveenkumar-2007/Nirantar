export function BrandMark({ className = "size-6" }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 38" className={className} aria-hidden="true" fill="none">
      <path fill="currentColor" d="M1 33 10 7q2-6 7-3l10 17 5-17h7l-8 27q-2 6-7 3L13 16 8 33Z"/>
      <path fill="#41d4c1" d="m13 16-5 17H1L10 7Z"/>
    </svg>
  );
}

export function Wordmark({ className = "" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 font-semibold tracking-tight ${className}`}>
      <BrandMark className="size-6 text-primary" />
      Nirantar
    </span>
  );
}
