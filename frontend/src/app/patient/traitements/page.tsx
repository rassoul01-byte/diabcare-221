"use client";

import { Check, Clock, Pill, Syringe, X } from "lucide-react";
import { useState } from "react";
import { BarsChart } from "@/components/charts";
import { Badge, Card, CardHeader, Empty, PageHeader, Ring, Skeleton, cx, useToast } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateFr, label, relative, timeFr, today } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

export default function Traitements() {
  const { me } = useAuth();
  const pid = me!.id;
  const [jour, setJour] = useState(today());
  const { data, loading } = useApi<any>(`/patients/${pid}/traitements`, { jour });
  const { data: obs } = useApi<any>(`/patients/${pid}/observance`);
  const toast = useToast();

  async function declarer(p: any, statut: string) {
    try {
      const r = await api(`/prises/${p.id_prise}/declaration`, { method: "POST", body: { statut } });
      toast("success", r.statut === "RETARDEE" ? "Prise enregistrée (en retard)" : statut === "PRISE" ? "Prise enregistrée ✓" : statut === "RETARDEE" ? "Retard enregistré" : "Oubli enregistré");
      refreshAll();
    } catch (e) {
      toast("error", errMsg(e));
    }
  }
  const t7 = obs?.["7j"]?.taux, t30 = obs?.["30j"]?.taux;
  const d = new Date(jour);
  const shift = (n: number) => { const x = new Date(d); x.setDate(x.getDate() + n); setJour(x.toISOString().slice(0, 10)); };

  return (
    <>
      <PageHeader eyebrow="Traitement" title="Mes traitements" subtitle="Déclarez vos prises : votre observance est calculée automatiquement." />
      <div className="grid gap-4 lg:grid-cols-[1fr_1.4fr]">
        <Card className="p-6">
          <p className="font-display text-[17px] font-bold">Observance</p>
          <div className="mt-4 flex items-center gap-6">
            <Ring value={(t30 ?? 0) * 100} size={132} color={t30 != null && t30 < 0.8 ? "#e11d48" : "#10b98a"} track={t30 != null && t30 < 0.8 ? "#ffe4e6" : "#e6f6f0"}>
              <div><p className="font-display text-3xl font-extrabold">{t30 != null ? Math.round(t30 * 100) : "—"}<span className="text-base">%</span></p><p className="text-[11px] font-semibold text-ink-500">sur 30 jours</p></div>
            </Ring>
            <div className="space-y-3 text-sm">
              <p><span className="font-display text-2xl font-extrabold">{t7 != null ? Math.round(t7 * 100) : "—"} %</span><br /><span className="text-ink-500">sur 7 jours</span></p>
              <p><span className="font-bold text-ink-900">{obs?.["30j"]?.oublis ?? 0}</span> <span className="text-ink-500">oublis en 30 j</span></p>
              {obs?.oublis_consecutifs > 1 && <Badge tone="red">{obs.oublis_consecutifs} oublis d'affilée</Badge>}
            </div>
          </div>
          {obs?.par_jour?.length > 0 && <div className="-mx-3 mt-4"><BarsChart height={150} data={obs.par_jour.map((j: any) => ({ jour: j.jour, pct: Math.round((j.effectuees / j.prevues) * 100) }))} x="jour" y="pct" name="Observance" unit="%" target={80} /></div>}
        </Card>

        <Card>
          <CardHeader title="Prises du jour" icon={<Clock className="h-5 w-5" />} action={
            <div className="flex items-center gap-1">
              <button onClick={() => shift(-1)} className="rounded-lg px-2 py-1 text-ink-500 hover:bg-ink-100">‹</button>
              <span className="min-w-[110px] text-center text-sm font-semibold">{jour === today() ? "Aujourd'hui" : dateFr(jour, { weekday: "short", day: "numeric", month: "short" })}</span>
              <button onClick={() => shift(1)} className="rounded-lg px-2 py-1 text-ink-500 hover:bg-ink-100">›</button>
            </div>} />
          <div className="p-3">
            {loading && !data ? <Skeleton className="m-2 h-40" /> : !data?.prises_du_jour?.length ? <Empty icon={<Pill className="h-6 w-6" />} title="Aucune prise ce jour" /> : data.prises_du_jour.map((p: any) => {
              const due = new Date(p.prevue_le).getTime() <= Date.now() + 2 * 3600e3;
              return (
                <div key={p.id_prise} className="flex flex-wrap items-center gap-3 rounded-2xl px-3 py-3 hover:bg-ink-50">
                  <div className="grid h-12 w-12 place-items-center rounded-2xl bg-ink-50 font-display text-sm font-bold text-ink-700">{timeFr(p.prevue_le)}</div>
                  <div className="min-w-0 flex-1">
                    <p className="flex items-center gap-1.5 font-semibold text-ink-900">{p.est_insuline && <Syringe className="h-4 w-4 text-sun-600" />}{p.nom_commercial} <span className="font-normal text-ink-400">{p.dosage}</span></p>
                    <p className="text-sm text-ink-500">{p.posologie}</p>
                  </div>
                  {p.statut ? (
                    <div className="flex items-center gap-2">
                      <Badge tone={p.statut === "OUBLIEE" ? "red" : p.statut === "RETARDEE" ? "amber" : "green"}>{label("statut_prise", p.statut)}{p.automatique ? " (auto)" : ""}</Badge>
                      {p.statut === "OUBLIEE" && <button onClick={() => declarer(p, "PRISE")} className="text-xs font-semibold text-brand-700 hover:underline">Je l'ai prise</button>}
                    </div>
                  ) : due ? (
                    <div className="flex gap-1.5">
                      <button onClick={() => declarer(p, "OUBLIEE")} className="flex h-10 items-center gap-1 rounded-xl border border-ink-200 px-3 text-sm font-semibold text-ink-500 hover:border-rose-300 hover:text-rose-600"><X className="h-4 w-4" />Oubliée</button>
                      <button onClick={() => declarer(p, "PRISE")} className="flex h-10 items-center gap-1.5 rounded-xl bg-brand-700 px-4 text-sm font-semibold text-white hover:bg-brand-800"><Check className="h-4 w-4" />Prise</button>
                    </div>
                  ) : <span className="text-sm text-ink-400">{relative(p.prevue_le)}</span>}
                </div>
              );
            })}
          </div>
        </Card>
      </div>

      <h2 className="mb-3 mt-8 text-xl font-extrabold">Prescriptions en cours</h2>
      {!data?.prescriptions?.length ? <Card><Empty icon={<Pill className="h-6 w-6" />} title="Aucune prescription active" text="Lorsque votre médecin vous prescrit un traitement, il apparaît ici avec ses horaires." /></Card> : (
        <div className="grid gap-4 lg:grid-cols-2">
          {data.prescriptions.map((pr: any) => (
            <Card key={pr.id_prescription} className="p-5">
              <div className="flex items-start justify-between gap-3">
                <div><p className="font-display text-[17px] font-bold">Dr {pr.pro_prenom} {pr.pro_nom}</p><p className="text-sm text-ink-500">Du {dateFr(pr.date_debut)} {pr.date_fin ? `au ${dateFr(pr.date_fin)}` : "· sans date de fin"}</p></div>
                <Badge tone="green">v{pr.version}</Badge>
              </div>
              <ul className="mt-4 space-y-3">
                {pr.lignes.map((l: any) => (
                  <li key={l.id_ligne} className="flex gap-3 rounded-2xl bg-ink-50 p-3.5">
                    <div className={cx("grid h-10 w-10 shrink-0 place-items-center rounded-xl", l.est_insuline ? "bg-sun-100 text-sun-700" : "bg-brand-100 text-brand-700")}>{l.est_insuline ? <Syringe className="h-5 w-5" /> : <Pill className="h-5 w-5" />}</div>
                    <div className="min-w-0">
                      <p className="font-semibold text-ink-900">{l.nom_commercial} <span className="font-normal text-ink-500">{l.dosage} · {l.dci}</span></p>
                      <p className="text-sm text-ink-600">{l.posologie}</p>
                      <div className="mt-1.5 flex flex-wrap gap-1">{l.horaires.map((h: string) => <Badge key={h} tone="gray">{h.slice(0, 5)}</Badge>)}</div>
                      {l.instructions && <p className="mt-1 text-xs text-ink-500">{l.instructions}</p>}
                    </div>
                  </li>
                ))}
              </ul>
              {pr.notes && <p className="mt-3 text-sm italic text-ink-500">« {pr.notes} »</p>}
            </Card>
          ))}
        </div>
      )}
    </>
  );
}

