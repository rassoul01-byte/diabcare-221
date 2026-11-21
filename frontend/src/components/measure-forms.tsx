"use client";

import { Activity, Apple, Droplet, FlaskConical, HeartPulse, Moon, Scale, Sun, Sunrise, Syringe, Utensils } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { errMsg } from "@/lib/api";
import { glyZone, localInput, today, toIso, zoneColor } from "@/lib/format";
import { refreshAll } from "@/lib/hooks";
import { saveMeasure } from "@/lib/offline";
import { Button, Field, Input, Modal, Notice, Segmented, Select, Textarea, cx, useToast } from "./ui";

export type MeasureType = "glycemies" | "tensions" | "poids" | "hba1c" | "insuline" | "repas" | "activites" | "examens";

export const MEASURE_META: Record<MeasureType, { label: string; icon: any; color: string }> = {
  glycemies: { label: "Glycémie", icon: Droplet, color: "text-brand-700 bg-brand-50" },
  tensions: { label: "Tension", icon: HeartPulse, color: "text-rose-600 bg-rose-50" },
  poids: { label: "Poids", icon: Scale, color: "text-violet-600 bg-violet-50" },
  hba1c: { label: "HbA1c", icon: FlaskConical, color: "text-sky-600 bg-sky-50" },
  insuline: { label: "Insuline", icon: Syringe, color: "text-sun-600 bg-sun-50" },
  repas: { label: "Repas", icon: Utensils, color: "text-amber-600 bg-amber-50" },
  activites: { label: "Activité", icon: Activity, color: "text-emerald-600 bg-emerald-50" },
  examens: { label: "Examen", icon: FlaskConical, color: "text-indigo-600 bg-indigo-50" },
};

function defaultContext() {
  const h = new Date().getHours();
  if (h < 10) return "A_JEUN";
  if (h >= 21 || h < 4) return "COUCHER";
  return "APRES_REPAS";
}

/** GLY-01 : saisie en 3 actions — valeur, contexte (pré-sélectionné selon l'heure), enregistrer */
function GlycemieForm({ value, set, cible }: any) {
  const v = Number(String(value.valeur).replace(",", "."));
  const gL = value.unite === "mmol/L" ? v * 0.18016 : v;
  const zone = v > 0 ? glyZone(gL, cible?.min, cible?.max) : null;
  return (
    <div className="space-y-4">
      <div className="rounded-3xl bg-ink-50 p-5 text-center">
        <div className="flex items-baseline justify-center gap-2">
          <input
            autoFocus
            inputMode="decimal"
            value={value.valeur}
            onChange={(e) => set({ valeur: e.target.value.replace(/[^\d.,]/g, "") })}
            placeholder={value.unite === "g/L" ? "1,05" : "5,8"}
            aria-label="Valeur de glycémie"
            className="w-44 bg-transparent text-center font-display text-6xl font-extrabold text-ink-950 outline-none placeholder:text-ink-300"
            style={{ color: zone ? zoneColor[zone] : undefined }}
          />
          <span className="text-lg font-bold text-ink-400">{value.unite}</span>
        </div>
        {zone && (
          <p className="mt-1 text-sm font-semibold" style={{ color: zoneColor[zone] }}>
            {{ bas: "Sous votre cible", cible: "Dans votre cible ✓", haut: "Au-dessus de votre cible", critique: "Valeur critique — suivez la conduite à tenir" }[zone]}
          </p>
        )}
        <Segmented size="sm" className="mx-auto mt-3 w-fit" value={value.unite} onChange={(u) => set({ unite: u })} options={[{ value: "g/L", label: "g/L" }, { value: "mmol/L", label: "mmol/L" }]} />
      </div>
      <div className="grid grid-cols-3 gap-2">
        {[
          ["A_JEUN", "À jeun", Sunrise], ["AVANT_REPAS", "Avant repas", Utensils], ["APRES_REPAS", "Après repas", Apple],
          ["COUCHER", "Coucher", Moon], ["NUIT", "Nuit", Moon], ["AUTRE", "Autre", Sun],
        ].map(([k, l, I]: any) => (
          <button key={k} type="button" onClick={() => set({ contexte: k })} className={cx("flex flex-col items-center gap-1 rounded-2xl border-2 px-2 py-2.5 text-[13px] font-semibold transition", value.contexte === k ? "border-brand-600 bg-brand-50 text-brand-800" : "border-ink-100 bg-white text-ink-600 hover:border-ink-200")}>
            <I className="h-5 w-5" />{l}
          </button>
        ))}
      </div>
    </div>
  );
}

const DT = ({ value, set, k = "le" }: any) => (
  <Field label="Date et heure"><Input type="datetime-local" value={value[k]} max={localInput()} onChange={(e) => set({ [k]: e.target.value })} required /></Field>
);

export function MeasureModal({ type, open, onClose, patientId, cible, lignesInsuline, onSaved }: { type: MeasureType; open: boolean; onClose: () => void; patientId: string; cible?: { min: number; max: number }; lignesInsuline?: any[]; onSaved?: (r: any) => void }) {
  const toast = useToast();
  const init = useMemo(() => ({
    glycemies: { valeur: "", unite: "g/L", contexte: defaultContext(), le: localInput(), commentaire: "" },
    tensions: { systolique: "", diastolique: "", frequence_cardiaque: "", le: localInput(), commentaire: "" },
    poids: { poids_kg: "", le: localInput() },
    hba1c: { valeur_pct: "", prelevee_le: today(), laboratoire: "", source: "LABORATOIRE" },
    insuline: { type_insuline: "LENTE", unites: "", le: localInput(), id_ligne: "" },
    repas: { type_repas: "DEJEUNER", description: "", glucides_estimes_g: "", le: localInput() },
    activites: { type_activite: "Marche", duree_min: "30", intensite: "MODEREE", le: localInput() },
    examens: { type_examen: "FOND_OEIL", realise_le: today(), resultat: "", prochaine_echeance: "" },
  } as Record<MeasureType, any>)[type], [type]);
  const [v, setV] = useState<any>(init);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (open) { setV(init); setErr(null); } }, [open, init]);
  const set = (p: any) => setV((s: any) => ({ ...s, ...p }));
  const n = (x: string) => (x === "" ? null : Number(String(x).replace(",", ".")));

  function payload() {
    switch (type) {
      case "glycemies": return { valeur: n(v.valeur), unite: v.unite, contexte: v.contexte, mesure_le: toIso(v.le), commentaire: v.commentaire || null };
      case "tensions": return { systolique: n(v.systolique), diastolique: n(v.diastolique), frequence_cardiaque: n(v.frequence_cardiaque), mesure_le: toIso(v.le), commentaire: v.commentaire || null };
      case "poids": return { poids_kg: n(v.poids_kg), mesure_le: toIso(v.le) };
      case "hba1c": return { valeur_pct: n(v.valeur_pct), prelevee_le: v.prelevee_le, laboratoire: v.laboratoire || null, source: v.source };
      case "insuline": return { type_insuline: v.type_insuline, unites: n(v.unites), injectee_le: toIso(v.le), id_ligne: v.id_ligne || null };
      case "repas": return { type_repas: v.type_repas, description: v.description || null, glucides_estimes_g: n(v.glucides_estimes_g), repas_le: toIso(v.le) };
      case "activites": return { type_activite: v.type_activite, duree_min: n(v.duree_min), intensite: v.intensite, realisee_le: toIso(v.le) };
      case "examens": return { type_examen: v.type_examen, realise_le: v.realise_le, resultat: v.resultat || null, prochaine_echeance: v.prochaine_echeance || null };
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setBusy(true);
    try {
      const r = await saveMeasure(type, patientId, payload() as any);
      if (r.offline) toast("info", "Hors-ligne : mesure enregistrée sur l'appareil, elle sera envoyée automatiquement.");
      else {
        const al = r.result?.alertes?.[0];
        if (al) toast(al.gravite === "CRITIQUE" || al.gravite === "ELEVEE" ? "error" : "warning", al.message);
        else toast("success", `${MEASURE_META[type].label} enregistrée`);
        onSaved?.(r.result);
      }
      refreshAll();
      onClose();
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setBusy(false);
    }
  }
  const M = MEASURE_META[type];

  return (
    <Modal open={open} onClose={onClose} title={<span className="flex items-center gap-3"><span className={cx("grid h-10 w-10 place-items-center rounded-2xl", M.color)}><M.icon className="h-5 w-5" /></span>{`Nouvelle mesure · ${M.label}`}</span>}>
      <form id="mf" onSubmit={submit} className="space-y-4">
        {err && <Notice tone="red">{err}</Notice>}
        {type === "glycemies" && <><GlycemieForm value={v} set={set} cible={cible} /><details className="text-sm"><summary className="cursor-pointer font-semibold text-ink-500">Heure, commentaire…</summary><div className="mt-3 space-y-3"><DT value={v} set={set} /><Field label="Commentaire"><Input value={v.commentaire} onChange={(e) => set({ commentaire: e.target.value })} placeholder="Ex. après le sport" /></Field></div></details></>}
        {type === "tensions" && (
          <>
            <div className="grid grid-cols-3 gap-3">
              <Field label="Systolique"><Input autoFocus inputMode="numeric" value={v.systolique} onChange={(e) => set({ systolique: e.target.value })} placeholder="130" required /></Field>
              <Field label="Diastolique"><Input inputMode="numeric" value={v.diastolique} onChange={(e) => set({ diastolique: e.target.value })} placeholder="80" required /></Field>
              <Field label="Pouls"><Input inputMode="numeric" value={v.frequence_cardiaque} onChange={(e) => set({ frequence_cardiaque: e.target.value })} placeholder="72" /></Field>
            </div>
            <DT value={v} set={set} />
          </>
        )}
        {type === "poids" && <><Field label="Poids (kg)"><Input autoFocus inputMode="decimal" value={v.poids_kg} onChange={(e) => set({ poids_kg: e.target.value })} placeholder="72,5" required /></Field><DT value={v} set={set} /></>}
        {type === "hba1c" && (
          <>
            <div className="grid grid-cols-2 gap-3">
              <Field label="HbA1c (%)"><Input autoFocus inputMode="decimal" value={v.valeur_pct} onChange={(e) => set({ valeur_pct: e.target.value })} placeholder="7,2" required /></Field>
              <Field label="Date du prélèvement"><Input type="date" max={today()} value={v.prelevee_le} onChange={(e) => set({ prelevee_le: e.target.value })} required /></Field>
            </div>
            <Field label="Laboratoire"><Input value={v.laboratoire} onChange={(e) => set({ laboratoire: e.target.value })} placeholder="Laboratoire…" /></Field>
            <Field label="Source"><Segmented value={v.source} onChange={(s) => set({ source: s })} options={[{ value: "LABORATOIRE", label: "Résultat labo" }, { value: "PATIENT", label: "Saisie libre" }]} /></Field>
          </>
        )}
        {type === "insuline" && (
          <>
            <Field label="Type"><Segmented value={v.type_insuline} onChange={(s) => set({ type_insuline: s })} options={[{ value: "RAPIDE", label: "Rapide" }, { value: "LENTE", label: "Lente" }, { value: "MIXTE", label: "Mixte" }]} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Unités (UI)"><Input autoFocus inputMode="decimal" value={v.unites} onChange={(e) => set({ unites: e.target.value })} placeholder="10" required /></Field>
              <DT value={v} set={set} />
            </div>
            {!!lignesInsuline?.length && (
              <Field label="Prescription liée" hint="Permet de vérifier l'écart avec la dose prescrite">
                <Select value={v.id_ligne} onChange={(e) => set({ id_ligne: e.target.value })}>
                  <option value="">— Aucune —</option>
                  {lignesInsuline.map((l) => <option key={l.id_ligne} value={l.id_ligne}>{l.nom_commercial} · {l.posologie}</option>)}
                </Select>
              </Field>
            )}
          </>
        )}
        {type === "repas" && (
          <>
            <Field label="Repas"><Segmented value={v.type_repas} onChange={(s) => set({ type_repas: s })} options={[{ value: "PETIT_DEJEUNER", label: "Matin" }, { value: "DEJEUNER", label: "Midi" }, { value: "DINER", label: "Soir" }, { value: "COLLATION", label: "Collation" }]} /></Field>
            <Field label="Description"><Input autoFocus value={v.description} onChange={(e) => set({ description: e.target.value })} placeholder="Thiéboudienne, fonio, mafé…" /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Glucides estimés (g)" hint="Facultatif"><Input inputMode="numeric" value={v.glucides_estimes_g} onChange={(e) => set({ glucides_estimes_g: e.target.value })} /></Field>
              <DT value={v} set={set} />
            </div>
          </>
        )}
        {type === "activites" && (
          <>
            <Field label="Activité"><Input autoFocus value={v.type_activite} onChange={(e) => set({ type_activite: e.target.value })} list="acts" required /><datalist id="acts">{["Marche", "Marche rapide", "Course", "Football", "Lutte", "Danse", "Vélo", "Natation", "Jardinage"].map((a) => <option key={a} value={a} />)}</datalist></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Durée (min)"><Input inputMode="numeric" value={v.duree_min} onChange={(e) => set({ duree_min: e.target.value })} required /></Field>
              <DT value={v} set={set} />
            </div>
            <Field label="Intensité"><Segmented value={v.intensite} onChange={(s) => set({ intensite: s })} options={[{ value: "LEGERE", label: "Légère" }, { value: "MODEREE", label: "Modérée" }, { value: "INTENSE", label: "Intense" }]} /></Field>
          </>
        )}
        {type === "examens" && (
          <>
            <Field label="Examen">
              <Select value={v.type_examen} onChange={(e) => set({ type_examen: e.target.value })}>
                {[["FOND_OEIL", "Fond d'œil"], ["PIEDS", "Examen des pieds"], ["FONCTION_RENALE", "Fonction rénale"], ["BILAN_LIPIDIQUE", "Bilan lipidique"], ["DENTAIRE", "Bilan dentaire"], ["AUTRE", "Autre"]].map(([k, l]) => <option key={k} value={k}>{l}</option>)}
              </Select>
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Réalisé le"><Input type="date" max={today()} value={v.realise_le} onChange={(e) => set({ realise_le: e.target.value })} required /></Field>
              <Field label="Prochaine échéance" hint="Par défaut : +1 an"><Input type="date" value={v.prochaine_echeance} onChange={(e) => set({ prochaine_echeance: e.target.value })} /></Field>
            </div>
            <Field label="Résultat"><Textarea value={v.resultat} onChange={(e) => set({ resultat: e.target.value })} placeholder="Normal, à surveiller…" /></Field>
          </>
        )}
      </form>
      <div className="pb-safe sticky bottom-0 -mx-6 mt-4 flex gap-2 border-t border-ink-100 bg-white px-6 pt-4">
        <Button variant="secondary" onClick={onClose} className="flex-1">Annuler</Button>
        <Button type="submit" form="mf" loading={busy} className="flex-[2]">Enregistrer</Button>
      </div>
    </Modal>
  );
}
