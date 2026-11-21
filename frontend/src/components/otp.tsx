"use client";

import { useEffect, useRef } from "react";
import { cx } from "./ui";

/**
 * Saisie d'un code à 6 chiffres.
 * La valeur courante est tenue dans une ref mise à jour à chaque frappe : une saisie rapide (ou l'autoremplissage
 * SMS « one-time-code ») ne perd aucun chiffre même si React n'a pas encore re-rendu entre deux événements.
 */
export function OtpInput({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const refs = useRef<(HTMLInputElement | null)[]>([]);
  const cur = useRef(value);
  useEffect(() => { cur.current = value; }, [value]);
  const digits = value.padEnd(6, " ").slice(0, 6).split("");

  function write(from: number, chars: string) {
    const arr = cur.current.padEnd(6, " ").slice(0, 6).split("");
    let i = from;
    for (const c of chars) {
      if (i > 5) break;
      arr[i++] = c;
    }
    const next = arr.join("").replace(/\s+$/, "");
    cur.current = next;
    onChange(next);
    refs.current[Math.min(i, 5)]?.focus();
  }

  return (
    <div className="flex justify-between gap-2" onPaste={(e) => { const t = e.clipboardData.getData("text").replace(/\D/g, "").slice(0, 6); if (t) { e.preventDefault(); cur.current = ""; write(0, t); } }}>
      {digits.map((d, i) => (
        <input
          key={i}
          ref={(el) => { refs.current[i] = el; }}
          inputMode="numeric"
          autoComplete={i === 0 ? "one-time-code" : "off"}
          value={d.trim()}
          aria-label={`Chiffre ${i + 1}`}
          onChange={(e) => {
            const chars = e.target.value.replace(/\D/g, "");
            if (!chars) {
              const arr = cur.current.padEnd(6, " ").split("");
              arr[i] = " ";
              cur.current = arr.join("").replace(/\s+$/, "");
              onChange(cur.current);
              return;
            }
            // un seul caractère saisi : on garde le dernier ; plusieurs (autoremplissage) : on les répartit
            write(i, d.trim() && chars.length === 2 ? chars.replace(d.trim(), "") || chars.slice(-1) : chars);
          }}
          onKeyDown={(e) => { if (e.key === "Backspace" && !d.trim() && i > 0) refs.current[i - 1]?.focus(); }}
          onFocus={(e) => e.target.select()}
          className={cx("h-14 w-full rounded-2xl border-2 bg-white text-center font-display text-2xl font-bold text-ink-950 transition focus:border-brand-500 focus:shadow-glow focus:outline-none", d.trim() ? "border-brand-300" : "border-ink-200")}
        />
      ))}
    </div>
  );
}
