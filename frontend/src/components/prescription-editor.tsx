"use client";

import { Plus, Trash2 } from "lucide-react";
import { useEffect, useState } from "react";
import { api, errMsg } from "@/lib/api";
import { today } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";
import { Button, Field, Input, Modal, Notice, Select, Textarea, useToast } from "./ui";

const PRESETS: Record<number, string[]> = { 1: ["08:00"], 2: ["08:00", "20:00"], 3: ["08:00", "13:00", "20:00"], 4: ["07:00", "12:00", "17:00", "22:00"] };
type Ligne = { id_ligne?: string; id_medicament: string; posologie: string; dose_unites: string; frequence_par_jour: number; horaires: string[]; instructions: string; duree_jours: string };
const empty = (): Ligne => ({ id_medicament: "", posologie: "", dose_unites: "", frequence_par_jour: 2, horaires: PRESETS[2], instructions: "", duree_jours: "" });

export function PrescriptionEditor({ open, onClose, patientId, edit }: { open: boolean; onClose: () => void; patientId: string; edit?: any }) {
  const { data: meds } = useApi<any[]>(open ? "/medicaments" : null);
  const [debut, setDebut] = useState(today());
  const [fin, setFin] = useState("");
  const [notes, setNotes] = useState("");
  const [lignes, setLignes] = useState<Ligne[]>([empty()]);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();

  useEffect(() => {
    if (!open) return;
    setErr(null);
    if (edit) {
      setDebut(edit.date_debut); setFin(edit.date_fin || ""); setNotes(edit.notes || "");
      setLignes(edit.lignes.map((l: any) => ({ id_ligne: l.id_ligne, id_medicament: l.id_medicament, posologie: l.posologie, dose_unites: l.dose_unites ?? "", frequence_par_jour: l.frequence_par_jour, horaires: l.horaires.map((h: string) => h.slice(0, 5)), instructions: l.instructions || "", duree_jours: l.duree_jours ?? "" })));
    } else { setDebut(today()); const f = new Date(); f.setMonth(f.getMonth() + 3); setFin(f.toISOString().slice(0, 10)); setNotes(""); setLignes([empty()]); }
  }, [open, edit]);

  const upd = (i: number, p: Partial<Ligne>) => setLignes((ls) => ls.map((l, j) => (j === i ? { ...l, ...p } : l)));
  const isIns = (id: string) => meds?.find((m) => m.id_medicament === id)?.est_insuline;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    const body = {
      date_debut: debut, date_fin: fin || null, notes: notes || null,
      lignes: lignes.map((l) => ({ id_ligne: l.id_ligne, id_medicament: l.id_medicament, posologie: l.posologie, dose_unites: l.dose_unites === "" ? null : Number(l.dose_unites), frequence_par_jour: l.frequence_par_jour, horaires: l.horaires, instructions: l.instructions || null, duree_jours: l.duree_jours === "" ? null : Number(l.duree_jours) })),
    };
    try {
      if (edit) await api(`/prescriptions/${edit.id_prescription}`, { method: "PUT", body });
      else await api(`/patients/${patientId}/prescriptions`, { method: "POST", body });
      toast("success", edit ? "Prescription modifiée (nouvelle version)" : "Prescription créée — le patient est notifié et les rappels programmés");
      refreshAll();
      onClose();
    } catch (e) { setErr(errMsg(e)); } finally { setBusy(false); }
  }

  return (
    <Modal open={open} onClose={onClose} wide title={edit ? `Modifier la prescription (v${edit.version})` : "Nouvelle prescription"} footer={<><Button variant="secondary" onClick={onClose} className="flex-1">Annuler</Button><Button type="submit" form="presc" loading={busy} className="flex-[2]">{edit ? "Enregistrer la nouvelle version" : "Prescrire"}</Button></>}>
      <form id="presc" onSubmit={submit} className="space-y-5">
        {err && <Notice tone="red">{err}</Notice>}
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Début"><Input type="date" value={debut} onChange={(e) => setDebut(e.target.value)} required /></Field>
          <Field label="Fin"><Input type="date" value={fin} min={debut} onChange={(e) => setFin(e.target.value)} /></Field>
        </div>
        {lignes.map((l, i) => (
          <div key={i} className="space-y-3 rounded-3xl border border-ink-200 bg-ink-50/50 p-4">
            <div className="flex items-center justify-between"><p className="text-sm font-bold text-ink-700">Médicament {i + 1}</p>{lignes.length > 1 && <button type="button" onClick={() => setLignes(lignes.filter((_, j) => j !== i))} className="rounded-lg p-1.5 text-ink-400 hover:bg-rose-50 hover:text-rose-600" aria-label="Retirer"><Trash2 className="h-4 w-4" /></button>}</div>
            <Field label="Médicament">
              <Select value={l.id_medicament} onChange={(e) => upd(i, { id_medicament: e.target.value })} required>
                <option value="">— Choisir dans le catalogue —</option>
                {(meds || []).map((m) => <option key={m.id_medicament} value={m.id_medicament}>{m.nom_commercial} {m.dosage} · {m.dci}{m.est_insuline ? " (insuline)" : ""}</option>)}
              </Select>
            </Field>
            <div className="grid gap-3 sm:grid-cols-[2fr_1fr]">
              <Field label="Posologie"><Input value={l.posologie} onChange={(e) => upd(i, { posologie: e.target.value })} required placeholder="1 comprimé matin et soir" /></Field>
              <Field label={isIns(l.id_medicament) ? "Dose (UI) *" : "Dose (unités)"} hint={isIns(l.id_medicament) ? "Sert à détecter les doses atypiques" : undefined}><Input inputMode="decimal" value={l.dose_unites} onChange={(e) => upd(i, { dose_unites: e.target.value })} required={!!isIns(l.id_medicament)} /></Field>
            </div>
            <div className="grid gap-3 sm:grid-cols-[1fr_2fr]">
              <Field label="Prises / jour"><Select value={l.frequence_par_jour} onChange={(e) => { const f = Number(e.target.value); upd(i, { frequence_par_jour: f, horaires: PRESETS[f] || Array.from({ length: f }, (_, k) => `${String(6 + k * Math.floor(16 / f)).padStart(2, "0")}:00`) }); }}>{[1, 2, 3, 4, 5, 6].map((n) => <option key={n} value={n}>{n}×</option>)}</Select></Field>
              <Field label="Horaires"><div className="flex flex-wrap gap-2">{l.horaires.map((h, k) => <Input key={k} type="time" value={h} className="w-28" onChange={(e) => { const hs = [...l.horaires]; hs[k] = e.target.value; upd(i, { horaires: hs }); }} />)}</div></Field>
            </div>
            <div className="grid gap-3 sm:grid-cols-[2fr_1fr]">
              <Field label="Instructions"><Input value={l.instructions} onChange={(e) => upd(i, { instructions: e.target.value })} placeholder="Pendant le repas" /></Field>
              <Field label="Durée (jours)"><Input inputMode="numeric" value={l.duree_jours} onChange={(e) => upd(i, { duree_jours: e.target.value })} placeholder="—" /></Field>
            </div>
          </div>
        ))}
        <Button type="button" variant="secondary" onClick={() => setLignes([...lignes, empty()])} icon={<Plus className="h-4 w-4" />}>Ajouter un médicament</Button>
        <Field label="Notes pour le patient"><Textarea value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Conseils, contrôles à prévoir…" /></Field>
        <p className="text-xs text-ink-500">Les prises sont générées automatiquement selon les horaires ; une prise non déclarée est marquée oubliée après 6 h. Prescription non opposable (hors périmètre V1).</p>
      </form>
    </Modal>
  );
}
