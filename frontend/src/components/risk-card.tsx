"use client";

import { BrainCircuit, TrendingDown, TrendingUp } from "lucide-react";
import { dateTimeFr, label } from "@/lib/format";
import { Badge, Card, cx, niveauTone } from "./ui";

export function RiskCard({ prediction, compact }: { prediction: any; compact?: boolean }) {
  if (!prediction) return null;
  const score = Number(prediction.score);
  const color = prediction.niveau === "ELEVE" ? "#e11d48" : prediction.niveau === "MODERE" ? "#f59e0b" : "#10b98a";
  const facteurs = (prediction.facteurs || []).slice(0, compact ? 3 : 6);
  return (
    <Card className="overflow-hidden">
      <div className="flex items-center gap-4 p-5">
        <div className="relative grid h-16 w-16 shrink-0 place-items-center rounded-3xl" style={{ background: `${color}14`, color }}>
          <BrainCircuit className="h-8 w-8" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-[13px] font-semibold text-ink-500">Risque de déséquilibre à 30 jours</p>
          <div className="mt-0.5 flex items-center gap-2">
            <span className="font-display text-2xl font-extrabold" style={{ color }}>{label("niveau", prediction.niveau)}</span>
            <Badge tone={niveauTone[prediction.niveau]}>score {score.toFixed(2).replace(".", ",")}</Badge>
          </div>
          <div className="mt-2 h-2 overflow-hidden rounded-full bg-gradient-to-r from-brand-200 via-amber-200 to-rose-300">
            <div className="h-full rounded-full border-r-[3px] border-ink-900 bg-transparent" style={{ width: `${score * 100}%` }} />
          </div>
        </div>
      </div>
      {facteurs.length > 0 && (
        <ul className="space-y-2 border-t border-ink-100 px-5 py-4">
          {facteurs.map((f: any) => (
            <li key={f.variable} className="flex items-center gap-2.5 text-sm">
              <span className={cx("grid h-6 w-6 shrink-0 place-items-center rounded-lg", f.sens === "hausse" ? "bg-rose-50 text-rose-600" : "bg-brand-50 text-brand-700")}>
                {f.sens === "hausse" ? <TrendingUp className="h-3.5 w-3.5" /> : <TrendingDown className="h-3.5 w-3.5" />}
              </span>
              <span className="text-ink-700 first-letter:uppercase">{f.explication}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="bg-ink-50 px-5 py-2.5 text-xs text-ink-500">Calculé {dateTimeFr(prediction.calculee_le)} · Aide au suivi : ne remplace pas un avis médical.</p>
    </Card>
  );
}
