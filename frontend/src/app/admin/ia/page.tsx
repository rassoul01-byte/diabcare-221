"use client";

import { AlertTriangle, BrainCircuit, CheckCircle2, RefreshCcw, Scale } from "lucide-react";
import { useState } from "react";
import { Badge, Button, Card, CardHeader, Notice, PageHeader, Skeleton, Stat, cx, useToast } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { dateTimeFr, label, num } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

export default function IA() {
  const { data } = useApi<any>("/admin/modeles");
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  async function retrain() {
    if (!confirm("Réentraîner et déployer une nouvelle version du modèle ?")) return;
    setBusy(true);
    try { const m = await api("/admin/modeles/reentrainer", { method: "POST" }); toast("success", `Version ${m.version} déployée`); refreshAll(); }
    catch (e) { toast("error", errMsg(e)); } finally { setBusy(false); }
  }
  if (!data) return <Skeleton className="h-96" />;
  const a = data.actif;
  const m = a?.metriques || {};
  return (
    <>
      <PageHeader eyebrow="IAM-07 · MLOps" title="Modèle de risque" subtitle="Suivi des performances, de l'équité et de la dérive des données en production." action={<Button onClick={retrain} loading={busy} icon={<RefreshCcw className="h-4 w-4" />}>Réentraîner</Button>} />
      {m.donnees === "synthetiques" && <Notice tone="amber" className="mb-5" title="Modèle entraîné sur données synthétiques">À remplacer par des données réelles pseudonymisées, avec consentement, et à valider cliniquement avant tout usage en production (§10.4).</Notice>}
      {a && (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Stat label="Version active" value={a.version} sub={`${a.algorithme} · ${dateTimeFr(a.date_deploiement)}`} icon={<BrainCircuit className="h-5 w-5" />} tone="violet" />
            <Stat label="Rappel (seuil modéré)" value={Math.round(m.rappel_seuil_modere * 100)} unit="%" sub="métrique prioritaire" />
            <Stat label="AUC-ROC / AUC-PR" value={`${num(m.auc_roc)} / ${num(m.auc_pr)}`} tone="sky" />
            <Stat label="Brier (calibration)" value={num(m.brier, 3)} tone="sun" sub={`précision seuil élevé ${Math.round(m.precision_seuil_eleve * 100)} %`} />
          </div>
          <div className="mt-6 grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader title="Équité" subtitle="Rappel par sous-groupe (jeu de test)" icon={<Scale className="h-5 w-5" />} />
              <div className="space-y-3 p-5">
                {Object.entries(m.equite || {}).map(([g, v]: any) => (
                  <div key={g}><div className="mb-1 flex justify-between text-sm"><span className="font-semibold capitalize">{g.replace("_", " ").replace("moins ", "< ")}</span><span className="text-ink-500">{Math.round(v.rappel_modere * 100)} % · n={v.n}</span></div><div className="h-2 rounded-full bg-ink-100"><div className="h-full rounded-full bg-brand-500" style={{ width: `${v.rappel_modere * 100}%` }} /></div></div>
                ))}
              </div>
            </Card>
            <Card>
              <CardHeader title="Prédictions (30 j)" subtitle={`${a.nb_predictions_30j} calculées`} icon={<BrainCircuit className="h-5 w-5" />} />
              <div className="flex gap-3 p-5">{["FAIBLE", "MODERE", "ELEVE"].map((n) => { const x = a.repartition_30j.find((r: any) => r.niveau === n); return <div key={n} className="flex-1 rounded-2xl bg-ink-50 p-4 text-center"><p className="font-display text-3xl font-extrabold">{x?.n ?? 0}</p><Badge tone={({ FAIBLE: "green", MODERE: "amber", ELEVE: "red" } as any)[n]}>{label("niveau", n)}</Badge></div>; })}</div>
            </Card>
          </div>
          <Card className="mt-6">
            <CardHeader title="Dérive des variables" subtitle="Écart standardisé entre la production (30 j) et l'entraînement — alerte si |z| > 1" />
            <div className="overflow-x-auto p-2">
              {!data.derive ? <p className="p-4 text-sm text-ink-500">Pas encore de prédictions en production.</p> : (
                <table className="w-full text-sm"><thead><tr className="text-left text-xs uppercase tracking-wider text-ink-400"><th className="px-3 py-2">Variable</th><th className="px-3">Production</th><th className="px-3">Entraînement</th><th className="px-3">z</th><th /></tr></thead>
                  <tbody>{data.derive.map((d: any) => <tr key={d.variable} className="border-t border-ink-100"><td className="px-3 py-2 font-mono text-xs">{d.variable}</td><td className="px-3">{num(d.moyenne_production)}</td><td className="px-3">{num(d.moyenne_entrainement)}</td><td className={cx("px-3 font-semibold", d.alerte ? "text-rose-600" : "text-ink-700")}>{num(d.ecart_z)}</td><td className="px-3">{d.alerte ? <AlertTriangle className="h-4 w-4 text-rose-500" /> : <CheckCircle2 className="h-4 w-4 text-brand-500" />}</td></tr>)}</tbody></table>
              )}
            </div>
          </Card>
          <Card className="mt-6 divide-y divide-ink-100">
            {data.modeles.map((x: any) => <div key={x.id_modele} className="flex items-center gap-3 px-5 py-3 text-sm"><Badge tone={x.actif ? "green" : "gray"}>{x.actif ? "actif" : "archivé"}</Badge><b>{x.nom} {x.version}</b><span className="text-ink-500">AUC {num(x.metriques?.auc_roc)}</span><span className="ml-auto text-ink-400">{dateTimeFr(x.date_deploiement)}</span></div>)}
          </Card>
        </>
      )}
    </>
  );
}
