"use client";

import { AlertOctagon, ArrowRight, BellRing, BrainCircuit, CalendarClock, CalendarDays, Pill, UserPlus, Users } from "lucide-react";
import Link from "next/link";
import { PatientRow } from "@/components/patient-row";
import { Avatar, Badge, Button, Card, CardHeader, Empty, Skeleton, Stat } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { dateFr, greeting, label, timeFr } from "@/lib/format";
import { useApi } from "@/lib/hooks";

export default function ProHome() {
  const { me } = useAuth();
  const { data: d, loading } = useApi<any>("/pro/dashboard");
  if (loading && !d) return <div className="space-y-4"><Skeleton className="h-10 w-72" /><div className="grid gap-4 sm:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-32" />)}</div><Skeleton className="h-80" /></div>;
  if (!d) return null;
  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div className="animate-fade-up">
          <p className="text-[15px] font-semibold text-ink-500">{dateFr(new Date(), { weekday: "long", day: "numeric", month: "long" })}</p>
          <h1 className="text-[30px] font-extrabold text-ink-950">{greeting()}, Dr {me?.nom}</h1>
        </div>
        <Button href="/pro/patients?inviter=1" icon={<UserPlus className="h-4 w-4" />}>Inviter un patient</Button>
      </div>

      {d.alertes_critiques > 0 && (
        <Link href="/pro/alertes" className="flex items-center gap-4 rounded-3xl bg-gradient-to-r from-rose-600 to-rose-700 p-5 text-white shadow-lg transition hover:shadow-xl">
          <div className="grid h-12 w-12 animate-pulse-ring place-items-center rounded-2xl bg-white/20"><AlertOctagon className="h-6 w-6" /></div>
          <div className="flex-1"><p className="font-display text-lg font-bold">{d.alertes_critiques} alerte{d.alertes_critiques > 1 ? "s" : ""} critique{d.alertes_critiques > 1 ? "s" : ""} en attente</p><p className="text-sm text-rose-100">Hypo- ou hyperglycémie sévère : à traiter en priorité.</p></div>
          <ArrowRight className="h-5 w-5" />
        </Link>
      )}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Patients suivis" value={d.patients_suivis} icon={<Users className="h-5 w-5" />} />
        <Stat label="Risque élevé (IA)" value={d.patients_risque_eleve} icon={<BrainCircuit className="h-5 w-5" />} tone="rose" />
        <Stat label="Alertes ouvertes" value={d.alertes_ouvertes} icon={<BellRing className="h-5 w-5" />} tone="sun" />
        <Stat label="Observance moyenne" value={d.observance_moyenne != null ? Math.round(d.observance_moyenne * 100) : "—"} unit="%" icon={<Pill className="h-5 w-5" />} tone="violet" />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Patients prioritaires" subtitle="Triés par alertes critiques puis niveau de risque" icon={<Users className="h-5 w-5" />} action={<Link href="/pro/patients" className="text-sm font-semibold text-brand-700 hover:underline">Tous</Link>} />
          <div className="p-2">{d.prioritaires.length ? d.prioritaires.map((p: any) => <PatientRow key={p.id_patient} p={p} />) : <Empty icon={<Users className="h-6 w-6" />} title="Aucun patient suivi" text="Invitez vos patients avec leur e-mail ou leur téléphone." />}</div>
        </Card>
        <div className="space-y-4">
          <Card>
            <CardHeader title="Aujourd'hui" icon={<CalendarDays className="h-5 w-5" />} action={<Link href="/pro/agenda" className="text-sm font-semibold text-brand-700 hover:underline">Agenda</Link>} />
            <div className="space-y-2 p-4">
              {d.rdv_du_jour.length ? d.rdv_du_jour.map((r: any) => (
                <div key={r.id_rdv} className="flex items-center gap-3 rounded-2xl bg-ink-50 p-3">
                  <p className="w-12 font-display font-extrabold">{timeFr(r.debut)}</p>
                  <Avatar name={`${r.patient_prenom} ${r.patient_nom}`} className="h-9 w-9 text-xs" />
                  <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold">{r.patient_prenom} {r.patient_nom}</p><p className="truncate text-xs text-ink-500">{r.motif || "Consultation"}</p></div>
                  <Badge tone={r.statut === "CONFIRME" ? "green" : "amber"}>{label("statut_rdv", r.statut)}</Badge>
                </div>
              )) : <p className="px-1 py-4 text-center text-sm text-ink-500">Aucun rendez-vous aujourd'hui.</p>}
            </div>
          </Card>
          {(d.demandes_en_attente > 0 || d.rdv_a_confirmer > 0) && (
            <Card className="space-y-2 p-4">
              {d.demandes_en_attente > 0 && <Link href="/pro/patients" className="flex items-center gap-3 rounded-2xl bg-sun-50 p-3 text-sm font-semibold text-sun-800 hover:bg-sun-100"><UserPlus className="h-5 w-5" />{d.demandes_en_attente} demande{d.demandes_en_attente > 1 ? "s" : ""} de suivi<ArrowRight className="ml-auto h-4 w-4" /></Link>}
              {d.rdv_a_confirmer > 0 && <Link href="/pro/agenda" className="flex items-center gap-3 rounded-2xl bg-sky-50 p-3 text-sm font-semibold text-sky-800 hover:bg-sky-100"><CalendarClock className="h-5 w-5" />{d.rdv_a_confirmer} rendez-vous à confirmer<ArrowRight className="ml-auto h-4 w-4" /></Link>}
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
