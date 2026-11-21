"use client";

import { History, Pencil, Plus, ShieldAlert, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { Badge, Button, Card, Field, Input, Modal, Notice, PageHeader, Select, Skeleton, Toggle, graviteTone, useToast } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { dateTimeFr, label, num } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

const EMPTY = { code: "", libelle: "", indicateur: "glycemie", operateur: ">", seuil: "", seuil_secondaire: "", seuil_min: "", seuil_max: "", mode_evaluation: "VALEUR", utilise_cible_patient: false, nb_consecutif: 1, fenetre_jours: "", gravite: "MODEREE", message_modele: "", active: true, validee_medicalement: false };

function Editor({ open, onClose, regle }: { open: boolean; onClose: () => void; regle?: any }) {
  const [f, setF] = useState<any>(regle ? { ...EMPTY, ...Object.fromEntries(Object.entries(regle).map(([k, v]) => [k, v ?? ""])) } : EMPTY);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  const set = (k: string) => (e: any) => setF({ ...f, [k]: e.target.value });
  const n = (v: any) => (v === "" || v === null ? null : Number(String(v).replace(",", ".")));
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    const body = { ...f, seuil: n(f.seuil), seuil_secondaire: n(f.seuil_secondaire), seuil_min: n(f.seuil_min), seuil_max: n(f.seuil_max), nb_consecutif: Number(f.nb_consecutif), fenetre_jours: n(f.fenetre_jours) };
    ["id_regle", "version", "created_at", "updated_at"].forEach((k) => delete body[k]);
    try {
      if (regle) await api(`/admin/regles-alerte/${regle.id_regle}`, { method: "PUT", body });
      else await api("/admin/regles-alerte", { method: "POST", body });
      toast("success", regle ? "Règle modifiée — nouvelle version enregistrée" : "Règle créée");
      refreshAll();
      onClose();
    } catch (e) { setErr(errMsg(e)); } finally { setBusy(false); }
  }
  const between = ["BETWEEN", "OUTSIDE"].includes(f.operateur);
  return (
    <Modal open={open} onClose={onClose} wide title={regle ? `Modifier ${regle.code}` : "Nouvelle règle"} footer={<><Button variant="secondary" onClick={onClose} className="flex-1">Annuler</Button><Button type="submit" form="rg" loading={busy} className="flex-[2]">Enregistrer</Button></>}>
      <form id="rg" onSubmit={submit} className="space-y-4">
        {err && <Notice tone="red">{err}</Notice>}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Code"><Input value={f.code} onChange={set("code")} required pattern="[A-Z0-9_]{3,50}" /></Field>
          <Field label="Libellé"><Input value={f.libelle} onChange={set("libelle")} required /></Field>
          <Field label="Indicateur"><Select value={f.indicateur} onChange={set("indicateur")}>{["glycemie", "tension", "poids", "hba1c", "observance", "examen", "insuline"].map((i) => <option key={i} value={i}>{label("indicateur", i)}</option>)}</Select></Field>
          <Field label="Gravité"><Select value={f.gravite} onChange={set("gravite")}>{["INFO", "MODEREE", "ELEVEE", "CRITIQUE"].map((g) => <option key={g} value={g}>{label("gravite", g)}</option>)}</Select></Field>
          <Field label="Opérateur"><Select value={f.operateur} onChange={set("operateur")}>{["<", "<=", ">", ">=", "BETWEEN", "OUTSIDE"].map((o) => <option key={o}>{o}</option>)}</Select></Field>
          <Field label="Mode"><Select value={f.mode_evaluation} onChange={set("mode_evaluation")}>{["VALEUR", "MOYENNE", "VARIATION_PCT", "ANCIENNETE_JOURS", "ECART_PCT"].map((o) => <option key={o}>{o}</option>)}</Select></Field>
          {between ? <><Field label="Seuil min"><Input value={f.seuil_min} onChange={set("seuil_min")} /></Field><Field label="Seuil max"><Input value={f.seuil_max} onChange={set("seuil_max")} /></Field></>
            : <><Field label="Seuil"><Input value={f.seuil} onChange={set("seuil")} required /></Field><Field label="Seuil secondaire" hint="Ex. diastolique pour la tension"><Input value={f.seuil_secondaire} onChange={set("seuil_secondaire")} /></Field></>}
          <Field label="Mesures consécutives"><Input type="number" min={1} value={f.nb_consecutif} onChange={set("nb_consecutif")} /></Field>
          <Field label="Fenêtre (jours)"><Input value={f.fenetre_jours} onChange={set("fenetre_jours")} /></Field>
        </div>
        <Field label="Message" hint="Variables : {valeur}, {seuil}, {objectif}, {examen}, {prescrit}"><Input value={f.message_modele} onChange={set("message_modele")} required /></Field>
        <div className="grid gap-x-6 sm:grid-cols-2">
          <Toggle checked={f.active} onChange={(v) => setF({ ...f, active: v })} label="Active" />
          <Toggle checked={f.utilise_cible_patient} onChange={(v) => setF({ ...f, utilise_cible_patient: v })} label="Utiliser la cible du patient" />
          <Toggle checked={f.validee_medicalement} onChange={(v) => setF({ ...f, validee_medicalement: v })} label="Validée par un professionnel de santé" description="RG-20 : obligatoire avant production. Toute modification de seuil invalide la validation." />
        </div>
      </form>
    </Modal>
  );
}

function Versions({ regle, onClose }: { regle: any; onClose: () => void }) {
  const { data } = useApi<any[]>(`/admin/regles-alerte/${regle.id_regle}/versions`);
  return (
    <Modal open onClose={onClose} title={`Historique · ${regle.code}`}>
      <div className="space-y-2">{(data || []).map((v) => <div key={v.version} className="rounded-2xl bg-ink-50 p-3 text-sm"><p className="font-semibold">Version {v.version} · {dateTimeFr(v.cree_le)}</p><p className="text-ink-600">Seuil {num(v.contenu.seuil)} {v.contenu.seuil_secondaire != null && `/ ${num(v.contenu.seuil_secondaire)}`} · {label("gravite", v.contenu.gravite)} · {v.contenu.active ? "active" : "inactive"} · {v.contenu.validee_medicalement ? "validée" : "non validée"}</p></div>)}</div>
    </Modal>
  );
}

export default function Regles() {
  const { data } = useApi<any[]>("/admin/regles-alerte");
  const [ed, setEd] = useState<{ r?: any } | null>(null);
  const [hist, setHist] = useState<any>(null);
  const nonValidees = (data || []).filter((r) => r.active && !r.validee_medicalement).length;
  return (
    <>
      <PageHeader eyebrow="ADM-02" title="Règles de détection" subtitle="Seuils paramétrables, versionnés automatiquement à chaque modification." action={<Button onClick={() => setEd({})} icon={<Plus className="h-4 w-4" />}>Nouvelle règle</Button>} />
      {nonValidees > 0 && <Notice tone="amber" className="mb-5" title={`${nonValidees} règle(s) active(s) non validée(s) médicalement`}>RG-20 : les seuils par défaut doivent être validés par un professionnel de santé avant la mise en production.</Notice>}
      {!data ? <Skeleton className="h-80" /> : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead><tr className="text-left text-xs font-semibold uppercase tracking-wider text-ink-400"><th className="px-5 py-3">Règle</th><th className="px-3">Indicateur</th><th className="px-3">Condition</th><th className="px-3">Gravité</th><th className="px-3">Statut</th><th className="px-3">v</th><th /></tr></thead>
            <tbody>
              {data.map((r) => (
                <tr key={r.id_regle} className="border-t border-ink-100 hover:bg-ink-50/60">
                  <td className="px-5 py-3"><p className="font-semibold text-ink-900">{r.libelle}</p><p className="font-mono text-xs text-ink-400">{r.code}</p></td>
                  <td className="px-3">{label("indicateur", r.indicateur)}</td>
                  <td className="whitespace-nowrap px-3 font-mono text-xs">{r.operateur} {num(r.seuil)}{r.seuil_secondaire != null && ` / ${num(r.seuil_secondaire)}`}{r.nb_consecutif > 1 && ` ×${r.nb_consecutif}`}{r.fenetre_jours && ` · ${r.fenetre_jours} j`}{r.utilise_cible_patient && " · cible patient"}</td>
                  <td className="px-3"><Badge tone={graviteTone[r.gravite]}>{label("gravite", r.gravite)}</Badge></td>
                  <td className="px-3"><div className="flex gap-1">{r.active ? <Badge tone="green">active</Badge> : <Badge tone="gray">inactive</Badge>}{r.validee_medicalement ? <ShieldCheck className="h-5 w-5 text-brand-600" /> : <ShieldAlert className="h-5 w-5 text-amber-500" />}</div></td>
                  <td className="px-3 text-ink-500">{r.version}</td>
                  <td className="whitespace-nowrap px-3 text-right"><button onClick={() => setHist(r)} className="rounded-lg p-2 text-ink-400 hover:bg-ink-100" aria-label="Historique"><History className="h-4 w-4" /></button><button onClick={() => setEd({ r })} className="rounded-lg p-2 text-ink-400 hover:bg-ink-100" aria-label="Modifier"><Pencil className="h-4 w-4" /></button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      {ed && <Editor open onClose={() => setEd(null)} regle={ed.r} />}
      {hist && <Versions regle={hist} onClose={() => setHist(null)} />}
    </>
  );
}
