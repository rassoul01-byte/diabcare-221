"use client";

import { Megaphone, MessageSquare, Send, Users } from "lucide-react";
import { useState } from "react";
import { Badge, Button, Card, CardHeader, Empty, Field, Input, Notice, PageHeader, Segmented, Skeleton, Textarea, Toggle, useToast } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { dateTimeFr } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";

const CIBLES: Record<string, string> = { TOUS: "Tous les utilisateurs", PATIENTS: "Patients", PROFESSIONNELS: "Professionnels" };

export default function Annonces() {
  const { data } = useApi<any[]>("/admin/annonces");
  const [f, setF] = useState({ titre: "", contenu: "", cible: "TOUS", par_sms: false });
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  async function send(e: React.FormEvent) {
    e.preventDefault();
    if (!confirm(`Diffuser cette annonce à : ${CIBLES[f.cible]}${f.par_sms ? " (avec SMS)" : ""} ?`)) return;
    setBusy(true);
    try {
      const a = await api("/admin/annonces", { method: "POST", body: f });
      toast("success", `Annonce diffusée à ${a.destinataires} utilisateur(s)`);
      setF({ titre: "", contenu: "", cible: f.cible, par_sms: false });
      refreshAll();
    } catch (e) { toast("error", errMsg(e)); } finally { setBusy(false); }
  }
  return (
    <>
      <PageHeader eyebrow="Communication" title="Annonces" subtitle="Informez les utilisateurs d'une maintenance, d'une nouveauté ou d'une campagne de prévention." />
      <div className="grid gap-4 lg:grid-cols-[1fr_1.2fr]">
        <Card>
          <CardHeader title="Nouvelle annonce" icon={<Megaphone className="h-5 w-5" />} />
          <form onSubmit={send} className="space-y-4 p-5">
            <Field label="Titre"><Input value={f.titre} onChange={(e) => setF({ ...f, titre: e.target.value })} required minLength={3} maxLength={200} placeholder="Maintenance prévue dimanche" /></Field>
            <Field label="Message" hint={`${f.contenu.length} / 1000`}><Textarea value={f.contenu} onChange={(e) => setF({ ...f, contenu: e.target.value })} required minLength={3} maxLength={1000} placeholder="Le service sera indisponible de 2 h à 3 h. Vos saisies hors-ligne seront synchronisées ensuite." /></Field>
            <Field label="Destinataires"><Segmented value={f.cible} onChange={(v) => setF({ ...f, cible: v })} options={[{ value: "TOUS", label: "Tous" }, { value: "PATIENTS", label: "Patients" }, { value: "PROFESSIONNELS", label: "Professionnels" }]} /></Field>
            <Toggle checked={f.par_sms} onChange={(v) => setF({ ...f, par_sms: v })} label="Envoyer aussi par SMS" description="Coûteux : à réserver aux messages importants (respecte les préférences et heures silencieuses)" />
            <Notice tone="blue">L'annonce apparaît dans le centre de notifications de chaque destinataire actif. Elle est tracée dans le journal d'audit.</Notice>
            <Button type="submit" loading={busy} icon={<Send className="h-4 w-4" />}>Diffuser</Button>
          </form>
        </Card>
        <Card>
          <CardHeader title="Historique" icon={<MessageSquare className="h-5 w-5" />} />
          <div className="mt-2">
            {!data ? <Skeleton className="m-5 h-40" /> : !data.length ? <Empty title="Aucune annonce diffusée" /> : data.map((a) => (
              <div key={a.id_annonce} className="border-t border-ink-100 px-5 py-4">
                <div className="flex flex-wrap items-center gap-2"><p className="font-semibold">{a.titre}</p><Badge tone="gray"><Users className="h-3 w-3" />{CIBLES[a.cible]} · {a.destinataires}</Badge>{a.par_sms && <Badge tone="orange">SMS</Badge>}</div>
                <p className="mt-1 text-sm text-ink-600">{a.contenu}</p>
                <p className="mt-1 text-xs text-ink-400">{dateTimeFr(a.cree_le)} · {a.auteur_email}</p>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </>
  );
}
