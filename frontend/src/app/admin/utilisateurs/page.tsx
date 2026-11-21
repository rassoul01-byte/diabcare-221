"use client";

import { BadgeCheck, Ban, ChevronRight, FileText, KeyRound, Lock, LogOut, Play, Search, ShieldPlus, Trash2, Unlock, XCircle } from "lucide-react";
import { useState } from "react";
import { DevCode } from "@/components/auth-layout";
import { Avatar, Badge, Button, Card, Empty, Field, Input, Modal, Notice, PageHeader, Segmented, Skeleton, Textarea, useToast } from "@/components/ui";
import { api, errMsg, openProtected } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateFr, dateTimeFr, label, relative } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

const st: Record<string, any> = { ACTIF: "green", A_VALIDER: "amber", EN_ATTENTE: "gray", SUSPENDU: "red", SUPPRIME: "gray" };
const CONFIRM: Record<string, string> = {
  SUPPRIMER: "Supprimer ce compte ? L'identité est anonymisée, les suivis sont arrêtés ; l'historique médical et l'audit sont conservés. Action irréversible.",
  SUSPENDRE: "Suspendre ce compte ? Toutes ses sessions sont révoquées immédiatement.",
  REVOQUER_SESSIONS: "Déconnecter cet utilisateur de tous ses appareils ?",
  REINITIALISER_MDP: "Envoyer un code de réinitialisation du mot de passe à cet utilisateur ?",
};

function useAct(onDone?: () => void) {
  const toast = useToast();
  return async (id: string, action: string, motif?: string) => {
    if (CONFIRM[action] && !confirm(CONFIRM[action])) return false;
    try {
      await api(`/admin/utilisateurs/${id}`, { method: "PATCH", body: { action, motif } });
      toast("success", { VALIDER_PRO: "Professionnel validé et notifié", REFUSER_PRO: "Refus envoyé au professionnel", DEVERROUILLER: "Compte déverrouillé", REVOQUER_SESSIONS: "Sessions révoquées", REINITIALISER_MDP: "Code de réinitialisation envoyé", SUSPENDRE: "Compte suspendu", ACTIVER: "Compte activé : l'utilisateur est prévenu", SUPPRIMER: "Compte supprimé et anonymisé" }[action] || "Compte mis à jour");
      refreshAll();
      onDone?.();
      return true;
    } catch (e) { toast("error", errMsg(e)); return false; }
  };
}

function Refus({ id, onClose }: { id: string; onClose: () => void }) {
  const [motif, setMotif] = useState("");
  const act = useAct(onClose);
  return (
    <Modal open onClose={onClose} title="Refuser la validation" footer={<><Button variant="secondary" onClick={onClose} className="flex-1">Annuler</Button><Button variant="danger" disabled={motif.length < 5} onClick={() => act(id, "REFUSER_PRO", motif)} className="flex-[2]">Envoyer le refus</Button></>}>
      <Field label="Motif communiqué au professionnel" hint="Il pourra déposer un nouveau justificatif."><Textarea value={motif} onChange={(e) => setMotif(e.target.value)} placeholder="Numéro d'ordre introuvable, justificatif illisible…" autoFocus /></Field>
    </Modal>
  );
}

function Fiche({ id, onClose }: { id: string; onClose: () => void }) {
  const { me } = useAuth();
  const { data: u } = useApi<any>(`/admin/utilisateurs/${id}`);
  const act = useAct();
  const [refus, setRefus] = useState(false);
  const toast = useToast();
  const nom = u ? [u.patient_prenom || u.pro_prenom, u.patient_nom || u.pro_nom].filter(Boolean).join(" ") || u.email : "";
  const self = me?.id === id;
  return (
    <Modal open onClose={onClose} wide title="Fiche du compte">
      {!u ? <Skeleton className="h-80" /> : (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center gap-4">
            <Avatar name={nom} className="h-14 w-14 text-lg" />
            <div className="min-w-0 flex-1">
              <p className="font-display text-xl font-extrabold">{nom || "Profil non complété"}</p>
              <p className="text-sm text-ink-500">{u.email || "—"} · {u.telephone || "pas de téléphone"}{u.telephone && (u.telephone_verifie ? " (vérifié)" : " (non vérifié)")}</p>
            </div>
            <div className="flex flex-wrap gap-1.5">
              <Badge tone="gray">{u.categorie ? label("categorie", u.categorie) : label("role", u.role)}</Badge>
              <Badge tone={st[u.statut]} dot>{label("statut_compte", u.statut)}</Badge>
              {u.verrouille && <Badge tone="red"><Lock className="h-3 w-3" />verrouillé</Badge>}
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-4">
            {[["Inscrit", dateFr(u.created_at)], ["Dernière connexion", u.derniere_connexion ? relative(u.derniere_connexion) : "jamais"], ["Échecs de connexion (30 j)", u.echecs_connexion_30j], ["Suivis actifs", u.suivis_actifs]].map(([l, v]) => (
              <div key={l as string} className="rounded-2xl bg-ink-50 p-3"><p className="text-xs font-semibold text-ink-500">{l}</p><p className="mt-0.5 font-display text-lg font-extrabold">{v}</p></div>
            ))}
          </div>
          {u.role === "PROFESSIONNEL" && (
            <div className="rounded-3xl border border-ink-100 p-4">
              <p className="mb-2 font-bold">Vérification professionnelle (AUT-07)</p>
              <dl className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
                <div><dt className="inline text-ink-500">N° d'ordre : </dt><dd className="inline font-semibold">{u.numero_ordre}</dd></div>
                <div><dt className="inline text-ink-500">Spécialité : </dt><dd className="inline">{u.specialite}</dd></div>
                <div><dt className="inline text-ink-500">Structure : </dt><dd className="inline">{u.structure || "—"}</dd></div>
                <div><dt className="inline text-ink-500">Statut : </dt><dd className="inline">{u.valide ? `validé ${u.valide_le ? dateFr(u.valide_le) : ""}${u.valide_par_email ? ` par ${u.valide_par_email}` : ""}` : "non validé"}</dd></div>
              </dl>
              {u.motif_refus && <Notice tone="red" className="mt-3" title="Dernier refus">{u.motif_refus}</Notice>}
              <div className="mt-3 flex flex-wrap gap-2">
                {u.a_justificatif ? <Button size="sm" variant="secondary" onClick={() => openProtected(`/admin/utilisateurs/${id}/justificatif`).catch((e) => toast("error", errMsg(e)))} icon={<FileText className="h-4 w-4" />}>Voir le justificatif ({dateFr(u.justificatif_depose_le)})</Button>
                  : <Badge tone="amber">Aucun justificatif déposé</Badge>}
                {!u.valide && u.statut === "ACTIF" && <><Button size="sm" onClick={() => act(id, "VALIDER_PRO")} icon={<BadgeCheck className="h-4 w-4" />}>Valider</Button><Button size="sm" variant="ghost" onClick={() => setRefus(true)} icon={<XCircle className="h-4 w-4" />}>Refuser</Button></>}
              </div>
            </div>
          )}
          {self ? <Notice tone="blue">Vous ne pouvez pas agir sur votre propre compte : utilisez « Sécurité du compte ».</Notice> : u.statut !== "SUPPRIME" && (
            <div className="flex flex-wrap gap-2">
              {u.verrouille && <Button size="sm" variant="secondary" onClick={() => act(id, "DEVERROUILLER")} icon={<Unlock className="h-4 w-4" />}>Déverrouiller</Button>}
              <Button size="sm" variant="secondary" onClick={() => act(id, "REINITIALISER_MDP")} icon={<KeyRound className="h-4 w-4" />}>Envoyer un code de réinitialisation</Button>
              {u.sessions.length > 0 && <Button size="sm" variant="secondary" onClick={() => act(id, "REVOQUER_SESSIONS")} icon={<LogOut className="h-4 w-4" />}>Déconnecter ({u.sessions.length})</Button>}
              {u.statut === "ACTIF" && <Button size="sm" variant="ghost" onClick={() => act(id, "SUSPENDRE")} icon={<Ban className="h-4 w-4" />}>Suspendre</Button>}
              {u.statut === "SUSPENDU" && <Button size="sm" variant="secondary" onClick={() => act(id, "ACTIVER")} icon={<Play className="h-4 w-4" />}>Réactiver</Button>}
              {u.statut === "A_VALIDER" && <Button size="sm" onClick={() => act(id, "ACTIVER")} icon={<BadgeCheck className="h-4 w-4" />}>Valider le compte</Button>}
              <Button size="sm" variant="ghost" className="text-rose-600 hover:bg-rose-50" onClick={async () => { if (await act(id, "SUPPRIMER")) onClose(); }} icon={<Trash2 className="h-4 w-4" />}>Supprimer</Button>
            </div>
          )}
          <div className="grid gap-4 lg:grid-cols-2">
            <div><p className="mb-2 text-sm font-bold text-ink-700">Sessions actives</p>{u.sessions.length ? u.sessions.map((s: any, i: number) => <p key={i} className="truncate border-t border-ink-100 py-2 text-xs text-ink-500">{relative(s.created_at)} · {s.ip || "IP inconnue"} · {s.agent || "—"}</p>) : <p className="text-sm text-ink-400">Aucune</p>}</div>
            <div><p className="mb-2 text-sm font-bold text-ink-700">Activité récente</p><div className="max-h-56 overflow-y-auto">{u.activite.map((a: any, i: number) => <p key={i} className="flex justify-between gap-2 border-t border-ink-100 py-2 text-xs"><span className="font-mono font-semibold text-ink-700">{a.action}</span><span className="text-ink-400">{dateTimeFr(a.cree_le)}</span></p>)}</div></div>
          </div>
          <p className="text-xs text-ink-400">Les données médicales ne sont jamais visibles par l'administrateur. La consultation de cette fiche est journalisée.</p>
        </div>
      )}
      {refus && <Refus id={id} onClose={() => setRefus(false)} />}
    </Modal>
  );
}

function NouvelAdmin({ onClose }: { onClose: () => void }) {
  const [email, setEmail] = useState("");
  const [res, setRes] = useState<any>(null);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try { setRes(await api("/admin/administrateurs", { method: "POST", body: { email } })); refreshAll(); }
    catch (e) { setErr(errMsg(e)); } finally { setBusy(false); }
  }
  return (
    <Modal open onClose={onClose} title="Inviter un administrateur" footer={!res ? <><Button variant="secondary" onClick={onClose} className="flex-1">Annuler</Button><Button type="submit" form="na" loading={busy} className="flex-[2]">Envoyer l'invitation</Button></> : <Button onClick={onClose} className="w-full">Fermer</Button>}>
      {res ? (
        <div className="space-y-3"><Notice tone="green" title="Invitation envoyée">{res.message}</Notice><DevCode code={res.dev_otp} /></div>
      ) : (
        <form id="na" onSubmit={submit} className="space-y-4">
          {err && <Notice tone="red">{err}</Notice>}
          <Field label="E-mail professionnel" hint="Aucun mot de passe n'est transmis : l'invité choisit le sien avec le code reçu. La connexion exigera ensuite un code à usage unique."><Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus /></Field>
        </form>
      )}
    </Modal>
  );
}

export default function Utilisateurs() {
  const [filtre, setFiltre] = useState("valider");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [fiche, setFiche] = useState<string | null>(null);
  const [inv, setInv] = useState(false);
  const query = { q: q || undefined, page, a_valider: filtre === "valider" || undefined, role: ["PATIENT", "PROFESSIONNEL", "ADMIN"].includes(filtre) ? filtre : undefined, statut: filtre === "SUSPENDU" ? "SUSPENDU" : undefined };
  const { data, loading } = useApi<any>("/admin/utilisateurs", query);
  return (
    <>
      <PageHeader eyebrow="ADM-01 · AUT-06 · AUT-07" title="Comptes et validations" subtitle="Chaque nouveau compte est validé par l'administrateur. Aucun professionnel n'accède à un patient avant la vérification de son numéro d'ordre." action={<Button onClick={() => setInv(true)} icon={<ShieldPlus className="h-4 w-4" />}>Inviter un administrateur</Button>} />
      <div className="mb-4 flex flex-col gap-3 lg:flex-row">
        <div className="relative flex-1"><Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" /><Input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder="Nom, e-mail, téléphone, n° d'ordre…" className="pl-10" /></div>
        <Segmented size="sm" value={filtre} onChange={(v) => { setFiltre(v); setPage(1); }} options={[{ value: "valider", label: "À valider" }, { value: "", label: "Tous" }, { value: "PATIENT", label: "Patients" }, { value: "PROFESSIONNEL", label: "Professionnels" }, { value: "ADMIN", label: "Admins" }, { value: "SUSPENDU", label: "Suspendus" }]} />
      </div>
      <Card>
        {loading && !data ? <Skeleton className="m-5 h-60" /> : !data?.items?.length ? <Empty icon={<BadgeCheck className="h-6 w-6" />} title={filtre === "valider" ? "Aucune validation en attente" : "Aucun compte"} /> : (
          <div className="divide-y divide-ink-100">
            {data.items.map((u: any) => (
              <button key={u.id_utilisateur} onClick={() => setFiche(u.id_utilisateur)} className="group flex w-full flex-col gap-3 p-4 text-left transition hover:bg-ink-50/70 lg:flex-row lg:items-center">
                <div className="flex min-w-0 flex-1 items-center gap-3">
                  <Avatar name={u.nom ? `${u.prenom} ${u.nom}` : u.email} />
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{u.nom ? `${u.prenom} ${u.nom}` : <span className="text-ink-400">{u.role === "ADMIN" ? "Administrateur" : "Profil non complété"}</span>}</p>
                    <p className="truncate text-sm text-ink-500">{u.email || u.telephone || "—"}{u.numero_ordre && ` · N° ordre ${u.numero_ordre}`}</p>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="gray">{u.categorie ? label("categorie", u.categorie) : label("role", u.role)}</Badge>
                  <Badge tone={st[u.statut]} dot>{label("statut_compte", u.statut)}</Badge>
                  {u.verrouille && <Badge tone="red"><Lock className="h-3 w-3" />verrouillé</Badge>}
                  {u.role === "PROFESSIONNEL" && !u.valide && (u.a_justificatif ? <Badge tone="blue"><FileText className="h-3 w-3" />justificatif</Badge> : <Badge tone="amber">sans justificatif</Badge>)}
                  {u.motif_refus && <Badge tone="red">refusé</Badge>}
                  <span className="text-xs text-ink-400">{u.derniere_connexion ? `vu ${relative(u.derniere_connexion)}` : "jamais connecté"}</span>
                </div>
                <ChevronRight className="hidden h-5 w-5 text-ink-300 group-hover:text-brand-600 lg:block" />
              </button>
            ))}
          </div>
        )}
        {data?.total > 30 && <div className="flex justify-end gap-2 border-t border-ink-100 p-3"><Button size="sm" variant="secondary" disabled={page === 1} onClick={() => setPage(page - 1)}>Précédent</Button><Button size="sm" variant="secondary" disabled={page * 30 >= data.total} onClick={() => setPage(page + 1)}>Suivant</Button></div>}
      </Card>
      {fiche && <Fiche id={fiche} onClose={() => setFiche(null)} />}
      {inv && <NouvelAdmin onClose={() => setInv(false)} />}
    </>
  );
}
