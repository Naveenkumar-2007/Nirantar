"use client";
import Link from "next/link";
import { useState } from "react";
import { ArrowRight, ChevronDown, Menu, X } from "lucide-react";

import { catalog, industries, solution, product } from "@/lib/catalog";

const groups: Record<string, string[][]> = {
  Products: catalog.map((s) => [s.name, product(s.slug)]),
  Solutions: industries.map(([slug, title]) => [title, solution(slug)]),
  Integrations: [],
  Developers: [
    ["Quickstart", "/welcome/docs"],
    ["API reference", "/welcome/api"],
    ["Webhook events", "/welcome/api#events"],
    ["Sandbox", "/welcome/demo"],
  ],
  Pricing: [],
  Resources: [
    ["Panda story · Evergreen Fitness", "/welcome#journey"],
    ["Recovery Lab", "/welcome/demo"],
    ["Security & trust", "/welcome/security"],
    ["About Nirantar", "/welcome/about"],
    ["Recovery audit", "/welcome/contact"],
  ],
};
function Logo() {
  return (
    <Link className="logo" href="/welcome">
      nirantar.
    </Link>
  );
}
export function Header() {
  const [menu, set] = useState(""),
    [mobile, toggle] = useState(false);
  function close() {
    set("");
    toggle(false);
  }
  return (
    <header
      onKeyDown={(e) => {
        if (e.key === "Escape") close();
      }}
      onBlur={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget)) close();
      }}
      onClick={(e) => {
        if ((e.target as Element).closest("a")) close();
      }}
    >
      <div className="wrap bar">
        <Logo />
        <nav className={mobile ? "expand" : ""} aria-label="Main">
          {Object.entries(groups).map(([name, links]) =>
            links.length ? (
              <div key={name}>
                <button aria-expanded={menu === name} onClick={() => set(menu === name ? "" : name)}>
                  {name}
                  <ChevronDown size={14} />
                </button>
                {menu === name && (
                  <div className="fly">
                    {links.map(([title, url]) => (
                      <Link key={url} href={url}>
                        {title}
                        <ArrowRight size={15} />
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <Link href={product(name.toLowerCase())} key={name}>
                {name}
              </Link>
            ),
          )}
          {mobile && <Link href="/welcome/demo">Try interactive demo →</Link>}
        </nav>
        <Link className="signin" href="/login">
          Sign in
        </Link>
        <Link className="cta topdemo" href="/welcome/demo">
          Try demo <ArrowRight size={16} />
        </Link>
        <button className="mobile" aria-label="Navigation" aria-expanded={mobile} onClick={() => toggle(!mobile)}>
          {mobile ? <X /> : <Menu />}
        </button>
      </div>
    </header>
  );
}
export function Footer() {
  return (
    <footer>
      <div className="wrap bar">
        <Logo />
        {["product", "solutions", "docs", "contact", "privacy", "terms"].map((p) => (
          <Link className="capitalize" key={p} href={product(p)}>
            {p === "docs" ? "Developers" : p === "contact" ? "Support" : p}
          </Link>
        ))}
        <Link href="/welcome/contact">Contact</Link>
      </div>
      <p className="wrap">
        Public demo available · Live payment sources require verification. Voice is preview only.
      </p>
    </footer>
  );
}
