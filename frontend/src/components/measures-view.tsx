"use client";

/** Vue « mesures » réutilisée par le patient (lecture/écriture) et par le professionnel (lecture selon consentements). */
import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { api, errMsg } from "@/lib/api";
import { dateFr, dateTimeFr, glyZone, label, num, zoneColor } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";
import { BarsChart, GlucoseChart, LinesChart, ZoneBar } from "./charts";
import { MEASURE_META, MeasureModal, type MeasureType } from "./measure-forms";
import { Badge, Button, Card, CardHeader, Empty, Segmented, Skeleton, Stat, cx, useToast } from "./ui";

const TABLE_COLS: Record<string, { head: string[]; row: (m: any) => React.ReactNode[] }> = {
  glycemies: { head: ["Date", "Valeur", "Contexte", "Source"], row: (m) => [dateTimeFr(m.mesure_le), <span key="v" className="font-bold" style={{ color: zoneColor[glyZone(Number(m.valeur_g_l))] }}>{num(m.valeur_g_l)} g/L</span>, label("contexte", m.contexte), <Badge key="s" tone={m.source === "MANUELLE" ? "gray" : "blue"}>{m.source === "SYNC_HORS_LIGNE" ? "Hors-ligne" : m.source.toLowerCase()}</Badge>] },
  tensions: { head: ["Date", "Tension", "Pouls"], row: (m) => [dateTimeFr(m.mesure_le), <span key="t" className={cx("font-bold", (m.systolique >= 140 || m.diastolique >= 90) && "text-rose-600")}>{m.systolique}/{m.diastolique} mmHg</span>, m.frequence_cardiaque ? `${m.frequence_cardiaque} bpm` : "—"] },
  poids: { head: ["Date", "Poids"], row: (m) => [dateTimeFr(m.mesure_le), <b key="p">{num(m.poids_kg, 1)} kg</b>] },
  hba1c: { head: ["Prélèvement", "HbA1c", "Laboratoire"], row: (m) => [dateFr(m.prelevee_le), <b key="h">{num(m.valeur_pct, 1)} %</b>, m.laboratoire || "—"] },
  insuline: { head: ["Date", "Dose", "Type"], row: (m) => [dateTimeFr(m.injectee_le), <b key="u">{num(m.unites, 1)} UI</b>, label("type_insuline", m.type_insuline)] },
  repas: { head: ["Date", "Repas", "Description", "Glucides"], row: (m) => [dateTimeFr(m.repas_le), label("type_repas", m.type_repas), m.description || "—", m.glucides_estimes_g ? `${num(m.glucides_estimes_g, 0)} g` : "—"] },
  activites: { head: ["Date", "Activité", "Durée", "Intensité"], row: (m) => [dateTimeFr(m.realisee_le), m.type_activite, `${m.duree_min} min`, label("intensite", m.intensite)] },
};
const PK: Record<string, string> = { glycemies: "id_mesure", tensions: "id_mesure", poids: "id_mesure", hba1c: "id_mesure", insuline: "id_dose", repas: "id_repas", activites: "id_activite" };

function History({ type, pid, canEdit }: { type: MeasureType; pid: string; canEdit: boolean }) {
  const [page, setPage] = useState(1);
  const { data, loading } = useApi<any>(`/patients/${pid}/${type}`, { page, taille: 15 });
  const toast = useToast();
  const cols = TABLE_COLS[type];
  async function del(m: any) {
    if (!confirm("Supprimer cette mesure ? Elle restera visible dans l'historique d'audit.")) return;
    try {
      await api(`/${type}/${m[PK[type]]}`, { method: "DELETE" });
      toast("success", "Mesure supprimée");
      refreshAll();
    } catch (e) {
      toast("error", errMsg(e));
    }
  }
  if (loading && !data) return <Skeleton className="m-5 h-40" />;
  if (!data?.items?.length) return <Empty title="Aucune mesure" text="Les mesures saisies apparaîtront ici." />;
  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead><tr className="text-left text-xs font-semibold uppercase tracking-wider text-ink-400">{cols.head.map((h) => <th key={h} className="px-5 py-3">{h}</th>)}{canEdit && <th />}</tr></thead>
          <tbody>
            {data.items.map((m: any) => (
              <tr key={m[PK[type]]} className="border-t border-ink-100 hover:bg-ink-50/60">
                {cols.row(m).map((c, i) => <td key={i} className="whitespace-nowrap px-5 py-3 text-ink-700">{c}</td>)}
                {canEdit && <td className="px-3 text-right"><button onClick={() => del(m)} className="rounded-lg p-2 text-ink-300 hover:bg-rose-50 hover:text-rose-600" aria-label="Supprimer"><Trash2 className="h-4 w-4" /></button></td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {data.total > 15 && (
        <div className="flex items-center justify-between border-t border-ink-100 px-5 py-3 text-sm text-ink-500">
          <span>{data.total} mesures</span>
          <div className="flex gap-2">
            <Button size="sm" variant="secondary" disabled={page === 1} onClick={() => setPage(page - 1)}>Précédent</Button>
            <Button size="sm" variant="secondary" disabled={page * 15 >= data.total} onClick={() => setPage(page + 1)}>Suivant</Button>
          </div>
        </div>
      )}
    </div>
  );
}

function GlycemieView({ pid }: { pid: string }) {
  const [jours, setJours] = useState("30");
  const { data: s } = useApi<any>(`/patients/${pid}/glycemies/stats`, { jours });
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Moyenne" value={num(s?.moyenne)} unit="g/L" sub={`${s?.nb_mesures ?? 0} mesures`} />
        <Stat label="Temps dans la cible" value={s?.tir != null ? Math.round(s.tir) : "—"} unit="%" tone="brand" sub={`cible ${num(s?.cible_min)}–${num(s?.cible_max)} g/L`} />
        <Stat label="Variabilité (CV)" value={num(s?.cv_pct, 0)} unit="%" tone="violet" sub={s?.cv_pct > 36 ? "Élevée (> 36 %)" : "Stable (≤ 36 %)"} />
        <Stat label="Hypo / hyper" value={<>{s?.nb_hypo ?? 0}<span className="text-ink-300"> / </span>{s?.nb_hyper ?? 0}</>} tone="sun" sub="sous / au-dessus de la cible" />
      </div>
      <Card>
        <CardHeader title="Évolution" subtitle="Points colorés par zone · courbe = moyenne glissante 7 jours" action={<Segmented size="sm" value={jours} onChange={setJours} options={[{ value: "7", label: "7 j" }, { value: "30", label: "30 j" }, { value: "90", label: "90 j" }]} />} />
        <div className="px-2 pb-4 pt-2">{s?.mesures?.length > 1 ? <GlucoseChart points={s.mesures} serie={s.serie} min={s.cible_min} max={s.cible_max} /> : <Empty title="Pas assez de données" text="Au moins 2 mesures sont nécessaires." />}</div>
        {s?.repartition && <div className="border-t border-ink-100 px-5 py-4"><ZoneBar {...s.repartition} /></div>}
      </Card>
      {s?.par_contexte?.length > 0 && (
        <Card className="p-5">
          <p className="mb-3 font-display text-[17px] font-bold">Par moment de la journée</p>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            {s.par_contexte.map((c: any) => (
              <div key={c.contexte} className="rounded-2xl bg-ink-50 p-3">
                <p className="text-xs font-semibold text-ink-500">{label("contexte", c.contexte)}</p>
                <p className="font-display text-xl font-extrabold" style={{ color: zoneColor[glyZone(c.moyenne, s.cible_min, s.cible_max)] }}>{num(c.moyenne)}</p>
                <p className="text-xs text-ink-400">{c.nb} mesures</p>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

function TensionView({ pid }: { pid: string }) {
  const { data: s } = useApi<any>(`/patients/${pid}/tensions/stats`);
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
        <Stat label="Dernière mesure" value={s?.derniere ? `${s.derniere.systolique}/${s.derniere.diastolique}` : "—"} unit="mmHg" tone="rose" />
        <Stat label="Mesures élevées (30 j)" value={s?.nb_elevees_30j ?? 0} sub="≥ 140/90 mmHg" tone="sun" />
        <Stat label="Pouls" value={s?.derniere?.frequence_cardiaque ?? "—"} unit="bpm" tone="sky" className="col-span-2 lg:col-span-1" />
      </div>
      <Card><CardHeader title="Moyennes hebdomadaires" /><div className="px-2 pb-4 pt-2">{s?.hebdo?.length ? <LinesChart data={s.hebdo.map((h: any) => ({ ...h, systolique: Number(h.systolique), diastolique: Number(h.diastolique) }))} x="semaine" unit="mmHg" lines={[{ key: "systolique", name: "Systolique", color: "#e11d48" }, { key: "diastolique", name: "Diastolique", color: "#0ea5e9" }]} refs={[{ y: 140, color: "#e11d48" }, { y: 90, color: "#0ea5e9" }]} /> : <Empty title="Aucune mesure" />}</div></Card>
    </div>
  );
}

function PoidsView({ pid }: { pid: string }) {
  const { data: s } = useApi<any>(`/patients/${pid}/poids/stats`);
  const v = (x: any) => (x == null ? "—" : `${x > 0 ? "+" : ""}${num(x, 1)} %`);
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Poids actuel" value={num(s?.dernier?.poids_kg, 1)} unit="kg" tone="violet" />
        <Stat label="IMC" value={num(s?.imc, 1)} sub={s?.categorie_imc || "Taille requise (adulte)"} />
        <Stat label="Variation 30 j" value={v(s?.variation_30j_pct)} tone="sun" />
        <Stat label="Variation 90 j" value={v(s?.variation_90j_pct)} tone="sky" />
      </div>
      <Card><CardHeader title="Évolution sur 12 mois" /><div className="px-2 pb-4 pt-2">{s?.serie?.length > 1 ? <LinesChart data={s.serie.map((p: any) => ({ d: p.mesure_le, poids: Number(p.poids_kg) }))} x="d" unit="kg" lines={[{ key: "poids", name: "Poids", color: "#7c3aed" }]} /> : <Empty title="Au moins 2 pesées nécessaires" />}</div></Card>
    </div>
  );
}

function Hba1cView({ pid }: { pid: string }) {
  const { data: s } = useApi<any>(`/patients/${pid}/hba1c/stats`);
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Dernier résultat" value={num(s?.dernier?.valeur_pct, 1)} unit="%" tone="sky" sub={s?.dernier ? dateFr(s.dernier.prelevee_le) : "—"} />
        <Stat label="Objectif" value={num(s?.objectif, 1)} unit="%" sub="fixé par votre médecin" />
        <Stat label="Écart à l'objectif" value={s?.ecart_objectif != null ? `${s.ecart_objectif > 0 ? "+" : ""}${num(s.ecart_objectif, 1)}` : "—"} unit="pt" tone={s?.ecart_objectif > 0 ? "rose" : "brand"} />
        <Stat label="Prochain contrôle" value={s?.prochain_controle ? dateFr(s.prochain_controle, { day: "2-digit", month: "short" }) : "—"} tone={s?.en_retard ? "rose" : "violet"} sub={s?.en_retard ? "En retard" : "tous les 3 mois"} />
      </div>
      <Card>
        <CardHeader title="Évolution et glycémie moyenne" subtitle="HbA1c comparée à la glycémie moyenne des 90 jours précédents" />
        <div className="px-2 pb-4 pt-2">{s?.serie?.length ? <LinesChart data={s.serie.map((h: any) => ({ d: h.prelevee_le, hba1c: Number(h.valeur_pct), gly: h.glycemie_moyenne_90j ? Number(h.glycemie_moyenne_90j) * 5 : null }))} x="d" lines={[{ key: "hba1c", name: "HbA1c (%)", color: "#0284c7" }]} refs={[{ y: Number(s.objectif), color: "#10b98a", label: "Objectif" }]} domain={[4, "auto"]} /> : <Empty title="Aucun résultat" />}</div>
      </Card>
    </div>
  );
}

function ActiviteView({ pid }: { pid: string }) {
  const { data: s } = useApi<any>(`/patients/${pid}/activites/stats`);
  return (
    <div className="space-y-4">
      <Card className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center">
        <div className="flex-1"><p className="text-sm font-semibold text-ink-500">Cette semaine</p><p className="font-display text-4xl font-extrabold">{s?.semaine_en_cours_min ?? 0} <span className="text-lg text-ink-400">/ 150 min</span></p></div>
        <div className="h-3 flex-[2] overflow-hidden rounded-full bg-ink-100"><div className="h-full rounded-full bg-gradient-to-r from-brand-400 to-brand-700" style={{ width: `${s?.progression_pct ?? 0}%` }} /></div>
      </Card>
      <Card><CardHeader title="Minutes par semaine" subtitle="Recommandation OMS : 150 min d'activité modérée" /><div className="px-2 pb-4 pt-2">{s?.hebdo?.length ? <BarsChart data={s.hebdo} x="semaine" y="minutes" name="Minutes" target={150} unit="min" /> : <Empty title="Aucune activité" />}</div></Card>
    </div>
  );
}

function RepasView({ pid }: { pid: string }) {
  const { data: s } = useApi<any>(`/patients/${pid}/repas/stats`);
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      <Stat label="Glucides / jour" value={num(s?.glucides_jour, 0)} unit="g" tone="sun" sub="14 derniers jours" />
      <Stat label="Repas / jour" value={num(s?.repas_jour, 1)} />
      {(s?.par_type || []).slice(0, 2).map((t: any) => <Stat key={t.type_repas} label={label("type_repas", t.type_repas)} value={num(t.glucides, 0)} unit="g" sub={`${t.nb} repas`} tone="violet" />)}
    </div>
  );
}

function InsulineView({ pid }: { pid: string }) {
  const { data: s } = useApi<any>(`/patients/${pid}/insuline/stats`);
  const days: Record<string, any> = {};
  (s?.par_jour || []).forEach((r: any) => { days[r.jour] = { ...(days[r.jour] || { jour: r.jour }), [r.type_insuline]: Number(r.unites) }; });
  return (
    <div className="space-y-4">
      <Stat label="Dose quotidienne moyenne (30 j)" value={num(s?.dose_quotidienne_moyenne, 1)} unit="UI" tone="sun" />
      <Card><CardHeader title="Doses par jour" /><div className="px-2 pb-4 pt-2">{Object.keys(days).length ? <LinesChart data={Object.values(days)} x="jour" unit="UI" lines={[{ key: "LENTE", name: "Lente", color: "#7c3aed" }, { key: "RAPIDE", name: "Rapide", color: "#fe7c11" }, { key: "MIXTE", name: "Mixte", color: "#0ea5e9" }]} /> : <Empty title="Aucune injection" />}</div></Card>
    </div>
  );
}

const VIEWS: Partial<Record<MeasureType, (p: { pid: string }) => React.ReactNode>> = {
  glycemies: GlycemieView, tensions: TensionView, poids: PoidsView, hba1c: Hba1cView, activites: ActiviteView, repas: RepasView, insuline: InsulineView,
};

export function MeasuresView({ pid, types, canEdit, cible, lignesInsuline, proCanAdd = [] }: { pid: string; types: MeasureType[]; canEdit: boolean; cible?: { min: number; max: number }; lignesInsuline?: any[]; proCanAdd?: MeasureType[] }) {
  const [type, setType] = useState<MeasureType>(types[0]);
  const [open, setOpen] = useState(false);
  const V = VIEWS[type];
  const M = MEASURE_META[type];
  const canAdd = canEdit || proCanAdd.includes(type);
  return (
    <div>
      <div className="scroll-x -mx-4 mb-5 flex gap-2 px-4 sm:mx-0 sm:px-0">
        {types.map((t) => {
          const m = MEASURE_META[t];
          return (
            <button key={t} onClick={() => setType(t)} className={cx("flex shrink-0 items-center gap-2 rounded-2xl border px-4 py-2.5 text-sm font-semibold transition", t === type ? "border-brand-600 bg-brand-700 text-white shadow-lift" : "border-ink-200 bg-white text-ink-600 hover:border-ink-300")}>
              <m.icon className="h-4 w-4" />{m.label}
            </button>
          );
        })}
      </div>
      <div className="space-y-4">
        {V && <V pid={pid} />}
        <Card>
          <CardHeader title={`Historique · ${M.label}`} action={canAdd && <Button size="sm" onClick={() => setOpen(true)} icon={<Plus className="h-4 w-4" />}>Ajouter</Button>} />
          <div className="mt-3"><History type={type} pid={pid} canEdit={canEdit} /></div>
        </Card>
      </div>
      {open && <MeasureModal type={type} open onClose={() => setOpen(false)} patientId={pid} cible={cible} lignesInsuline={lignesInsuline} />}
    </div>
  );
}

