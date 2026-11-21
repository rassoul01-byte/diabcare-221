"use client";

import { Activity, BellRing, CheckCircle2, Clock, Database, Send, Target, Timer, Users, XCircle } from "lucide-react";
import { BarsChart } from "@/components/charts";
import { Badge, Card, CardHeader, PageHeader, Skeleton, Stat, cx } from "@/components/ui";
import { dateFr, label, num, relative } from "@/lib/format";
import { useApi } from "@/lib/hooks";

function Kpi({ label: l, value, cible, ok, unit, sub }: { label: string; value: any; cible: string; ok: boolean | null; unit?: string; sub?: string }) {
  return (
    <Card className="p-5">
      <div className="flex items-center justify-between"><p className="text-[13px] font-semibold text-ink-500">{l}</p>{ok === null ? <Badge tone="gray">n/d</Badge> : ok ? <Badge tone="green"><CheckCircle2 className="h-3.5 w-3.5" />atteint</Badge> : <Badge tone="red"><XCircle className="h-3.5 w-3.5" />sous la cible</Badge>}</div>
      <p className="mt-2 font-display text-3xl font-extrabold">{value ?? "—"}<span className="text-base text-ink-400">{unit}</span></p>
      <p className="mt-1 text-xs text-ink-500">Cible : {cible}{sub && ` · ${sub}`}</p>
    </Card>
  );
}

export default function Supervision() {
  const { data: s } = useApi<any>("/admin/supervision");
  if (!s) return <div className="space-y-4"><Skeleton className="h-10 w-64" /><div className="grid gap-4 sm:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-32" />)}</div></div>;
  const i = s.indicateurs;
  const byRole = (r: string) => s.comptes.filter((c: any) => c.role === r).reduce((a: number, c: any) => a + Number(c.n), 0);
  const alertes = ["CRITIQUE", "ELEVEE", "MODEREE", "INFO"].map((g) => ({ g, n: s.alertes_30j.filter((a: any) => a.gravite === g).reduce((x: number, a: any) => x + Number(a.n), 0) }));
  return (
    <>
      <PageHeader eyebrow="Pilotage" title="Supervision de la plateforme" subtitle="Usage, alertes, services et indicateurs de réussite du cahier des charges (§1.3 bis)." />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Patients" value={byRole("PATIENT")} icon={<Users className="h-5 w-5" />} />
        <Stat label="Professionnels" value={byRole("PROFESSIONNEL")} icon={<Users className="h-5 w-5" />} tone="sky" />
        <Stat label="Actifs (30 j)" value={s.utilisateurs_actifs_30j} icon={<Activity className="h-5 w-5" />} tone="violet" />
        <Stat label="Notifications envoyées (24 h)" value={s.notifications.envoyees_24h} icon={<Send className="h-5 w-5" />} tone="sun" sub={<>{s.notifications.en_attente} en attente · <span className={cx(s.notifications.en_erreur > 0 && "font-semibold text-rose-600")}>{s.notifications.en_erreur} en erreur</span></>} />
      </div>

      <h2 className="mb-3 mt-8 flex items-center gap-2 text-xl font-extrabold"><Target className="h-5 w-5 text-brand-600" />Indicateurs de réussite</h2>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Kpi label="Patients saisissant ≥ 3 mesures / semaine" value={num(i.pct_patients_3_mesures_semaine, 0)} unit=" %" cible="> 60 %" ok={i.pct_patients_3_mesures_semaine == null ? null : i.pct_patients_3_mesures_semaine > 60} sub={`${i.patients_actifs} patients actifs`} />
        <Kpi label="Observance médiane (patients traités)" value={i.observance_mediane != null ? Math.round(i.observance_mediane * 100) : null} unit=" %" cible="> 80 %" ok={i.observance_mediane == null ? null : i.observance_mediane > 0.8} />
        <Kpi label="Délai moyen de création d'alerte" value={i.delai_moyen_creation_alerte_s != null ? num(i.delai_moyen_creation_alerte_s * 1000, 0) : null} unit=" ms" cible="< 5 s" ok={i.delai_moyen_creation_alerte_s == null ? null : i.delai_moyen_creation_alerte_s < 5} />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2"><CardHeader title="Glycémies saisies par jour" subtitle="14 derniers jours" icon={<Activity className="h-5 w-5" />} /><div className="px-2 pb-4 pt-2"><BarsChart data={s.mesures_par_jour} x="jour" y="glycemies" name="Glycémies" fmtX={(v) => dateFr(v, { day: "2-digit", month: "2-digit" })} /></div></Card>
        <Card>
          <CardHeader title="Alertes (30 j)" icon={<BellRing className="h-5 w-5" />} />
          <div className="space-y-3 p-5">{alertes.map((a) => <div key={a.g} className="flex items-center justify-between"><Badge tone={({ CRITIQUE: "red", ELEVEE: "orange", MODEREE: "amber", INFO: "blue" } as any)[a.g]} dot>{label("gravite", a.g)}</Badge><span className="font-display text-xl font-extrabold">{a.n}</span></div>)}</div>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader title="État des services et tâches planifiées" icon={<Database className="h-5 w-5" />} />
        <div className="grid gap-3 p-5 sm:grid-cols-2 lg:grid-cols-3">
          <div className="flex items-center gap-3 rounded-2xl bg-brand-50 p-3"><CheckCircle2 className="h-5 w-5 text-brand-600" /><span className="text-sm font-semibold">Base de données PostgreSQL</span></div>
          {s.taches.map((t: any) => (
            <div key={t.nom} className={cx("flex items-center gap-3 rounded-2xl p-3", t.erreur ? "bg-rose-50" : "bg-ink-50")}>
              {t.erreur ? <XCircle className="h-5 w-5 text-rose-600" /> : <Timer className="h-5 w-5 text-ink-500" />}
              <div className="min-w-0 text-sm"><p className="font-semibold">{t.nom}</p><p className="truncate text-xs text-ink-500">{relative(t.derniere_le)} · {t.duree_ms} ms{t.erreur && ` · ${t.erreur}`}</p></div>
            </div>
          ))}
          {!s.taches.length && <div className="flex items-center gap-3 rounded-2xl bg-ink-50 p-3 text-sm text-ink-500"><Clock className="h-5 w-5" />Planificateur : aucune exécution encore</div>}
        </div>
      </Card>
    </>
  );
}
