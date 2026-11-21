"use client";

import { CalendarCheck, CalendarDays, CalendarPlus, Check, MapPin, Pencil, Video, X } from "lucide-react";
import { useMemo, useState } from "react";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateFr, label, localInput, timeFr, toIso } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";
import { Avatar, Badge, Button, Card, Empty, Field, Input, Modal, Notice, Segmented, Select, Skeleton, cx, useToast } from "./ui";

const tone: Record<string, any> = { PROPOSE: "amber", CONFIRME: "green", ANNULE: "gray", REALISE: "blue", MANQUE: "red" };

function RdvModal({ open, onClose, edit, presetPatient }: { open: boolean; onClose: () => void; edit?: any; presetPatient?: string }) {
  const { me } = useAuth();
  const isPro = me?.role === "PROFESSIONNEL";
  const { data: suivis } = useApi<any[]>(open ? "/suivis" : null, { statut: "ACTIF" });
  const start = edit ? new Date(edit.debut) : (() => { const d = new Date(); d.setDate(d.getDate() + 1); d.setHours(10, 0, 0, 0); return d; })();
  const [f, setF] = useState({ autre: presetPatient || "", debut: localInput(start), duree: edit ? String((new Date(edit.fin).getTime() - new Date(edit.debut).getTime()) / 60000) : "30", motif: edit?.motif || "", lieu: edit?.lieu_ou_lien || "", mode: edit?.lieu_ou_lien?.toLowerCase().includes("télé") ? "tele" : "cabinet" });
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    const debut = new Date(f.debut);
    const fin = new Date(debut.getTime() + Number(f.duree) * 60000);
    const lieu = f.mode === "tele" ? `Téléconsultation${f.lieu ? " — " + f.lieu : ""}` : f.lieu;
    try {
      if (edit) await api(`/rendez-vous/${edit.id_rdv}`, { method: "PATCH", body: { action: "MODIFIER", debut: debut.toISOString(), fin: fin.toISOString(), motif: f.motif || null, lieu_ou_lien: lieu || null } });
      else await api("/rendez-vous", { method: "POST", body: { [isPro ? "id_patient" : "id_professionnel"]: f.autre, debut: toIso(f.debut), fin: fin.toISOString(), motif: f.motif || null, lieu_ou_lien: lieu || null } });
      toast("success", edit ? "Nouvelle proposition envoyée" : "Proposition envoyée — en attente de confirmation");
      refreshAll();
      onClose();
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Modal open={open} onClose={onClose} title={edit ? "Modifier le rendez-vous" : "Proposer un rendez-vous"} footer={<><Button variant="secondary" onClick={onClose} className="flex-1">Annuler</Button><Button type="submit" form="rdv" loading={busy} className="flex-[2]">{edit ? "Proposer ce créneau" : "Envoyer la proposition"}</Button></>}>
      <form id="rdv" onSubmit={submit} className="space-y-4">
        {err && <Notice tone="red">{err}</Notice>}
        {!edit && (
          <Field label={isPro ? "Patient" : "Soignant"}>
            <Select value={f.autre} onChange={(e) => setF({ ...f, autre: e.target.value })} required>
              <option value="">— Choisir —</option>
              {(suivis || []).map((s) => <option key={s.id_suivi} value={isPro ? s.id_patient : s.id_professionnel}>{isPro ? `${s.patient_prenom} ${s.patient_nom}` : `${s.pro_prenom} ${s.pro_nom} · ${label("categorie", s.categorie)}`}</option>)}
            </Select>
            {suivis && !suivis.length && <p className="mt-1 text-xs text-amber-700">Un suivi actif est nécessaire pour programmer un rendez-vous.</p>}
          </Field>
        )}
        <div className="grid grid-cols-[1.6fr_1fr] gap-3">
          <Field label="Date et heure"><Input type="datetime-local" min={localInput()} value={f.debut} onChange={(e) => setF({ ...f, debut: e.target.value })} required /></Field>
          <Field label="Durée"><Select value={f.duree} onChange={(e) => setF({ ...f, duree: e.target.value })}>{["15", "20", "30", "45", "60"].map((d) => <option key={d} value={d}>{d} min</option>)}</Select></Field>
        </div>
        <Field label="Motif"><Input value={f.motif} onChange={(e) => setF({ ...f, motif: e.target.value })} placeholder="Bilan trimestriel, ajustement du traitement…" /></Field>
        <Segmented value={f.mode} onChange={(m) => setF({ ...f, mode: m })} options={[{ value: "cabinet", label: "Au cabinet", icon: <MapPin className="h-4 w-4" /> }, { value: "tele", label: "Téléconsultation", icon: <Video className="h-4 w-4" /> }]} />
        <Field label={f.mode === "tele" ? "Lien ou précision" : "Lieu"}><Input value={f.lieu} onChange={(e) => setF({ ...f, lieu: e.target.value })} placeholder={f.mode === "tele" ? "Lien envoyé par SMS" : "Cabinet, hôpital…"} /></Field>
        {edit && <Notice tone="amber">Le rendez-vous repassera « à confirmer » par l'autre partie.</Notice>}
      </form>
    </Modal>
  );
}

export function RdvView({ presetPatient }: { presetPatient?: string }) {
  const { me } = useAuth();
  const isPro = me?.role === "PROFESSIONNEL";
  const [filtre, setFiltre] = useState<"avenir" | "passes">("avenir");
  const { data, loading } = useApi<any[]>("/rendez-vous");
  const [modal, setModal] = useState<{ edit?: any } | null>(null);
  const toast = useToast();
  const now = Date.now();
  const list = useMemo(() => (data || []).filter((r) => (filtre === "avenir" ? new Date(r.fin).getTime() >= now && !["ANNULE"].includes(r.statut) : new Date(r.fin).getTime() < now || r.statut === "ANNULE")).sort((a, b) => (filtre === "avenir" ? 1 : -1) * (new Date(a.debut).getTime() - new Date(b.debut).getTime())), [data, filtre, now]);
  const groups = useMemo(() => {
    const g: Record<string, any[]> = {};
    list.forEach((r) => { const k = dateFr(r.debut, { weekday: "long", day: "numeric", month: "long" }); (g[k] ||= []).push(r); });
    return Object.entries(g);
  }, [list]);

  async function act(r: any, action: string) {
    if (action === "ANNULER" && !confirm("Annuler ce rendez-vous ? L'autre partie sera prévenue.")) return;
    try {
      await api(`/rendez-vous/${r.id_rdv}`, { method: "PATCH", body: { action } });
      toast("success", { CONFIRMER: "Rendez-vous confirmé — rappels programmés 24 h et 2 h avant", ANNULER: "Rendez-vous annulé", REALISE: "Marqué comme réalisé", MANQUE: "Marqué comme manqué" }[action] || "OK");
      refreshAll();
    } catch (e) {
      toast("error", errMsg(e));
    }
  }

  return (
    <>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <Segmented value={filtre} onChange={setFiltre} className="w-full sm:w-72" options={[{ value: "avenir", label: "À venir" }, { value: "passes", label: "Passés / annulés" }]} />
        <Button onClick={() => setModal({})} icon={<CalendarPlus className="h-4 w-4" />}>Proposer un rendez-vous</Button>
      </div>
      {loading && !data ? <Skeleton className="h-48" /> : !groups.length ? <Card><Empty icon={<CalendarDays className="h-6 w-6" />} title={filtre === "avenir" ? "Aucun rendez-vous à venir" : "Aucun rendez-vous passé"} /></Card> : (
        <div className="space-y-6">
          {groups.map(([day, rs]) => (
            <div key={day}>
              <p className="mb-2 text-sm font-bold capitalize text-ink-500">{day}</p>
              <div className="space-y-3">
                {rs.map((r) => {
                  const other = isPro ? `${r.patient_prenom} ${r.patient_nom}` : `${r.pro_prenom} ${r.pro_nom}`;
                  const aConfirmer = r.statut === "PROPOSE" && r.propose_par !== me?.role && new Date(r.debut).getTime() > now;
                  const passe = new Date(r.debut).getTime() < now;
                  return (
                    <Card key={r.id_rdv} className={cx("flex flex-col gap-4 p-4 sm:flex-row sm:items-center", aConfirmer && "ring-2 ring-amber-300")}>
                      <div className="flex items-center gap-4 sm:w-40">
                        <div className="text-center"><p className="font-display text-2xl font-extrabold text-ink-950">{timeFr(r.debut)}</p><p className="text-xs text-ink-400">→ {timeFr(r.fin)}</p></div>
                      </div>
                      <div className="flex min-w-0 flex-1 items-center gap-3">
                        <Avatar name={other} />
                        <div className="min-w-0">
                          <p className="truncate font-semibold text-ink-900">{isPro ? other : `Dr ${other}`}</p>
                          <p className="truncate text-sm text-ink-500">{r.motif || "Consultation"}{r.lieu_ou_lien && ` · ${r.lieu_ou_lien}`}</p>
                        </div>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={tone[r.statut]} dot>{aConfirmer ? "À confirmer par vous" : label("statut_rdv", r.statut)}</Badge>
                        {aConfirmer && <Button size="sm" onClick={() => act(r, "CONFIRMER")} icon={<Check className="h-4 w-4" />}>Confirmer</Button>}
                        {!passe && ["PROPOSE", "CONFIRME"].includes(r.statut) && <>
                          <Button size="sm" variant="ghost" onClick={() => setModal({ edit: r })} icon={<Pencil className="h-4 w-4" />}>Modifier</Button>
                          <Button size="sm" variant="ghost" onClick={() => act(r, "ANNULER")} icon={<X className="h-4 w-4" />}>Annuler</Button>
                        </>}
                        {isPro && passe && r.statut === "CONFIRME" && <>
                          <Button size="sm" variant="secondary" onClick={() => act(r, "REALISE")} icon={<CalendarCheck className="h-4 w-4" />}>Réalisé</Button>
                          <Button size="sm" variant="ghost" onClick={() => act(r, "MANQUE")}>Manqué</Button>
                        </>}
                      </div>
                    </Card>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      )}
      {modal && <RdvModal open onClose={() => setModal(null)} edit={modal.edit} presetPatient={presetPatient} />}
    </>
  );
}
