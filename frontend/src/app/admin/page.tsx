"use client";

import { Activity, AlertTriangle, BellRing, CheckCircle2, Clock, Database, Lock, MapPin, Play, RotateCcw, Send, ShieldAlert, Target, Timer, UserCheck, Users, XCircle } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { BarsChart, LinesChart } from "@/components/charts";
import { Badge, Button, Card, CardHeader, PageHeader, Skeleton, Stat, cx, useToast } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { dateFr, label, num, relative } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

const TACHES: Record<string, string> = { notifications: "Envoi SMS / e-mails", escalade: "Escalade alertes critiques", prises: "Prises oubliées et rappels", rappels_rdv: "Rappels de rendez-vous", rappels_mesure: "Rappels de mesure", quotidien: "Traitement nocturne (IA, bilans…)" };

function Kpi({ label: l, value, cible, ok, unit, sub }: { label: string; value: any; cible: string; ok: boolean | null; unit?: string; sub?: string }) {
  return (
    <Card className="p-5">
      <div className="flex items-center justify-between gap-2"><p className="text-[13px] font-semibold text-ink-500">{l}</p>{ok === null ? <Badge tone="gray">n/d</Badge> : ok ? <Badge tone="green"><CheckCircle2 className="h-3.5 w-3.5" />atteint</Badge> : <Badge tone="red"><XCircle className="h-3.5 w-3.5" />sous la cible</Badge>}</div>
      <p className="mt-2 font-display text-3xl font-extrabold">{value ?? "—"}<span className="text-base text-ink-400">{unit}</span></p>
      <p className="mt-1 text-xs text-ink-500">Cible : {cible}{sub && ` · ${sub}`}</p>
    </Card>
  );
}

function Bars({ rows, k, v }: { rows: any[]; k: (r: any) => string; v: string }) {
  const max = Math.max(1, ...rows.map((r) => Number(r[v])));
  return (
    <div className="space-y-2.5">
      {rows.map((r) => (
        <div key={k(r)}>
          <div className="mb-1 flex justify-between text-sm"><span className="font-medium text-ink-700">{k(r)}</span><span className="font-semibold">{r[v]}</span></div>
          <div className="h-2 rounded-full bg-ink-100"><div className="h-full rounded-full bg-gradient-to-r from-brand-400 to-brand-600" style={{ width: `${(Number(r[v]) / max) * 100}%` }} /></div>
        </div>
      ))}
    </div>
  );
}

export default function Supervision() {
  const { data: s } = useApi<any>("/admin/supervision");
  const { data: st } = useApi<any>("/admin/statistiques");
  const { data: errs } = useApi<any[]>("/admin/notifications/erreurs");
  const { data: attente } = useApi<any>("/admin/utilisateurs", { a_valider: true, taille: 1 });
  const [running, setRunning] = useState<string | null>(null);
  const toast = useToast();

  async function run(nom: string) {
    setRunning(nom);
    try { const r = await api(`/admin/taches/${nom}/executer`, { method: "POST" }); toast("success", `${TACHES[nom]} : ${JSON.stringify(r.resultat ?? {}).replace(/[{}"]/g, "").replace(/,/g, ", ") || "terminé"}`); refreshAll(); }
    catch (e) { toast("error", errMsg(e)); } finally { setRunning(null); }
  }
  async function relancer(id: string) {
    try { await api(`/admin/notifications/${id}/relancer`, { method: "POST" }); toast("success", "Notification replanifiée"); refreshAll(); }
    catch (e) { toast("error", errMsg(e)); }
  }

  if (!s) return <div className="space-y-4"><Skeleton className="h-10 w-64" /><div className="grid gap-4 sm:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-32" />)}</div></div>;
  const i = s.indicateurs;
  const byRole = (r: string) => s.comptes.filter((c: any) => c.role === r && c.statut !== "SUPPRIME").reduce((a: number, c: any) => a + Number(c.n), 0);
  const alertes = ["CRITIQUE", "ELEVEE", "MODEREE", "INFO"].map((g) => ({ g, n: s.alertes_30j.filter((a: any) => a.gravite === g).reduce((x: number, a: any) => x + Number(a.n), 0) }));
  const sec = st?.securite;
  const enAttente = attente?.total ?? 0;

  return (
    <>
      <PageHeader eyebrow="Pilotage" title="Supervision de la plateforme" subtitle="Usage, sécurité, exploitation et indicateurs de réussite du cahier des charges (§1.3 bis)." />

      {(enAttente > 0 || (errs?.length ?? 0) > 0 || (sec?.reutilisations_jeton_7j ?? 0) > 0) && (
        <div className="mb-5 grid gap-3 lg:grid-cols-3">
          {enAttente > 0 && <Link href="/admin/utilisateurs?a_valider=1" className="flex items-center gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm font-semibold text-amber-900 hover:shadow-soft"><UserCheck className="h-5 w-5" />{enAttente} compte{enAttente > 1 ? "s" : ""} à valider</Link>}
          {(errs?.length ?? 0) > 0 && <a href="#notifications" className="flex items-center gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm font-semibold text-rose-900 hover:shadow-soft"><Send className="h-5 w-5" />{errs!.length} notification{errs!.length > 1 ? "s" : ""} en échec</a>}
          {(sec?.reutilisations_jeton_7j ?? 0) > 0 && <Link href="/admin/audit?action=REUTILISATION_JETON" className="flex items-center gap-3 rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm font-semibold text-rose-900 hover:shadow-soft"><ShieldAlert className="h-5 w-5" />{sec.reutilisations_jeton_7j} réutilisation(s) de jeton (vol de session ?)</Link>}
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Patients" value={byRole("PATIENT")} icon={<Users className="h-5 w-5" />} sub={st ? `${num(st.consentement_ia_pct, 0)} % ont activé l'IA` : undefined} />
        <Stat label="Professionnels" value={byRole("PROFESSIONNEL")} icon={<UserCheck className="h-5 w-5" />} tone="sky" sub={st ? `${st.suivis_actifs} suivis actifs` : undefined} />
        <Stat label="Actifs (30 j)" value={s.utilisateurs_actifs_30j} icon={<Activity className="h-5 w-5" />} tone="violet" />
        <Stat label="Notifications (24 h)" value={s.notifications.envoyees_24h} icon={<Send className="h-5 w-5" />} tone="sun" sub={<>{s.notifications.en_attente} en attente · <span className={cx(s.notifications.en_erreur > 0 && "font-semibold text-rose-600")}>{s.notifications.en_erreur} en échec</span></>} />
      </div>

      <h2 className="mb-3 mt-8 flex items-center gap-2 text-xl font-extrabold"><Target className="h-5 w-5 text-brand-600" />Indicateurs de réussite</h2>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <Kpi label="Patients saisissant ≥ 3 mesures / semaine" value={num(i.pct_patients_3_mesures_semaine, 0)} unit=" %" cible="> 60 %" ok={i.pct_patients_3_mesures_semaine == null ? null : i.pct_patients_3_mesures_semaine > 60} sub={`${i.patients_actifs} patients actifs`} />
        <Kpi label="Observance médiane (patients traités)" value={i.observance_mediane != null ? Math.round(i.observance_mediane * 100) : null} unit=" %" cible="> 80 %" ok={i.observance_mediane == null ? null : i.observance_mediane > 0.8} />
        <Kpi label="Délai moyen de création d'alerte" value={i.delai_moyen_creation_alerte_s != null ? num(i.delai_moyen_creation_alerte_s * 1000, 0) : null} unit=" ms" cible="< 5 s" ok={i.delai_moyen_creation_alerte_s == null ? null : i.delai_moyen_creation_alerte_s < 5} />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2"><CardHeader title="Inscriptions par semaine" subtitle="12 dernières semaines" icon={<Users className="h-5 w-5" />} /><div className="px-2 pb-4 pt-2">{st ? <LinesChart data={st.inscriptions_semaine.map((w: any) => ({ ...w, patients: Number(w.patients), professionnels: Number(w.professionnels) }))} x="semaine" lines={[{ key: "patients", name: "Patients", color: "#059673" }, { key: "professionnels", name: "Professionnels", color: "#0284c7" }]} height={220} /> : <Skeleton className="h-52" />}</div></Card>
        <Card>
          <CardHeader title="Sécurité (24 h)" icon={<Lock className="h-5 w-5" />} />
          <div className="space-y-3 p-5 text-sm">
            {sec ? [["Échecs de connexion", sec.echecs_connexion_24h, "/admin/audit?action=ECHEC_CONNEXION"], ["Accès refusés (consentement)", sec.acces_refuses_24h, "/admin/audit?action=ACCES_REFUSE"], ["Comptes verrouillés", sec.comptes_verrouilles, "/admin/utilisateurs"], ["Réutilisations de jeton (7 j)", sec.reutilisations_jeton_7j, "/admin/audit?action=REUTILISATION_JETON"]].map(([l, v, h]) => (
              <Link key={l as string} href={h as string} className="flex items-center justify-between rounded-xl px-2 py-1.5 hover:bg-ink-50"><span className="text-ink-600">{l}</span><span className={cx("font-display text-lg font-extrabold", Number(v) > 0 && l !== "Échecs de connexion" ? "text-rose-600" : "text-ink-900")}>{v as any}</span></Link>
            )) : <Skeleton className="h-32" />}
          </div>
        </Card>
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2"><CardHeader title="Glycémies saisies par jour" subtitle="14 derniers jours" icon={<Activity className="h-5 w-5" />} /><div className="px-2 pb-4 pt-2"><BarsChart data={s.mesures_par_jour} x="jour" y="glycemies" name="Glycémies" fmtX={(v) => dateFr(v, { day: "2-digit", month: "2-digit" })} /></div>
          {st?.sources_mesures_30j?.length > 0 && <div className="flex flex-wrap gap-2 border-t border-ink-100 px-5 py-3 text-xs">{st.sources_mesures_30j.map((x: any) => <Badge key={x.source} tone={x.source === "SMS" ? "orange" : x.source === "SYNC_HORS_LIGNE" ? "blue" : "gray"}>{x.source === "SYNC_HORS_LIGNE" ? "Hors-ligne" : x.source.toLowerCase()} · {x.n}</Badge>)}</div>}
        </Card>
        <Card>
          <CardHeader title="Alertes (30 j)" icon={<BellRing className="h-5 w-5" />} />
          <div className="space-y-3 p-5">{alertes.map((a) => <div key={a.g} className="flex items-center justify-between"><Badge tone={({ CRITIQUE: "red", ELEVEE: "orange", MODEREE: "amber", INFO: "blue" } as any)[a.g]} dot>{label("gravite", a.g)}</Badge><span className="font-display text-xl font-extrabold">{a.n}</span></div>)}</div>
        </Card>
      </div>

      {st && (
        <div className="mt-6 grid gap-4 lg:grid-cols-3">
          <Card><CardHeader title="Patients par région" icon={<MapPin className="h-5 w-5" />} /><div className="p-5"><Bars rows={st.regions.slice(0, 8)} k={(r) => r.region} v="n" /></div></Card>
          <Card><CardHeader title="Types de diabète" /><div className="p-5"><Bars rows={st.types_diabete} k={(r) => label("type_diabete", r.type_diabete)} v="n" /></div></Card>
          <Card><CardHeader title="Professionnels" /><div className="space-y-2 p-5 text-sm">{st.categories_pro.map((c: any) => <div key={c.categorie} className="flex items-center justify-between"><span>{label("categorie", c.categorie)}</span><span className="flex gap-1.5"><Badge tone="green">{c.valides} validés</Badge>{c.en_attente > 0 && <Badge tone="amber">{c.en_attente} en attente</Badge>}</span></div>)}</div></Card>
        </div>
      )}

      <Card className="mt-6" id="notifications">
        <CardHeader title="Notifications en échec" subtitle="SMS / e-mails non délivrés par la passerelle" icon={<AlertTriangle className="h-5 w-5" />} />
        <div className="mt-2">
          {!errs ? <Skeleton className="m-5 h-16" /> : !errs.length ? <p className="px-5 pb-5 text-sm text-ink-500">Aucune notification en échec.</p> : errs.map((n) => (
            <div key={n.id_notification} className="flex flex-wrap items-center gap-3 border-t border-ink-100 px-5 py-3 text-sm">
              <Badge tone="gray">{n.canal}</Badge>
              <div className="min-w-0 flex-1"><p className="truncate font-semibold">{n.titre}</p><p className="truncate text-xs text-ink-500">{n.email || n.telephone} · {relative(n.programmee_le)} · <span className="text-rose-600">{n.erreur}</span></p></div>
              <Button size="sm" variant="secondary" onClick={() => relancer(n.id_notification)} icon={<RotateCcw className="h-4 w-4" />}>Relancer</Button>
            </div>
          ))}
        </div>
      </Card>

      <Card className="mt-6">
        <CardHeader title="Services et tâches planifiées" subtitle="Exécution automatique ; lancement manuel possible (tracé)" icon={<Database className="h-5 w-5" />} />
        <div className="grid gap-3 p-5 sm:grid-cols-2 lg:grid-cols-3">
          <div className="flex items-center gap-3 rounded-2xl bg-brand-50 p-3"><CheckCircle2 className="h-5 w-5 text-brand-600" /><span className="text-sm font-semibold">Base de données PostgreSQL</span></div>
          {Object.entries(TACHES).map(([nom, lib]) => {
            const t = s.taches.find((x: any) => x.nom === nom);
            return (
              <div key={nom} className={cx("flex items-center gap-3 rounded-2xl p-3", t?.erreur ? "bg-rose-50" : "bg-ink-50")}>
                {t?.erreur ? <XCircle className="h-5 w-5 shrink-0 text-rose-600" /> : t ? <Timer className="h-5 w-5 shrink-0 text-ink-500" /> : <Clock className="h-5 w-5 shrink-0 text-ink-400" />}
                <div className="min-w-0 flex-1 text-sm"><p className="truncate font-semibold">{lib}</p><p className="truncate text-xs text-ink-500">{t ? `${relative(t.derniere_le)} · ${t.duree_ms} ms` : "jamais exécutée"}{t?.erreur && ` · ${t.erreur}`}</p></div>
                <button onClick={() => run(nom)} disabled={!!running} className="grid h-9 w-9 shrink-0 place-items-center rounded-xl text-ink-500 hover:bg-white hover:text-brand-700 disabled:opacity-40" title="Exécuter maintenant" aria-label={`Exécuter ${lib}`}>
                  {running === nom ? <Clock className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                </button>
              </div>
            );
          })}
        </div>
      </Card>
    </>
  );
}
