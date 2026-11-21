"use client";

import { BellRing, BrainCircuit, Download, FileSpreadsheet, FileText, Lock, Target, UserRound } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AccountSecurity } from "@/components/account-security";
import { RiskCard } from "@/components/risk-card";
import { Button, Card, CardHeader, Field, Input, Notice, PageHeader, Toggle, useToast } from "@/components/ui";
import { api, download, errMsg } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { num } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

export default function Parametres() {
  const { me } = useAuth();
  const pid = me!.id;
  const toast = useToast();
  const { data: profil } = useApi<any>("/patients/me");
  const { data: prefs } = useApi<any>("/me/preferences");
  const { data: preds } = useApi<any>(`/patients/${pid}/predictions`, { limite: 1 });
  const [p, setP] = useState<any>(null);
  const [obj, setObj] = useState({ min: "", max: "" });
  const [busy, setBusy] = useState<string | null>(null);
  useEffect(() => { if (prefs) setP({ ...prefs, silence_debut: prefs.silence_debut?.slice(0, 5) || "", silence_fin: prefs.silence_fin?.slice(0, 5) || "", creneaux_mesure: (prefs.creneaux_mesure || []).map((c: string) => c.slice(0, 5)) }); }, [prefs]);
  useEffect(() => { if (profil) setObj({ min: String(profil.glycemie_cible_min), max: String(profil.glycemie_cible_max) }); }, [profil]);

  async function savePrefs() {
    setBusy("prefs");
    try {
      await api("/me/preferences", { method: "PUT", body: { ...p, silence_debut: p.silence_debut || null, silence_fin: p.silence_fin || null, creneaux_mesure: p.creneaux_mesure.filter(Boolean) } });
      toast("success", "Préférences enregistrées");
    } catch (e) { toast("error", errMsg(e)); } finally { setBusy(null); }
  }
  async function saveObj() {
    setBusy("obj");
    try {
      await api(`/patients/${pid}/objectifs`, { method: "PUT", body: { glycemie_cible_min: Number(obj.min.replace(",", ".")), glycemie_cible_max: Number(obj.max.replace(",", ".")) } });
      toast("success", "Objectifs enregistrés");
      refreshAll();
    } catch (e) { toast("error", errMsg(e)); } finally { setBusy(null); }
  }
  async function ia(v: boolean) {
    setBusy("ia");
    try {
      await api("/patients/me/consentement-ia", { method: "PUT", body: { accorde: v } });
      if (v) { try { await api(`/patients/${pid}/predictions`, { method: "POST" }); } catch (e) { toast("info", errMsg(e)); } }
      toast("success", v ? "Analyse IA activée" : "Analyse IA désactivée");
      refreshAll();
    } catch (e) { toast("error", errMsg(e)); } finally { setBusy(null); }
  }
  async function exporter(fmt: "pdf" | "csv") {
    setBusy(fmt);
    try { await download(`/patients/me/export?format=${fmt}`, `diabcare-dossier.${fmt}`); toast("success", "Export téléchargé (action tracée)"); }
    catch (e) { toast("error", errMsg(e)); } finally { setBusy(null); }
  }
  const verrou = !!profil?.cibles_verrouillees_par;

  return (
    <>
      <PageHeader eyebrow="Compte" title="Paramètres" subtitle="Objectifs, notifications, analyse IA et export de vos données." action={<Button href="/patient/profil" variant="secondary" icon={<UserRound className="h-4 w-4" />}>Modifier mon profil</Button>} />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader title="Mes objectifs glycémiques" icon={<Target className="h-5 w-5" />} subtitle="Utilisés pour le temps dans la cible et les alertes" />
          <div className="space-y-4 p-5">
            {verrou && <Notice tone="blue" title="Fixés par votre médecin"><Lock className="mr-1 inline h-3.5 w-3.5" />Contactez-le pour les modifier.</Notice>}
            <div className="grid grid-cols-2 gap-3">
              <Field label="Minimum (g/L)"><Input value={obj.min} onChange={(e) => setObj({ ...obj, min: e.target.value })} disabled={verrou} inputMode="decimal" /></Field>
              <Field label="Maximum (g/L)"><Input value={obj.max} onChange={(e) => setObj({ ...obj, max: e.target.value })} disabled={verrou} inputMode="decimal" /></Field>
            </div>
            <p className="text-sm text-ink-500">Objectif d'HbA1c : <b className="text-ink-800">{num(profil?.hba1c_objectif, 1)} %</b> (défini par votre médecin)</p>
            {!verrou && <Button onClick={saveObj} loading={busy === "obj"}>Enregistrer</Button>}
          </div>
        </Card>

        <Card id="ia">
          <CardHeader title="Analyse IA" icon={<BrainCircuit className="h-5 w-5" />} subtitle="Score de risque de déséquilibre à 30 jours" />
          <div className="space-y-4 p-5">
            <Toggle checked={!!profil?.consentement_ia} disabled={busy === "ia"} onChange={ia} label="J'autorise l'analyse de mes données par le modèle" description="Nécessite 14 jours de mesures. Révocable à tout moment. Vos soignants ne voient le score que si vous leur partagez « Analyse IA »." />
            {preds?.items?.[0] && <RiskCard prediction={preds.items[0]} compact />}
          </div>
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader title="Notifications" icon={<BellRing className="h-5 w-5" />} subtitle="Les alertes critiques restent toujours actives, même en heures silencieuses." />
          {p && (
            <div className="grid gap-6 p-5 lg:grid-cols-2">
              <div className="divide-y divide-ink-100">
                <Toggle checked={p.canal_sms} onChange={(v) => setP({ ...p, canal_sms: v })} label="SMS" description="Alertes importantes et rappels" />
                <Toggle checked={p.canal_email} onChange={(v) => setP({ ...p, canal_email: v })} label="E-mail" />
                <Toggle checked={p.rappels_traitement} onChange={(v) => setP({ ...p, rappels_traitement: v })} label="Rappels de prise" description="À l'heure prévue, puis relance 30 min après" />
                <Toggle checked={p.rappels_mesure} onChange={(v) => setP({ ...p, rappels_mesure: v })} label="Rappels de mesure" description="Si aucune glycémie n'est saisie au créneau habituel" />
                <Toggle checked={p.economie_donnees} onChange={(v) => setP({ ...p, economie_donnees: v })} label="Économie de données" description="Graphiques chargés à la demande" />
              </div>
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-3">
                  <Field label="Silence à partir de"><Input type="time" value={p.silence_debut} onChange={(e) => setP({ ...p, silence_debut: e.target.value })} /></Field>
                  <Field label="Jusqu'à"><Input type="time" value={p.silence_fin} onChange={(e) => setP({ ...p, silence_fin: e.target.value })} /></Field>
                </div>
                <Field label="Créneaux habituels de mesure">
                  <div className="flex flex-wrap gap-2">
                    {p.creneaux_mesure.map((c: string, i: number) => (
                      <Input key={i} type="time" value={c} className="w-32" onChange={(e) => { const x = [...p.creneaux_mesure]; x[i] = e.target.value; setP({ ...p, creneaux_mesure: x }); }} />
                    ))}
                    {p.creneaux_mesure.length < 6 && <Button size="sm" variant="secondary" onClick={() => setP({ ...p, creneaux_mesure: [...p.creneaux_mesure, "12:00"] })}>+ Créneau</Button>}
                  </div>
                </Field>
                <Button onClick={savePrefs} loading={busy === "prefs"}>Enregistrer les préférences</Button>
              </div>
            </div>
          )}
        </Card>

        <Card className="lg:col-span-2">
          <CardHeader title="Exporter mon dossier" icon={<Download className="h-5 w-5" />} subtitle="Toutes vos mesures, alertes et habitudes. Chaque export est tracé." />
          <div className="flex flex-wrap gap-3 p-5">
            <Button variant="secondary" onClick={() => exporter("pdf")} loading={busy === "pdf"} icon={<FileText className="h-4 w-4" />}>Télécharger en PDF</Button>
            <Button variant="secondary" onClick={() => exporter("csv")} loading={busy === "csv"} icon={<FileSpreadsheet className="h-4 w-4" />}>Télécharger en CSV</Button>
            <Link href="/patient/soignants" className="ml-auto self-center text-sm font-semibold text-brand-700 hover:underline">Voir qui a consulté mes données →</Link>
          </div>
        </Card>

        <Card className="p-5 lg:col-span-2">
          <p className="font-display text-[17px] font-bold">Saisie par SMS</p>
          <p className="mt-1 text-sm text-ink-500">Depuis votre numéro vérifié ({me?.telephone || "aucun numéro"}), envoyez :</p>
          <div className="mt-3 flex flex-wrap gap-2 font-mono text-sm">{["GLY 1,05 JEUN", "GLY 1,40 APRES", "TA 130/80", "POIDS 72,5"].map((x) => <span key={x} className="rounded-xl bg-ink-100 px-3 py-1.5 font-semibold">{x}</span>)}</div>
          {!me?.telephone_verifie && <p className="mt-3 text-sm font-medium text-amber-700">Ajoutez et vérifiez votre numéro dans « Sécurité du compte » ci-dessous pour activer la saisie par SMS.</p>}
        </Card>
      </div>
      <h2 id="securite" className="mb-3 mt-8 text-xl font-extrabold">Sécurité du compte</h2>
      <AccountSecurity />
    </>
  );
}
