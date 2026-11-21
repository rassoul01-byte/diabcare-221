"use client";

import { Pencil, Plus, Syringe } from "lucide-react";
import { useState } from "react";
import { Badge, Button, Card, Field, Input, Modal, Notice, PageHeader, Select, Skeleton, Toggle, useToast } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { label } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

function Editor({ med, onClose }: { med?: any; onClose: () => void }) {
  const [f, setF] = useState<any>(med ? { ...med, forme: med.forme || "", dosage: med.dosage || "", type_insuline: med.type_insuline || "" } : { nom_commercial: "", dci: "", forme: "Comprimé", dosage: "", est_insuline: false, type_insuline: "", actif: true });
  const [err, setErr] = useState<string | null>(null);
  const toast = useToast();
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const body = { nom_commercial: f.nom_commercial, dci: f.dci, forme: f.forme || null, dosage: f.dosage || null, est_insuline: f.est_insuline, type_insuline: f.est_insuline ? f.type_insuline || "AUTRE" : null, actif: f.actif };
    try {
      if (med) await api(`/admin/medicaments/${med.id_medicament}`, { method: "PUT", body });
      else await api("/admin/medicaments", { method: "POST", body });
      toast("success", "Catalogue mis à jour");
      refreshAll();
      onClose();
    } catch (e) { setErr(errMsg(e)); }
  }
  return (
    <Modal open onClose={onClose} title={med ? "Modifier le médicament" : "Ajouter un médicament"} footer={<><Button variant="secondary" onClick={onClose} className="flex-1">Annuler</Button><Button type="submit" form="med" className="flex-[2]">Enregistrer</Button></>}>
      <form id="med" onSubmit={submit} className="space-y-4">
        {err && <Notice tone="red">{err}</Notice>}
        <div className="grid grid-cols-2 gap-3">
          <Field label="Nom commercial"><Input value={f.nom_commercial} onChange={(e) => setF({ ...f, nom_commercial: e.target.value })} required /></Field>
          <Field label="DCI"><Input value={f.dci} onChange={(e) => setF({ ...f, dci: e.target.value })} required /></Field>
          <Field label="Forme"><Input value={f.forme} onChange={(e) => setF({ ...f, forme: e.target.value })} /></Field>
          <Field label="Dosage"><Input value={f.dosage} onChange={(e) => setF({ ...f, dosage: e.target.value })} /></Field>
        </div>
        <Toggle checked={f.est_insuline} onChange={(v) => setF({ ...f, est_insuline: v })} label="Insuline" />
        {f.est_insuline && <Field label="Type d'insuline"><Select value={f.type_insuline} onChange={(e) => setF({ ...f, type_insuline: e.target.value })}>{["RAPIDE", "LENTE", "MIXTE", "AUTRE"].map((t) => <option key={t} value={t}>{label("type_insuline", t)}</option>)}</Select></Field>}
        <Toggle checked={f.actif} onChange={(v) => setF({ ...f, actif: v })} label="Actif" description="Un médicament désactivé ne peut plus être prescrit" />
      </form>
    </Modal>
  );
}

export default function Medicaments() {
  const { data } = useApi<any[]>("/admin/medicaments");
  const [ed, setEd] = useState<{ m?: any } | null>(null);
  return (
    <>
      <PageHeader eyebrow="ADM-05" title="Catalogue des médicaments" action={<Button onClick={() => setEd({})} icon={<Plus className="h-4 w-4" />}>Ajouter</Button>} />
      {!data ? <Skeleton className="h-80" /> : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {data.map((m) => (
            <Card key={m.id_medicament} className={`flex items-center gap-3 p-4 ${!m.actif ? "opacity-50" : ""}`}>
              <div className={`grid h-11 w-11 place-items-center rounded-2xl ${m.est_insuline ? "bg-sun-50 text-sun-600" : "bg-brand-50 text-brand-700"}`}>{m.est_insuline ? <Syringe className="h-5 w-5" /> : <span className="font-display text-sm font-bold">{m.nom_commercial.slice(0, 2)}</span>}</div>
              <div className="min-w-0 flex-1"><p className="truncate font-semibold">{m.nom_commercial} <span className="font-normal text-ink-500">{m.dosage}</span></p><p className="truncate text-sm text-ink-500">{m.dci} · {m.forme}</p></div>
              {!m.actif && <Badge tone="gray">inactif</Badge>}
              <button onClick={() => setEd({ m })} className="rounded-lg p-2 text-ink-400 hover:bg-ink-100" aria-label="Modifier"><Pencil className="h-4 w-4" /></button>
            </Card>
          ))}
        </div>
      )}
      {ed && <Editor med={ed.m} onClose={() => setEd(null)} />}
    </>
  );
}
