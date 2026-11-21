"use client";

import { useEffect, useState } from "react";
import { api, errMsg } from "@/lib/api";
import { Button, Field, Input, Notice, Segmented, Select, Toggle, useToast } from "./ui";

export function ProfilForm({ initial, onSaved, submitLabel = "Enregistrer" }: { initial?: any; onSaved?: () => void; submitLabel?: string }) {
  const [f, setF] = useState<any>({ nom: "", prenom: "", date_naissance: "", sexe: "F", type_diabete: "TYPE_2", date_diagnostic: "", taille_cm: "", region: "Dakar", contact_urgence_nom: "", contact_urgence_tel: "", sous_insuline: false });
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  useEffect(() => { if (initial) setF((s: any) => ({ ...s, ...Object.fromEntries(Object.entries(initial).map(([k, v]) => [k, v ?? ""])) })); }, [initial]);
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      await api("/patients/me", { method: "PUT", body: { ...f, date_diagnostic: f.date_diagnostic || null, taille_cm: f.taille_cm ? Number(f.taille_cm) : null, region: f.region || null, contact_urgence_nom: f.contact_urgence_nom || null, contact_urgence_tel: f.contact_urgence_tel || null } });
      toast("success", "Profil enregistré");
      onSaved?.();
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setBusy(false);
    }
  }
  const REGIONS = ["Dakar", "Thiès", "Saint-Louis", "Diourbel", "Kaolack", "Ziguinchor", "Louga", "Fatick", "Kolda", "Tambacounda", "Matam", "Kaffrine", "Kédougou", "Sédhiou"];
  return (
    <form onSubmit={submit} className="space-y-4">
      {err && <Notice tone="red">{err}</Notice>}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Prénom"><Input value={f.prenom} onChange={set("prenom")} required /></Field>
        <Field label="Nom"><Input value={f.nom} onChange={set("nom")} required /></Field>
        <Field label="Date de naissance" hint="Obligatoire pour activer les alertes"><Input type="date" value={f.date_naissance} onChange={set("date_naissance")} required max={new Date().toISOString().slice(0, 10)} /></Field>
        <Field label="Sexe"><Segmented value={f.sexe} onChange={(v) => setF({ ...f, sexe: v })} options={[{ value: "F", label: "Femme" }, { value: "M", label: "Homme" }]} /></Field>
        <Field label="Type de diabète" hint="Obligatoire pour activer les alertes">
          <Select value={f.type_diabete} onChange={set("type_diabete")}><option value="TYPE_1">Type 1</option><option value="TYPE_2">Type 2</option><option value="GESTATIONNEL">Gestationnel</option><option value="AUTRE">Autre</option></Select>
        </Field>
        <Field label="Date du diagnostic"><Input type="date" value={f.date_diagnostic} onChange={set("date_diagnostic")} /></Field>
        <Field label="Taille (cm)" hint="Pour calculer l'IMC"><Input inputMode="numeric" value={f.taille_cm} onChange={set("taille_cm")} placeholder="165" /></Field>
        <Field label="Région"><Select value={f.region} onChange={set("region")}>{REGIONS.map((r) => <option key={r}>{r}</option>)}</Select></Field>
        <Field label="Contact d'urgence"><Input value={f.contact_urgence_nom} onChange={set("contact_urgence_nom")} placeholder="Nom" /></Field>
        <Field label="Téléphone d'urgence"><Input type="tel" value={f.contact_urgence_tel} onChange={set("contact_urgence_tel")} placeholder="77 000 00 00" /></Field>
      </div>
      <Toggle checked={!!f.sous_insuline} onChange={(v) => setF({ ...f, sous_insuline: v })} label="Je suis sous insuline" description="Active le suivi des injections" />
      <Button type="submit" loading={busy} size="lg" className="w-full sm:w-auto">{submitLabel}</Button>
    </form>
  );
}
