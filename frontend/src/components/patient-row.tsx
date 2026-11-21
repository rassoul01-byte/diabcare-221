"use client";

import { AlertOctagon, ChevronRight } from "lucide-react";
import Link from "next/link";
import { glyZone, label, num, relative, zoneColor } from "@/lib/format";
import { Avatar, Badge, cx, niveauTone } from "./ui";

export function PatientRow({ p }: { p: any }) {
  const g = p.derniere_glycemie;
  const z = g ? glyZone(Number(g.valeur_g_l)) : null;
  return (
    <Link href={`/pro/patients/${p.id_patient}`} className={cx("group flex items-center gap-4 rounded-2xl px-4 py-3.5 transition hover:bg-ink-50", p.alertes_critiques > 0 && "bg-rose-50/50")}>
      <div className="relative">
        <Avatar name={`${p.prenom} ${p.nom}`} className="h-11 w-11 text-sm" />
        {p.alertes_critiques > 0 && <span className="absolute -right-1 -top-1 grid h-5 w-5 animate-pulse-ring place-items-center rounded-full bg-rose-600 text-white"><AlertOctagon className="h-3 w-3" /></span>}
      </div>
      <div className="min-w-0 flex-1">
        <p className="truncate font-semibold text-ink-900">{p.prenom} {p.nom}</p>
        <p className="truncate text-sm text-ink-500">{p.age} ans · {label("type_diabete", p.type_diabete)}{p.region && ` · ${p.region}`}</p>
      </div>
      <div className="hidden w-28 text-right sm:block">
        {g ? <><p className="font-display text-lg font-extrabold" style={{ color: zoneColor[z!] }}>{num(g.valeur_g_l)} <span className="text-xs text-ink-400">g/L</span></p><p className="text-xs text-ink-400">{relative(g.mesure_le)}</p></> : <p className="text-xs text-ink-400">{p.portees.includes("GLYCEMIE") ? "—" : "non partagé"}</p>}
      </div>
      <div className="hidden w-20 text-right md:block">
        <p className="font-display text-lg font-extrabold text-ink-800">{p.tir_30j != null ? `${Math.round(p.tir_30j)}%` : "—"}</p><p className="text-xs text-ink-400">TIR 30 j</p>
      </div>
      <div className="hidden w-20 text-right md:block">
        <p className={cx("font-display text-lg font-extrabold", p.observance_30j != null && p.observance_30j < 0.8 ? "text-rose-600" : "text-ink-800")}>{p.observance_30j != null ? `${Math.round(p.observance_30j * 100)}%` : "—"}</p><p className="text-xs text-ink-400">observance</p>
      </div>
      <div className="flex w-28 flex-col items-end gap-1">
        {p.risque ? <Badge tone={niveauTone[p.risque.niveau]} dot>Risque {label("niveau", p.risque.niveau).toLowerCase()}</Badge> : <Badge tone="gray">IA non partagée</Badge>}
        {p.alertes_ouvertes > 0 && <Badge tone="orange">{p.alertes_ouvertes} alerte{p.alertes_ouvertes > 1 ? "s" : ""}</Badge>}
      </div>
      <ChevronRight className="h-5 w-5 text-ink-300 transition group-hover:translate-x-0.5 group-hover:text-brand-600" />
    </Link>
  );
}
