"use client";

import { BadgeCheck, Ban, FileText, Play, Search, Trash2, XCircle } from "lucide-react";
import { useState } from "react";
import { Avatar, Badge, Button, Card, Empty, Input, PageHeader, Segmented, Skeleton, useToast } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { label, relative } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

const st: Record<string, any> = { ACTIF: "green", EN_ATTENTE: "amber", SUSPENDU: "red", SUPPRIME: "gray" };

export default function Utilisateurs() {
  const [filtre, setFiltre] = useState("valider");
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const query = { q: q || undefined, page, a_valider: filtre === "valider" || undefined, role: ["PATIENT", "PROFESSIONNEL", "ADMIN"].includes(filtre) ? filtre : undefined, statut: filtre === "SUSPENDU" ? "SUSPENDU" : undefined };
  const { data, loading } = useApi<any>("/admin/utilisateurs", query);
  const toast = useToast();
  async function act(u: any, action: string) {
    const msgs: Record<string, string> = { SUPPRIMER: "Supprimer ce compte ? Les données d'identité seront anonymisées ; l'historique médical et l'audit sont conservés.", SUSPENDRE: "Suspendre ce compte ? Toutes ses sessions seront révoquées immédiatement.", REFUSER_PRO: "Refuser la validation de ce professionnel ?" };
    if (msgs[action] && !confirm(msgs[action])) return;
    try { await api(`/admin/utilisateurs/${u.id_utilisateur}`, { method: "PATCH", body: { action } }); toast("success", "Compte mis à jour (action tracée)"); refreshAll(); }
    catch (e) { toast("error", errMsg(e)); }
  }
  return (
    <>
      <PageHeader eyebrow="ADM-01 · AUT-07" title="Comptes et validations" subtitle="Les professionnels ne peuvent accéder à aucun patient avant validation manuelle de leur numéro d'ordre." />
      <div className="mb-4 flex flex-col gap-3 lg:flex-row">
        <div className="relative flex-1"><Search className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" /><Input value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} placeholder="Nom, e-mail, téléphone, n° d'ordre…" className="pl-10" /></div>
        <Segmented size="sm" value={filtre} onChange={(v) => { setFiltre(v); setPage(1); }} options={[{ value: "valider", label: "À valider" }, { value: "", label: "Tous" }, { value: "PATIENT", label: "Patients" }, { value: "PROFESSIONNEL", label: "Professionnels" }, { value: "SUSPENDU", label: "Suspendus" }]} />
      </div>
      <Card>
        {loading && !data ? <Skeleton className="m-5 h-60" /> : !data?.items?.length ? <Empty icon={<BadgeCheck className="h-6 w-6" />} title={filtre === "valider" ? "Aucune validation en attente" : "Aucun compte"} /> : (
          <div className="divide-y divide-ink-100">
            {data.items.map((u: any) => (
              <div key={u.id_utilisateur} className="flex flex-col gap-3 p-4 lg:flex-row lg:items-center">
                <div className="flex min-w-0 flex-1 items-center gap-3">
                  <Avatar name={u.nom ? `${u.prenom} ${u.nom}` : u.email} />
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{u.nom ? `${u.prenom} ${u.nom}` : <span className="text-ink-400">Profil non complété</span>}</p>
                    <p className="truncate text-sm text-ink-500">{u.email || u.telephone || "—"}{u.numero_ordre && ` · N° ordre ${u.numero_ordre}`}{u.structure && ` · ${u.structure}`}</p>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="gray">{u.categorie ? label("categorie", u.categorie) : label("role", u.role)}</Badge>
                  <Badge tone={st[u.statut]} dot>{label("statut_compte", u.statut)}</Badge>
                  {u.role === "PROFESSIONNEL" && <Badge tone={u.valide ? "green" : "amber"}>{u.valide ? "Validé" : "Non validé"}</Badge>}
                  <span className="text-xs text-ink-400">{u.derniere_connexion ? `vu ${relative(u.derniere_connexion)}` : "jamais connecté"}</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {u.justificatif_url && <Button size="sm" variant="ghost" href={u.justificatif_url} icon={<FileText className="h-4 w-4" />}>Justificatif</Button>}
                  {u.role === "PROFESSIONNEL" && !u.valide && u.statut === "ACTIF" && <><Button size="sm" onClick={() => act(u, "VALIDER_PRO")} icon={<BadgeCheck className="h-4 w-4" />}>Valider</Button><Button size="sm" variant="ghost" onClick={() => act(u, "REFUSER_PRO")} icon={<XCircle className="h-4 w-4" />}>Refuser</Button></>}
                  {u.statut === "ACTIF" && u.role !== "ADMIN" && <Button size="sm" variant="ghost" onClick={() => act(u, "SUSPENDRE")} icon={<Ban className="h-4 w-4" />}>Suspendre</Button>}
                  {u.statut === "SUSPENDU" && <Button size="sm" variant="secondary" onClick={() => act(u, "ACTIVER")} icon={<Play className="h-4 w-4" />}>Réactiver</Button>}
                  {u.statut !== "SUPPRIME" && u.role !== "ADMIN" && <Button size="sm" variant="ghost" className="text-rose-600 hover:bg-rose-50" onClick={() => act(u, "SUPPRIMER")} icon={<Trash2 className="h-4 w-4" />} />}
                </div>
              </div>
            ))}
          </div>
        )}
        {data?.total > 30 && <div className="flex justify-end gap-2 border-t border-ink-100 p-3"><Button size="sm" variant="secondary" disabled={page === 1} onClick={() => setPage(page - 1)}>Précédent</Button><Button size="sm" variant="secondary" disabled={page * 30 >= data.total} onClick={() => setPage(page + 1)}>Suivant</Button></div>}
      </Card>
    </>
  );
}
