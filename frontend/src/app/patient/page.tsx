"use client";

import { ArrowRight, BellRing, BrainCircuit, CalendarDays, Check, Droplet, Footprints, HeartPulse, MessageCircleHeart, Pill, Plus, Scale, Utensils, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Sparkline, ZoneBar } from "@/components/charts";
import { MeasureModal, type MeasureType } from "@/components/measure-forms";
import { RiskCard } from "@/components/risk-card";
import { Badge, Button, Card, CardHeader, Empty, Ring, Skeleton, cx, graviteTone, useToast } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateFr, dateTimeFr, glyZone, greeting, label, num, relative, timeFr, zoneColor } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

export default function PatientHome() {
  const { me } = useAuth();
  const pid = me!.id;
  const { data: s, loading } = useApi<any>(`/patients/${pid}/synthese`);
  const { data: st } = useApi<any>(`/patients/${pid}/glycemies/stats`, { jours: 30 });
  const { data: notes } = useApi<any[]>(`/patients/${pid}/notes`);
  const [modal, setModal] = useState<MeasureType | null>(null);
  const toast = useToast();
  useEffect(() => { if (new URLSearchParams(window.location.search).get("saisie")) setModal("glycemies"); }, []); // raccourci PWA

  if (loading && !s) return <div className="space-y-4"><Skeleton className="h-10 w-64" /><Skeleton className="h-48" /><div className="grid gap-4 sm:grid-cols-3"><Skeleton className="h-36" /><Skeleton className="h-36" /><Skeleton className="h-36" /></div></div>;
  if (!s) return null;

  const g = s.derniere_glycemie;
  const cible = { min: Number(s.patient.glycemie_cible_min), max: Number(s.patient.glycemie_cible_max) };
  const zone = g ? glyZone(Number(g.valeur_g_l), cible.min, cible.max) : null;
  const obs = s.observance_7j?.taux;
  const prises = (s.prochaines_prises || []) as any[];

  async function declarer(p: any, statut: string) {
    try {
      await api(`/prises/${p.id_prise}/declaration`, { method: "POST", body: { statut } });
      toast("success", statut === "PRISE" ? `${p.nom_commercial} : prise enregistrée ✓` : "Oubli enregistré");
      refreshAll();
    } catch (e) {
      toast("error", errMsg(e));
    }
  }

  const quick: [MeasureType, string, any][] = [["glycemies", "Glycémie", Droplet], ["tensions", "Tension", HeartPulse], ["poids", "Poids", Scale], ["repas", "Repas", Utensils], ["activites", "Activité", Footprints]];

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="animate-fade-up">
          <p className="text-[15px] font-semibold text-ink-500">{dateFr(new Date(), { weekday: "long", day: "numeric", month: "long" })}</p>
          <h1 className="text-[30px] font-extrabold text-ink-950">{greeting()}, {s.patient.prenom} 👋</h1>
        </div>
        <Button size="lg" onClick={() => setModal("glycemies")} icon={<Plus className="h-5 w-5" />} className="hidden sm:inline-flex">Nouvelle glycémie</Button>
      </div>

      {/* Héros glycémie */}
      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <div className="grain relative overflow-hidden rounded-4xl p-6 text-white shadow-lift animate-fade-up" style={{ background: `linear-gradient(135deg, ${zone === "critique" ? "#be123c,#881337" : zone === "bas" ? "#d97706,#92400e" : zone === "haut" ? "#ef6107,#9d390f" : "#059673,#064e40"})` }}>
          <div className="absolute -right-10 -top-10 h-48 w-48 rounded-full bg-white/10 blur-2xl" />
          <div className="relative flex items-start justify-between">
            <div>
              <p className="text-sm font-semibold text-white/80">Dernière glycémie{g && ` · ${label("contexte", g.contexte).toLowerCase()}`}</p>
              {g ? (
                <p className="mt-1 font-display text-[56px] font-extrabold leading-none">{num(g.valeur_g_l)}<span className="ml-2 text-xl font-semibold text-white/75">g/L</span></p>
              ) : <p className="mt-2 font-display text-3xl font-extrabold">Aucune mesure</p>}
              {g && <p className="mt-2 text-sm text-white/80">{relative(g.mesure_le)} · cible {num(cible.min)}–{num(cible.max)} g/L</p>}
            </div>
            <button onClick={() => setModal("glycemies")} className="grid h-14 w-14 place-items-center rounded-2xl bg-white text-brand-800 shadow-lg transition hover:scale-105 active:scale-95" aria-label="Ajouter une glycémie">
              <Plus className="h-7 w-7" />
            </button>
          </div>
          <div className="relative mt-4 -mx-2">{s.sparkline?.length > 1 && <Sparkline data={s.sparkline.map((p: any) => ({ v: Number(p.v) }))} />}</div>
          <div className="relative mt-3 flex flex-wrap gap-2">
            {quick.slice(1).map(([t, l, I]) => (
              <button key={t} onClick={() => setModal(t)} className="flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1.5 text-[13px] font-semibold backdrop-blur transition hover:bg-white/25"><I className="h-4 w-4" />{l}</button>
            ))}
          </div>
        </div>

        <Card className="flex items-center gap-5 p-6 animate-fade-up [animation-delay:.05s]">
          <Ring value={st?.tir ?? 0} size={128} stroke={13} color={zoneColor.cible}>
            <div><p className="font-display text-3xl font-extrabold text-ink-950">{st?.tir != null ? Math.round(st.tir) : "—"}<span className="text-base">%</span></p><p className="text-[11px] font-semibold text-ink-500">dans la cible</p></div>
          </Ring>
          <div className="min-w-0 flex-1 space-y-3">
            <div><p className="text-[13px] font-semibold text-ink-500">Moyenne 30 jours</p><p className="font-display text-2xl font-extrabold">{num(st?.moyenne)} <span className="text-sm text-ink-400">g/L</span></p></div>
            <div><p className="text-[13px] font-semibold text-ink-500">HbA1c estimée</p><p className="font-display text-xl font-extrabold text-ink-800">{num(st?.hba1c_estimee, 1)} %</p></div>
            {st?.repartition && <ZoneBar {...st.repartition} />}
          </div>
        </Card>
      </div>

      {/* Indicateurs */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Card className="p-5"><div className="flex items-center justify-between"><p className="text-[13px] font-semibold text-ink-500">Observance 7 j</p><Pill className="h-5 w-5 text-sun-500" /></div>
          <p className={cx("mt-2 font-display text-[28px] font-extrabold", obs != null && obs < 0.8 ? "text-rose-600" : "text-ink-950")}>{obs != null ? Math.round(obs * 100) : "—"}<span className="text-sm text-ink-400"> %</span></p>
          <p className="text-[13px] text-ink-500">objectif ≥ 80 %</p></Card>
        <Card className="p-5"><div className="flex items-center justify-between"><p className="text-[13px] font-semibold text-ink-500">Tension</p><HeartPulse className="h-5 w-5 text-rose-500" /></div>
          <p className="mt-2 font-display text-[28px] font-extrabold">{s.derniere_tension ? `${s.derniere_tension.systolique}/${s.derniere_tension.diastolique}` : "—"}</p>
          <p className="text-[13px] text-ink-500">{s.derniere_tension ? relative(s.derniere_tension.mesure_le) : "mmHg"}</p></Card>
        <Card className="p-5"><div className="flex items-center justify-between"><p className="text-[13px] font-semibold text-ink-500">Poids</p><Scale className="h-5 w-5 text-violet-500" /></div>
          <p className="mt-2 font-display text-[28px] font-extrabold">{num(s.dernier_poids?.poids_kg, 1)}<span className="text-sm text-ink-400"> kg</span></p>
          <p className="text-[13px] text-ink-500">{s.dernier_poids ? relative(s.dernier_poids.mesure_le) : "—"}</p></Card>
        <Card className="p-5"><div className="flex items-center justify-between"><p className="text-[13px] font-semibold text-ink-500">Activité semaine</p><Footprints className="h-5 w-5 text-brand-600" /></div>
          <p className="mt-2 font-display text-[28px] font-extrabold">{s.activite_semaine_min ?? 0}<span className="text-sm text-ink-400"> / 150 min</span></p>
          <div className="mt-2 h-2 overflow-hidden rounded-full bg-ink-100"><div className="h-full rounded-full bg-gradient-to-r from-brand-400 to-brand-600" style={{ width: `${Math.min(100, ((s.activite_semaine_min ?? 0) / 150) * 100)}%` }} /></div></Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {/* Prises */}
        <Card className="lg:col-span-2">
          <CardHeader title="Mes prises" subtitle="Aujourd'hui et prochaines heures" icon={<Pill className="h-5 w-5" />} action={<Link href="/patient/traitements" className="text-sm font-semibold text-brand-700 hover:underline">Tout voir</Link>} />
          <div className="p-3">
            {prises.length === 0 ? <Empty title="Aucune prise prévue" text="Vos traitements apparaîtront ici dès qu'un médecin les aura prescrits." /> : prises.map((p) => {
              const due = new Date(p.prevue_le).getTime() <= Date.now() + 2 * 3600e3;
              return (
                <div key={p.id_prise} className="flex items-center gap-3 rounded-2xl px-3 py-3 hover:bg-ink-50">
                  <div className={cx("grid h-11 w-11 shrink-0 place-items-center rounded-2xl font-display text-sm font-bold", p.statut === "PRISE" || p.statut === "RETARDEE" ? "bg-brand-50 text-brand-700" : p.statut === "OUBLIEE" ? "bg-rose-50 text-rose-600" : "bg-sun-50 text-sun-700")}>{timeFr(p.prevue_le)}</div>
                  <div className="min-w-0 flex-1"><p className="truncate font-semibold text-ink-900">{p.nom_commercial}</p><p className="truncate text-sm text-ink-500">{p.posologie}</p></div>
                  {p.statut ? <Badge tone={p.statut === "OUBLIEE" ? "red" : "green"}>{label("statut_prise", p.statut)}</Badge> : due ? (
                    <div className="flex gap-1.5">
                      <button onClick={() => declarer(p, "OUBLIEE")} className="grid h-10 w-10 place-items-center rounded-xl border border-ink-200 text-ink-500 hover:border-rose-300 hover:text-rose-600" aria-label="Oubliée"><X className="h-5 w-5" /></button>
                      <button onClick={() => declarer(p, "PRISE")} className="flex h-10 items-center gap-1.5 rounded-xl bg-brand-700 px-3 text-sm font-semibold text-white hover:bg-brand-800"><Check className="h-4 w-4" />Pris</button>
                    </div>
                  ) : <span className="text-sm text-ink-400">{relative(p.prevue_le)}</span>}
                </div>
              );
            })}
          </div>
        </Card>

        {/* Alertes */}
        <Card>
          <CardHeader title="Alertes" icon={<BellRing className="h-5 w-5" />} action={<Link href="/patient/alertes" className="text-sm font-semibold text-brand-700 hover:underline">Historique</Link>} />
          <div className="space-y-2 p-4">
            {s.alertes_ouvertes?.length ? s.alertes_ouvertes.map((a: any) => (
              <Link href="/patient/alertes" key={a.id_alerte} className={cx("block rounded-2xl border p-3.5 transition hover:shadow-soft", a.gravite === "CRITIQUE" ? "border-rose-200 bg-rose-50/60" : "border-ink-100")}>
                <div className="flex items-center gap-2"><Badge tone={graviteTone[a.gravite]} dot>{label("gravite", a.gravite)}</Badge><span className="text-xs text-ink-400">{relative(a.declenchee_le)}</span></div>
                <p className="mt-1.5 line-clamp-2 text-sm text-ink-700">{a.message}</p>
              </Link>
            )) : <Empty icon={<Check className="h-6 w-6" />} title="Tout va bien" text="Aucune alerte en cours." />}
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        {/* IA */}
        <div className="lg:col-span-2">
          {s.prediction ? <RiskCard prediction={s.prediction} compact /> : (
            <Card className="flex flex-col items-start gap-4 p-6 sm:flex-row sm:items-center">
              <div className="grid h-14 w-14 shrink-0 place-items-center rounded-3xl bg-violet-50 text-violet-600"><BrainCircuit className="h-7 w-7" /></div>
              <div className="flex-1"><p className="font-display text-lg font-bold">Anticipez les déséquilibres</p><p className="text-sm text-ink-500">Activez l'analyse IA pour obtenir un score de risque à 30 jours, expliqué en clair. Révocable à tout moment.</p></div>
              <Button href="/patient/parametres#ia" variant="secondary">Activer <ArrowRight className="h-4 w-4" /></Button>
            </Card>
          )}
        </div>
        {/* RDV + note */}
        <div className="space-y-4">
          <Card className="p-5">
            <div className="flex items-center gap-3"><div className="grid h-10 w-10 place-items-center rounded-2xl bg-sky-50 text-sky-600"><CalendarDays className="h-5 w-5" /></div><p className="font-display text-[17px] font-bold">Prochain rendez-vous</p></div>
            {s.prochains_rdv?.[0] ? (
              <Link href="/patient/rendez-vous" className="mt-3 block rounded-2xl bg-ink-50 p-3.5">
                <p className="font-semibold text-ink-900">{dateTimeFr(s.prochains_rdv[0].debut)}</p>
                <p className="text-sm text-ink-500">Dr {s.prochains_rdv[0].pro_prenom} {s.prochains_rdv[0].pro_nom} · {s.prochains_rdv[0].motif || "Consultation"}</p>
                <Badge tone={s.prochains_rdv[0].statut === "CONFIRME" ? "green" : "amber"} className="mt-2">{label("statut_rdv", s.prochains_rdv[0].statut)}</Badge>
              </Link>
            ) : <p className="mt-3 text-sm text-ink-500">Aucun rendez-vous prévu. <Link href="/patient/rendez-vous" className="font-semibold text-brand-700">En demander un</Link></p>}
          </Card>
          {notes?.[0] && (
            <Card className="relative overflow-hidden p-5">
              <MessageCircleHeart className="absolute -right-3 -top-3 h-20 w-20 text-sun-100" />
              <p className="relative text-[13px] font-semibold text-sun-700">Conseil de {notes[0].prenom} {notes[0].nom}</p>
              <p className="relative mt-1.5 text-[15px] leading-relaxed text-ink-700">« {notes[0].contenu} »</p>
            </Card>
          )}
        </div>
      </div>

      {/* FAB mobile */}
      <button onClick={() => setModal("glycemies")} className="fixed bottom-24 right-5 z-30 grid h-16 w-16 place-items-center rounded-full bg-brand-700 text-white shadow-lift transition active:scale-95 sm:hidden" aria-label="Nouvelle glycémie"><Plus className="h-8 w-8" /></button>

      {modal && <MeasureModal type={modal} open onClose={() => setModal(null)} patientId={pid} cible={cible} />}
    </div>
  );
}
