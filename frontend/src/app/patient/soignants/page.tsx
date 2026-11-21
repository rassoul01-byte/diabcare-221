"use client";

import { Check, Eye, HeartHandshake, Search, ShieldCheck, ShieldOff, UserPlus, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Avatar, Badge, Button, Card, CardHeader, Empty, Field, Input, Modal, Notice, PageHeader, Skeleton, Tabs, Toggle, Textarea, cx, useToast } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { dateTimeFr, label, relative } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

const PORTEES = ["GLYCEMIE", "TENSION", "POIDS", "HBA1C", "INSULINE", "BILAN", "ALIMENTATION", "ACTIVITE", "TRAITEMENTS", "IA"];
const SENSIBLE = new Set(["INSULINE", "HBA1C", "BILAN"]);

function Consents({ suivi }: { suivi: any }) {
  const [sel, setSel] = useState<string[]>(suivi.portees || []);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  useEffect(() => setSel(suivi.portees || []), [suivi.portees]);
  const dirty = JSON.stringify([...sel].sort()) !== JSON.stringify([...(suivi.portees || [])].sort());
  async function save(next = sel) {
    setBusy(true);
    try {
      const r = await api("/consentements", { method: "PUT", body: { id_professionnel: suivi.id_professionnel, portees: next } });
      toast("success", r.retirees.length ? "Accès retiré immédiatement" : "Partage mis à jour");
      refreshAll();
    } catch (e) {
      toast("error", errMsg(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="border-t border-ink-100 px-5 py-4">
      <div className="mb-2 flex items-center justify-between">
        <p className="text-sm font-bold text-ink-700">Données partagées</p>
        <div className="flex gap-2">
          <button onClick={() => setSel(PORTEES)} className="text-xs font-semibold text-brand-700 hover:underline">Tout partager</button>
          <button onClick={() => setSel([])} className="text-xs font-semibold text-rose-600 hover:underline">Tout retirer</button>
        </div>
      </div>
      <div className="grid gap-x-6 sm:grid-cols-2">
        {PORTEES.map((p) => (
          <Toggle key={p} checked={sel.includes(p)} onChange={(v) => setSel(v ? [...sel, p] : sel.filter((x) => x !== p))} label={<span className="flex items-center gap-2 text-sm">{label("portee", p)}{SENSIBLE.has(p) && <Badge tone="violet">sensible</Badge>}</span>} />
        ))}
      </div>
      {dirty && <div className="mt-3 flex justify-end gap-2"><Button size="sm" variant="ghost" onClick={() => setSel(suivi.portees || [])}>Annuler</Button><Button size="sm" loading={busy} onClick={() => save()}>Enregistrer le partage</Button></div>}
    </div>
  );
}

function Annuaire({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [q, setQ] = useState("");
  const { data } = useApi<any[]>(open ? "/professionnels" : null, { q: q || undefined });
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const toast = useToast();
  async function demander(id: string) {
    setBusy(id);
    try {
      await api("/suivis", { method: "POST", body: { id_professionnel: id, message: msg || null } });
      toast("success", "Demande envoyée");
      refreshAll();
      onClose();
    } catch (e) {
      toast("error", errMsg(e));
    } finally {
      setBusy(null);
    }
  }
  return (
    <Modal open={open} onClose={onClose} title="Trouver un soignant" wide>
      <div className="relative mb-4"><Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" /><Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Nom, structure…" className="pl-10" autoFocus /></div>
      <Field label="Message (facultatif)" className="mb-4"><Textarea value={msg} onChange={(e) => setMsg(e.target.value)} placeholder="Bonjour Docteur, je souhaite être suivi(e)…" className="min-h-[60px]" /></Field>
      <div className="space-y-2">
        {(data || []).map((p) => (
          <div key={p.id_professionnel} className="flex items-center gap-3 rounded-2xl border border-ink-100 p-3">
            <Avatar name={`${p.prenom} ${p.nom}`} />
            <div className="min-w-0 flex-1"><p className="font-semibold">{p.prenom} {p.nom}</p><p className="truncate text-sm text-ink-500">{label("categorie", p.categorie)} · {p.specialite}{p.structure && ` · ${p.structure}`}</p></div>
            <Button size="sm" loading={busy === p.id_professionnel} onClick={() => demander(p.id_professionnel)} icon={<UserPlus className="h-4 w-4" />}>Demander</Button>
          </div>
        ))}
        {data && !data.length && <Empty title="Aucun résultat" />}
      </div>
    </Modal>
  );
}

export default function Soignants() {
  const [tab, setTab] = useState<"soignants" | "acces" | "historique">("soignants");
  const { data: suivis, loading } = useApi<any[]>("/suivis");
  const { data: acces } = useApi<any[]>(tab === "acces" ? "/me/acces" : null);
  const { data: cons } = useApi<any>(tab === "historique" ? "/consentements" : null);
  const [annu, setAnnu] = useState(false);
  const toast = useToast();
  const actifs = (suivis || []).filter((s) => s.statut === "ACTIF");
  const attente = (suivis || []).filter((s) => s.statut === "EN_ATTENTE");

  async function agir(s: any, action: string) {
    if (action === "TERMINER" && !confirm(`Arrêter le suivi avec ${s.pro_prenom} ${s.pro_nom} ? Son accès à vos données cessera immédiatement.`)) return;
    try {
      await api(`/suivis/${s.id_suivi}`, { method: "PATCH", body: { action } });
      toast("success", { ACCEPTER: "Suivi accepté — choisissez les données partagées", REFUSER: "Demande refusée", TERMINER: "Suivi terminé, accès coupé" }[action]!);
      refreshAll();
    } catch (e) {
      toast("error", errMsg(e));
    }
  }

  return (
    <>
      <PageHeader eyebrow="Vos données, vos règles" title="Mes soignants" subtitle="Aucun soignant n'accède à vos données sans votre accord explicite, catégorie par catégorie." action={<Button onClick={() => setAnnu(true)} icon={<UserPlus className="h-4 w-4" />}>Ajouter un soignant</Button>} />
      <Tabs value={tab} onChange={setTab} tabs={[{ value: "soignants", label: "Soignants", count: actifs.length }, { value: "acces", label: "Qui a consulté mes données" }, { value: "historique", label: "Historique des consentements" }]} />

      {tab === "soignants" && (loading && !suivis ? <Skeleton className="h-60" /> : (
        <div className="space-y-4">
          {attente.map((s) => (
            <Card key={s.id_suivi} className="flex flex-col gap-3 border-amber-200 bg-amber-50/40 p-5 sm:flex-row sm:items-center">
              <Avatar name={`${s.pro_prenom} ${s.pro_nom}`} />
              <div className="flex-1"><p className="font-semibold">{s.pro_prenom} {s.pro_nom} <span className="font-normal text-ink-500">· {label("categorie", s.categorie)}</span></p><p className="text-sm text-ink-500">{s.recu ? "vous propose un suivi" : "Demande envoyée — en attente de réponse"}{s.message && ` : « ${s.message} »`}</p></div>
              {s.recu ? <div className="flex gap-2"><Button size="sm" variant="secondary" onClick={() => agir(s, "REFUSER")} icon={<X className="h-4 w-4" />}>Refuser</Button><Button size="sm" onClick={() => agir(s, "ACCEPTER")} icon={<Check className="h-4 w-4" />}>Accepter</Button></div>
                : <Button size="sm" variant="ghost" onClick={() => agir(s, "TERMINER")}>Annuler</Button>}
            </Card>
          ))}
          {!actifs.length && !attente.length && <Card><Empty icon={<HeartHandshake className="h-6 w-6" />} title="Aucun soignant" text="Ajoutez votre médecin pour qu'il suive vos mesures à distance." action={<Button onClick={() => setAnnu(true)}>Trouver un soignant</Button>} /></Card>}
          {actifs.map((s) => (
            <Card key={s.id_suivi}>
              <div className="flex items-center gap-4 p-5">
                <Avatar name={`${s.pro_prenom} ${s.pro_nom}`} className="h-12 w-12" />
                <div className="min-w-0 flex-1">
                  <p className="font-display text-[17px] font-bold">{s.pro_prenom} {s.pro_nom}</p>
                  <p className="truncate text-sm text-ink-500">{label("categorie", s.categorie)} · {s.specialite}{s.structure && ` · ${s.structure}`}</p>
                </div>
                <Badge tone={s.portees.length ? "green" : "amber"} className="hidden sm:inline-flex">{s.portees.length ? <><ShieldCheck className="h-3.5 w-3.5" />{s.portees.length} partage{s.portees.length > 1 ? "s" : ""}</> : <><ShieldOff className="h-3.5 w-3.5" />Aucun partage</>}</Badge>
                <Button size="sm" variant="ghost" onClick={() => agir(s, "TERMINER")}>Arrêter</Button>
              </div>
              <Consents suivi={s} />
            </Card>
          ))}
        </div>
      ))}

      {tab === "acces" && (
        <Card>
          <CardHeader title="Journal des accès" subtitle="Chaque consultation de votre dossier par un soignant est enregistrée de façon non modifiable." icon={<Eye className="h-5 w-5" />} />
          <div className="mt-2">
            {!acces ? <Skeleton className="m-5 h-40" /> : !acces.length ? <Empty title="Aucun accès pour le moment" /> : acces.map((a, i) => (
              <div key={i} className="flex items-center gap-3 border-t border-ink-100 px-5 py-3">
                <Avatar name={a.acteur} className="h-9 w-9 text-xs" />
                <div className="min-w-0 flex-1"><p className="text-sm"><b>{a.acteur}</b> {a.action === "ACCES_REFUSE" ? "a tenté d'accéder à" : a.action === "ECRITURE_DOSSIER" ? "a ajouté des données :" : "a consulté"} <b>{label("portee", a.portee) || a.portee?.toLowerCase() || "votre profil"}</b></p><p className="text-xs text-ink-400">{dateTimeFr(a.cree_le)}</p></div>
                {a.action === "ACCES_REFUSE" && <Badge tone="red">refusé</Badge>}
              </div>
            ))}
          </div>
        </Card>
      )}

      {tab === "historique" && (
        <Card>
          <CardHeader title="Historique des consentements" subtitle="Tous vos octrois et retraits sont conservés." />
          <div className="mt-2">
            {!cons ? <Skeleton className="m-5 h-40" /> : !cons.historique.length ? <Empty title="Aucun consentement" /> : cons.historique.map((c: any) => (
              <div key={c.id_consentement} className="flex flex-wrap items-center gap-3 border-t border-ink-100 px-5 py-3 text-sm">
                <Badge tone={c.date_retrait ? "gray" : "green"}>{label("portee", c.portee)}</Badge>
                <span className="flex-1">{c.prenom} {c.nom}</span>
                <span className="text-ink-500">accordé {relative(c.date_octroi)}{c.date_retrait && <> · <span className={cx(c.motif_retrait === "FIN_SUIVI" ? "text-ink-500" : "text-rose-600")}>retiré {relative(c.date_retrait)}{c.motif_retrait === "FIN_SUIVI" && " (fin de suivi)"}</span></>}</span>
              </div>
            ))}
          </div>
        </Card>
      )}
      <Notice tone="blue" className="mt-6">Les catégories <b>insuline, HbA1c et bilans</b> sont sensibles : elles doivent être partagées explicitement (elles ne sont jamais incluses par défaut).</Notice>
      {annu && <Annuaire open onClose={() => setAnnu(false)} />}
    </>
  );
}
