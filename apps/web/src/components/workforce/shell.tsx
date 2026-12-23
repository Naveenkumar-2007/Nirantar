"use client";
import Link from "next/link";
import { ArrowUpRight, Menu, X } from "lucide-react";
import { useState } from "react";
import { nav, root } from "./story";

export function Logo() {
  return (
    <Link className="wf-logo" href={root}>
      <svg width="35" height="36" viewBox="0 0 40 38" fill="none" aria-hidden="true">
        <path fill="#6230c7" d="M1 33 10 7q2-6 7-3l10 17 5-17h7l-8 27q-2 6-7 3L13 16 8 33Z" />
        <path fill="#a27dfa" d="m13 16-5 17H1L10 7Z" />
      </svg>
      Nirantar
    </Link>
  );
}
export function Header() {
  const [open, setOpen] = useState(false);
  return (
    <header
      className="wf-nav"
      onKeyDown={(e) => {
        if (e.key === "Escape") setOpen(false);
      }}
    >
      <Logo />
      <nav id="workforce-menu" aria-label="Main" data-open={open}>
        {Object.entries(nav).map(([href, title]) => (
          <Link key={href} onClick={() => setOpen(false)} href={root + "/" + href}>
            {title}
          </Link>
        ))}
        <Link className="wf-small" href="/login">
          Sign In
        </Link>
      </nav>
      <div className="wf-actions">
        <Link className="wf-large" href="/login">
          Sign In
        </Link>
        <Link className="wf-primary" href={root + "/demo"}>
          Try Demo <ArrowUpRight size={16} />
        </Link>
        <button
          className="wf-small"
          aria-label="Navigation"
          aria-controls="workforce-menu"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? <X /> : <Menu />}
        </button>
      </div>
    </header>
  );
}
export function Footer() {
  return (
    <footer className="wf-foot">
      <Logo />
      <nav aria-label="Footer">
        {Object.entries({
          ...nav,
          docs: "How it works",
          health: "Payment health",
          intelligence: "ML models",
          api: "API reference",
          about: "About",
          contact: "Contact",
          privacy: "Privacy",
          terms: "Terms",
        }).map(([key, title]) => (
          <Link key={key} href={root + "/" + key}>
            {title}
          </Link>
        ))}
        <Link href="/">Open the console</Link>
      </nav>
    </footer>
  );
}
