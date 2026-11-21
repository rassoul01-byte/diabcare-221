"use client";

import { ArrowLeft, BrainCircuit, Lock, MessageSquarePlus, Pencil, Pill, Plus, RefreshCcw, ShieldCheck, Square, Target, Unlink } from "lucide-react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { AlertesView } from "@/components/alertes-view";
import { MeasuresView } from "@/components/measures-view";
import { PrescriptionEditor } from "@/components/prescription-editor";
import { RdvView } from "@/components/rdv-view";
import { RiskCard } from "@/components/risk-card";
import { Avatar, Badge, Button, Card, CardHeader, Empty, Field, Input, Notice, Skeleton, Stat, Tabs, Textarea, Toggle, useToast } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateFr, dateTimeFr, label, num, relative } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

type Tab = "synthese" | "mesures" | "traitements" | "ia" | "notes" | "rdv" | "alertes" | "historique";

function Traitements({ pid, canPrescribe, hasConsent }: { pid: string; canPrescribe: boolean; hasConsent: boolean }) {
  const { data: mine } = useApi<any[]>(`/patients/${pid}/prescriptions`);
  const { data: tr } = useApi<any>(hasConsent ? `/patients/${pid}/traitements` : null);
  const [ed, setEd] = useState<{ edit?: any } | null>(null);
  const toast = useToast();
  async function act(p: any, a: "renew" | "close") {
    if (a === "close" && !confirm("Clôturer cette prescription ? Les prises futures seront supprimées.")) return;
    try { await api(`/prescriptions/${p.id_prescription}/${a}`, { method: "POST", body: a === "renew" ? {} : undefined }); toast("success", a === "renew" ? "Prescription renouvelée" : "Prescription clôturée"); refreshAll(); }
    catch (e) { toast("error", errMsg(e)); }
  }
  return (
    <div className="space-y-4">
      {hasConsent && tr && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-3">
          <Stat label="Observance 7 j" value={tr.observance["7j"].taux != null ? Math.round(tr.observance["7j"].taux * 100) : "—"} unit="%" tone={tr.observance["7j"].taux < 0.8 ? "rose" : "brand"} />
          <Stat label="Observance 30 j" value={tr.observance["30j"].taux != null ? Math.round(tr.observance["30j"].taux * 100) : "—"} unit="%" tone={tr.observance["30j"].taux < 0.8 ? "rose" : "brand"} />
          <Stat label="Oublis (30 j)" value={tr.observance["30j"].oublis} tone="sun" className="col-span-2 lg:col-span-1" />
        </div>
      )}
      <Card>
        <CardHeader title="Mes prescriptions pour ce patient" icon={<Pill className="h-5 w-5" />} action={canPrescribe && <Button size="sm" onClick={() => setEd({})} icon={<Plus className="h-4 w-4" />}>Prescrire</Button>} />
        {!canPrescribe && <Notice tone="blue" className="m-5">Seuls les médecins et endocrinologues peuvent prescrire (RG-21). Vous pouvez ajouter des conseils dans l'onglet Notes.</Notice>}
        <div className="space-y-3 p-5">
          {!mine?.length ? <Empty title="Aucune prescription émise" /> : mine.map((p) => (
            <div key={p.id_prescription} className="rounded-3xl border border-ink-100 p-4">
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone={p.statut === "ACTIVE" ? "green" : "gray"}>{p.statut === "ACTIVE" ? "Active" : "Clôturée"}</Badge>
                <Badge tone="gray">v{p.version}</Badge>
                <span className="text-sm text-ink-500">Du {dateFr(p.date_debut)} {p.date_fin && `au ${dateFr(p.date_fin)}`}</span>
                <div className="ml-auto flex gap-1">
                  {p.statut === "ACTIVE" && <Button size="sm" variant="ghost" onClick={() => setEd({ edit: p })} icon={<Pencil className="h-4 w-4" />}>Modifier</Button>}
                  <Button size="sm" variant="ghost" onClick={() => act(p, "renew")} icon={<RefreshCcw className="h-4 w-4" />}>Renouveler</Button>
                  {p.statut === "ACTIVE" && <Button size="sm" variant="ghost" onClick={() => act(p, "close")} icon={<Square className="h-4 w-4" />}>Clôturer</Button>}
                </div>
              </div>
              <ul className="mt-3 grid gap-2 sm:grid-cols-2">{p.lignes.map((l: any) => <li key={l.id_ligne} className="rounded-2xl bg-ink-50 px-3.5 py-2.5 text-sm"><b>{l.nom_commercial} {l.dosage}</b> — {l.posologie}<div className="mt-1 flex gap-1">{l.horaires.map((h: string) => <Badge key={h} tone="gray">{h.slice(0, 5)}</Badge>)}</div></li>)}</ul>
            </div>
          ))}
        </div>
      </Card>
      {hasConsent && tr?.prescriptions?.some((p: any) => !mine?.find((m) => m.id_prescription === p.id_prescription)) && (
        <Card className="p-5"><p className="mb-2 font-bold">Autres traitements en cours (autres prescripteurs)</p>{tr.prescriptions.filter((p: any) => !mine?.find((m) => m.id_prescription === p.id_prescription)).flatMap((p: any) => p.lignes.map((l: any) => <p key={l.id_ligne} className="text-sm text-ink-600">• {l.nom_commercial} {l.dosage} — {l.posologie} (Dr {p.pro_nom})</p>))}</Card>
      )}
      {ed && <PrescriptionEditor open onClose={() => setEd(null)} patientId={pid} edit={ed.edit} />}
    </div>
  );
}

function Notes({ pid }: { pid: string }) {
  const { data } = useApi<any[]>(`/patients/${pid}/notes`);
  const [txt, setTxt] = useState("");
  const [vis, setVis] = useState(true);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  async function add() {
    setBusy(true);
    try { await api(`/patients/${pid}/notes`, { method: "POST", body: { contenu: txt, visible_patient: vis } }); setTxt(""); toast("success", vis ? "Conseil envoyé au patient" : "Note privée enregistrée"); refreshAll(); }
    catch (e) { toast("error", errMsg(e)); } finally { setBusy(false); }
  }
  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_1.3fr]">
      <Card className="space-y-3 p-5">
        <p className="font-display text-[17px] font-bold">Nouveau conseil / observation</p>
        <Textarea value={txt} onChange={(e) => setTxt(e.target.value)} placeholder="Conseil alimentaire, éducation thérapeutique…" className="min-h-[120px]" />
        <Toggle checked={vis} onChange={setVis} label="Visible par le patient" description="Sinon, note réservée à l'équipe soignante" />
        <Button onClick={add} loading={busy} disabled={txt.length < 2} icon={<MessageSquarePlus className="h-4 w-4" />}>Enregistrer</Button>
      </Card>
      <Card className="divide-y divide-ink-100">
        {!data?.length ? <Empty title="Aucune note" /> : data.map((n) => (
          <div key={n.id_note} className="p-5"><div className="flex items-center gap-2 text-sm"><b>{n.prenom} {n.nom}</b><span className="text-ink-400">· {label("categorie", n.categorie)} · {relative(n.created_at)}</span>{!n.visible_patient && <Badge tone="violet"><Lock className="h-3 w-3" />privée</Badge>}</div><p className="mt-1.5 text-[15px] text-ink-700">{n.contenu}</p></div>
        ))}
      </Card>
    </div>
  );
}

function IA({ pid, allowed }: { pid: string; allowed: boolean }) {
  const { data, error } = useApi<any>(allowed ? `/patients/${pid}/predictions` : null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  if (!allowed) return <Card><Empty icon={<Lock className="h-6 w-6" />} title="Analyse IA non partagée" text="Le patient n'a pas partagé la portée « Analyse IA » avec vous." /></Card>;
  async function calc() {
    setBusy(true);
    try { await api(`/patients/${pid}/predictions`, { method: "POST" }); toast("success", "Prédiction recalculée"); refreshAll(); }
    catch (e) { toast("error", errMsg(e)); } finally { setBusy(false); }
  }
  return (
    <div className="space-y-4">
      {error && <Notice tone="red">{error.message}</Notice>}
      {data && !data.consentement_ia && <Notice tone="amber">Le patient n'a pas (ou plus) activé l'analyse IA de ses données.</Notice>}
      <div className="flex justify-end"><Button variant="secondary" onClick={calc} loading={busy} disabled={!data?.consentement_ia} icon={<BrainCircuit className="h-4 w-4" />}>Recalculer maintenant</Button></div>
      {data?.items?.[0] ? <RiskCard prediction={data.items[0]} /> : <Card><Empty title="Aucune prédiction" text="14 jours de données minimum sont nécessaires." /></Card>}
      {data?.items?.length > 1 && (
        <Card><CardHeader title="Historique des scores" /><div className="p-5"><div className="flex h-28 items-end gap-2">{[...data.items].reverse().map((p: any) => <div key={p.id_prediction} title={`${dateTimeFr(p.calculee_le)} : ${p.score}`} className="flex-1 rounded-t-lg" style={{ height: `${Number(p.score) * 100}%`, background: p.niveau === "ELEVE" ? "#e11d48" : p.niveau === "MODERE" ? "#f59e0b" : "#10b98a" }} />)}</div></div></Card>
      )}
    </div>
  );
}

function Objectifs({ pid, p, canPrescribe }: { pid: string; p: any; canPrescribe: boolean }) {
  const [f, setF] = useState({ min: String(p.glycemie_cible_min), max: String(p.glycemie_cible_max), hba: String(p.hba1c_objectif), lock: !!p.cibles_verrouillees_par });
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  async function save() {
    setBusy(true);
    try { await api(`/patients/${pid}/objectifs`, { method: "PUT", body: { glycemie_cible_min: Number(f.min.replace(",", ".")), glycemie_cible_max: Number(f.max.replace(",", ".")), hba1c_objectif: canPrescribe ? Number(f.hba.replace(",", ".")) : null, verrouiller: canPrescribe && f.lock } }); toast("success", "Objectifs mis à jour"); refreshAll(); }
    catch (e) { toast("error", errMsg(e)); } finally { setBusy(false); }
  }
  return (
    <Card className="p-5">
      <p className="mb-3 flex items-center gap-2 font-display text-[17px] font-bold"><Target className="h-5 w-5 text-brand-600" />Objectifs individuels</p>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Cible min (g/L)"><Input value={f.min} onChange={(e) => setF({ ...f, min: e.target.value })} /></Field>
        <Field label="Cible max (g/L)"><Input value={f.max} onChange={(e) => setF({ ...f, max: e.target.value })} /></Field>
        <Field label="Objectif HbA1c (%)" className="col-span-2"><Input value={f.hba} onChange={(e) => setF({ ...f, hba: e.target.value })} disabled={!canPrescribe} /></Field>
      </div>
      {canPrescribe && <Toggle checked={f.lock} onChange={(v) => setF({ ...f, lock: v })} label="Verrouiller les objectifs" description="Le patient ne pourra plus les modifier" />}
      <Button size="sm" className="mt-2" onClick={save} loading={busy}>Enregistrer</Button>
    </Card>
  );
}

function Historique({ pid }: { pid: string }) {
  const { data } = useApi<any>(`/patients/${pid}/historique`, { taille: 80 });
  return (
    <Card className="p-5">
      {!data ? <Skeleton className="h-40" /> : !data.items.length ? <Empty title="Aucun événement" /> : (
        <ol className="relative space-y-4 border-l-2 border-ink-100 pl-6">
          {data.items.map((e: any) => (
            <li key={e.type + e.id} className="relative"><span className="absolute -left-[31px] top-1 h-3.5 w-3.5 rounded-full border-2 border-white bg-brand-500 ring-2 ring-brand-100" />
              <p className="text-xs text-ink-400">{dateTimeFr(e.le)}</p>
              <p className="text-sm"><Badge tone="gray" className="mr-2">{label("indicateur", e.type) !== e.type ? label("indicateur", e.type) : e.type}</Badge><b>{e.valeur}</b> <span className="text-ink-500">{e.detail}</span></p>
            </li>
          ))}
        </ol>
      )}
    </Card>
  );
}

export default function DossierPatient() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const { me } = useAuth();
  const [tab, setTab] = useState<Tab>("synthese");
  const { data: p, error } = useApi<any>(`/patients/${id}`);
  const { data: s } = useApi<any>(`/patients/${id}/synthese`);
  const { data: suivis } = useApi<any[]>("/suivis", { statut: "ACTIF" });
  const suivi = suivis?.find((x) => x.id_patient === id);
  const portees: string[] = suivi?.portees || [];
  const toast = useToast();

  if (error) return <Card><Empty icon={<Lock className="h-6 w-6" />} title="Accès refusé" text={error.message} action={<Button href="/pro/patients" variant="secondary">Retour</Button>} /></Card>;
  if (!p) return <div className="space-y-4"><Skeleton className="h-28" /><Skeleton className="h-80" /></div>;

  const typesMap: [string, any][] = [["GLYCEMIE", "glycemies"], ["TENSION", "tensions"], ["POIDS", "poids"], ["HBA1C", "hba1c"], ["INSULINE", "insuline"], ["ALIMENTATION", "repas"], ["ACTIVITE", "activites"]];
  const types = typesMap.filter(([po]) => portees.includes(po)).map(([, t]) => t);

  async function terminer() {
    if (!suivi || !confirm("Mettre fin au suivi de ce patient ? Votre accès à ses données cessera immédiatement.")) return;
    try { await api(`/suivis/${suivi.id_suivi}`, { method: "PATCH", body: { action: "TERMINER" } }); toast("success", "Suivi terminé"); router.replace("/pro/patients"); }
    catch (e) { toast("error", errMsg(e)); }
  }

  return (
    <>
      <Link href="/pro/patients" className="mb-4 inline-flex items-center gap-1.5 text-sm font-semibold text-ink-500 hover:text-ink-900"><ArrowLeft className="h-4 w-4" />Mes patients</Link>
      <Card className="mb-6 overflow-hidden">
        <div className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center">
          <Avatar name={`${p.prenom} ${p.nom}`} className="h-16 w-16 text-xl" />
          <div className="min-w-0 flex-1">
            <h1 className="text-2xl font-extrabold">{p.prenom} {p.nom}</h1>
            <p className="text-sm text-ink-500">{p.age} ans · {p.sexe === "F" ? "Femme" : "Homme"} · Diabète {label("type_diabete", p.type_diabete).toLowerCase()}{p.region && ` · ${p.region}`}{p.sous_insuline && " · sous insuline"}</p>
            <p className="mt-1 text-sm text-ink-500">Cible {num(p.glycemie_cible_min)}–{num(p.glycemie_cible_max)} g/L · objectif HbA1c {num(p.hba1c_objectif, 1)} %{p.contact_urgence_tel && ` · urgence : ${p.contact_urgence_nom || ""} ${p.contact_urgence_tel}`}</p>
          </div>
          <Button variant="ghost" size="sm" onClick={terminer} icon={<Unlink className="h-4 w-4" />}>Terminer le suivi</Button>
        </div>
        <div className="flex flex-wrap items-center gap-1.5 border-t border-ink-100 bg-ink-50/60 px-5 py-3">
          <ShieldCheck className="mr-1 h-4 w-4 text-brand-600" /><span className="mr-1 text-xs font-semibold text-ink-500">Partagé avec vous :</span>
          {portees.length ? portees.map((po) => <Badge key={po} tone="green">{label("portee", po)}</Badge>) : <Badge tone="amber">aucune donnée</Badge>}
        </div>
      </Card>

      <Tabs value={tab} onChange={setTab} tabs={[{ value: "synthese", label: "Synthèse" }, { value: "mesures", label: "Mesures" }, { value: "traitements", label: "Traitements" }, { value: "ia", label: "Analyse IA" }, { value: "alertes", label: "Alertes" }, { value: "rdv", label: "Rendez-vous" }, { value: "notes", label: "Notes" }, { value: "historique", label: "Chronologie" }]} />

      {tab === "synthese" && s && (
        <div className="grid gap-4 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <Stat label="Dernière glycémie" value={s.derniere_glycemie ? num(s.derniere_glycemie.valeur_g_l) : "—"} unit="g/L" sub={s.derniere_glycemie ? relative(s.derniere_glycemie.mesure_le) : portees.includes("GLYCEMIE") ? "" : "non partagé"} />
              <Stat label="TIR 30 j" value={s.glycemie_30j?.pct_dans_cible != null ? Math.round(s.glycemie_30j.pct_dans_cible) : "—"} unit="%" sub={s.glycemie_30j ? `moy. ${num(s.glycemie_30j.moyenne_g_l)} g/L` : ""} />
              <Stat label="HbA1c" value={num(s.derniere_hba1c?.valeur_pct, 1)} unit="%" tone="sky" sub={s.derniere_hba1c ? dateFr(s.derniere_hba1c.prelevee_le) : portees.includes("HBA1C") ? "" : "non partagé"} />
              <Stat label="Observance 7 j" value={s.observance_7j?.taux != null ? Math.round(s.observance_7j.taux * 100) : "—"} unit="%" tone="sun" />
            </div>
            {s.prediction ? <RiskCard prediction={s.prediction} /> : null}
            {!!s.examens_en_retard?.length && <Notice tone="amber" title="Examens annuels en retard">{s.examens_en_retard.map((e: any) => label("type_examen", e.type_examen)).join(", ")}</Notice>}
          </div>
          <div className="space-y-4">
            <Objectifs pid={id} p={p} canPrescribe={!!me?.peut_prescrire} />
            <Card className="p-5"><p className="mb-2 font-display text-[17px] font-bold">Traitements actifs</p>{s.traitements_actifs?.length ? s.traitements_actifs.map((t: any, i: number) => <p key={i} className="text-sm text-ink-700">• <b>{t.nom_commercial}</b> {t.dosage} — {t.posologie}</p>) : <p className="text-sm text-ink-500">{portees.includes("TRAITEMENTS") ? "Aucun" : "Non partagé"}</p>}</Card>
          </div>
        </div>
      )}
      {tab === "mesures" && (types.length ? <MeasuresView pid={id} types={types as any} canEdit={false} proCanAdd={["hba1c"]} cible={{ min: Number(p.glycemie_cible_min), max: Number(p.glycemie_cible_max) }} /> : <Card><Empty icon={<Lock className="h-6 w-6" />} title="Aucune mesure partagée" text="Le patient n'a partagé aucune catégorie de mesures avec vous." /></Card>)}
      {tab === "traitements" && <Traitements pid={id} canPrescribe={!!me?.peut_prescrire} hasConsent={portees.includes("TRAITEMENTS")} />}
      {tab === "ia" && <IA pid={id} allowed={portees.includes("IA")} />}
      {tab === "alertes" && <AlertesView patientId={id} />}
      {tab === "rdv" && <RdvView presetPatient={id} />}
      {tab === "notes" && <Notes pid={id} />}
      {tab === "historique" && <Historique pid={id} />}
    </>
  );
}
