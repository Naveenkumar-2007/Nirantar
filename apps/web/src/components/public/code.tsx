"use client";
import { useState } from "react";
export function Code({ value }: { value: string }) {
  const [label, set] = useState("Copy");
  return (
    <div className="my-4 rounded-xl bg-[#0b1e40] p-5 text-white">
      <button
        className="mb-2 text-sm"
        onClick={async () => {
          try {
            await navigator.clipboard.writeText(value);
            set("Copied");
          } catch {
            set("Select the text to copy");
          }
        }}
      >
        {label}
      </button>
      <pre className="overflow-auto text-sm">
        <code>
          {value.split(/("[^"]*"|curl|true|false)/g).map((v, i) => (
            <span key={i} className={i % 2 ? "text-emerald-300" : ""}>
              {v}
            </span>
          ))}
        </code>
      </pre>
    </div>
  );
}
