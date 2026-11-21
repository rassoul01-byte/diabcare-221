"use client";

import { useRef } from "react";
import { cx } from "./ui";

export function OtpInput({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const refs = useRef<(HTMLInputElement | null)[]>([]);
  const digits = value.padEnd(6, " ").slice(0, 6).split("");
  return (
    <div className="flex justify-between gap-2" onPaste={(e) => { const t = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, 6); if (t) { onChange(t); e.preventDefault(); } }}>
      {digits.map((d, i) => (
        <input
          key={i}
          ref={(el) => { refs.current[i] = el; }}
          inputMode="numeric"
          autoComplete={i === 0 ? "one-time-code" : "off"}
          maxLength={1}
          value={d.trim()}
          aria-label={`Chiffre ${i + 1}`}
          onChange={(e) => {
            const c = e.target.value.replace(/\D/g, "").slice(-1);
            const arr = value.padEnd(6, " ").split("");
            arr[i] = c || " ";
            onChange(arr.join("").replace(/\s+$/, ""));
            if (c && i < 5) refs.current[i + 1]?.focus();
          }}
          onKeyDown={(e) => { if (e.key === "Backspace" && !d.trim() && i > 0) refs.current[i - 1]?.focus(); }}
          className={cx("h-14 w-full rounded-2xl border-2 bg-white text-center font-display text-2xl font-bold text-ink-950 transition focus:border-brand-500 focus:shadow-glow focus:outline-none", d.trim() ? "border-brand-300" : "border-ink-200")}
        />
      ))}
    </div>
  );
}
