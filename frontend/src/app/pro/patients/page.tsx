"use client";

import { Check, Search, UserPlus, Users, X } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { PatientRow } from "@/components/patient-row";
import { Avatar, Button, Card, Empty, Field, Input, Modal, Notice, PageHeader, Segmented, Skeleton, Textarea, useToast } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { relative } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

function Inviter({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [id, setId] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      await api("/suivis", { method: "POST", body: { identifiant_patient: id, message: msg || null } });
      toast("success", "Invitation envoyée au patient");
      refreshAll();
      onClose();
    } catch (e) { setErr(errMsg(e)); } finally { setBusy(false); }
  }
  return (
    <Modal open={open} onClose={onClose} title="Inviter un patient" footer={<><Button variant="secondary" onClick={onClose} className="flex-1">Annuler</Button><Button type="submit" form="inv" loading={busy} className="flex-[2]">Envoyer l'invitation</Button></>}>
      <form id="inv" onSubmit={submit} className="space-y-4">
        {err && <Notice tone="red">{err}</Notice>}
        <Field label="E-mail ou téléphone du patient" hint="Le patient doit avoir un compte actif. Il choisira ensuite les données qu'il vous partage."><Input value={id} onChange={(e) => setId(e.target.value)} required autoFocus /></Field>
        <Field label="Message"><Textarea value={msg} onChange={(e) => setMsg(e.target.value)} placeholder="Bonjour, suite à notre consultation…" /></Field>
      </form>
    </Modal>
  );
}

function Liste() {
  const params = useSearchParams();
  const [q, setQ] = useState("");
  const [risque, setRisque] = useState("");
  const [inv, setInv] = useState(false);
  useEffect(() => { if (params.get("inviter")) setInv(true); }, [params]);
  const { data, loading } = useApi<any[]>("/pro/patients", { q: q || undefined, risque: risque === "ALERTES" ? undefined : risque || undefined, avec_alertes: risque === "ALERTES" || undefined });
  const { data: suivis } = useApi<any[]>("/suivis", { statut: "EN_ATTENTE" });
  const toast = useToast();
  async function agir(s: any, action: string) {
    try {
      await api(`/suivis/${s.id_suivi}`, { method: "PATCH", body: { action } });
      toast("success", action === "ACCEPTER" ? "Suivi accepté — le patient va choisir ce qu'il partage" : "Demande refusée");
      refreshAll();
    } catch (e) { toast("error", errMsg(e)); }
  }
  return (
    <>
      <PageHeader eyebrow="Patientèle" title="Mes patients" subtitle="Liste filtrable par niveau de risque et alertes ouvertes." action={<Button onClick={() => setInv(true)} icon={<UserPlus className="h-4 w-4" />}>Inviter un patient</Button>} />
      {!!suivis?.length && (
        <Card className="mb-5 p-4">
          <p className="mb-2 px-1 text-sm font-bold text-ink-700">Demandes en attente</p>
          {suivis.map((s) => (
            <div key={s.id_suivi} className="flex flex-wrap items-center gap-3 rounded-2xl px-2 py-2.5 hover:bg-ink-50">
              <Avatar name={`${s.patient_prenom} ${s.patient_nom}`} className="h-9 w-9 text-xs" />
              <div className="min-w-0 flex-1"><p className="text-sm font-semibold">{s.patient_prenom} {s.patient_nom}</p><p className="truncate text-xs text-ink-500">{s.recu ? "souhaite être suivi(e)" : "invitation envoyée"} · {relative(s.created_at)}{s.message && ` · « ${s.message} »`}</p></div>
              {s.recu ? <div className="flex gap-2"><Button size="sm" variant="secondary" onClick={() => agir(s, "REFUSER")} icon={<X className="h-4 w-4" />}>Refuser</Button><Button size="sm" onClick={() => agir(s, "ACCEPTER")} icon={<Check className="h-4 w-4" />}>Accepter</Button></div> : <Button size="sm" variant="ghost" onClick={() => agir(s, "TERMINER")}>Annuler</Button>}
            </div>
          ))}
        </Card>
      )}
      <div className="mb-4 flex flex-col gap-3 lg:flex-row">
        <div className="relative flex-1"><Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" /><Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Rechercher un patient…" className="pl-10" /></div>
        <Segmented value={risque} onChange={setRisque} className="lg:w-[460px]" options={[{ value: "", label: "Tous" }, { value: "ALERTES", label: "Avec alertes" }, { value: "ELEVE", label: "Risque élevé" }, { value: "MODERE", label: "Modéré" }]} />
      </div>
      <Card className="p-2">
        {loading && !data ? <Skeleton className="m-3 h-60" /> : !data?.length ? <Empty icon={<Users className="h-6 w-6" />} title="Aucun patient" text="Invitez un patient ou modifiez les filtres." /> : data.map((p) => <PatientRow key={p.id_patient} p={p} />)}
      </Card>
      {inv && <Inviter open onClose={() => setInv(false)} />}
    </>
  );
}

export default function Page() {
  return <Suspense><Liste /></Suspense>;
}
