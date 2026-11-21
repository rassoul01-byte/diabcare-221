"use client";

import { BellRing, CalendarDays, CheckCircle2, FileUp, Hourglass, LayoutDashboard, ShieldCheck, Users, XCircle } from "lucide-react";
import { useRef, useState } from "react";
import { AppShell, type NavItem } from "@/components/shell";
import { Badge, Button, Card, Notice, useToast } from "@/components/ui";
import { errMsg, upload } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { relative } from "@/lib/format";
import { useApi } from "@/lib/hooks";

const nav: NavItem[] = [
  { href: "/pro", label: "Tableau de bord", icon: LayoutDashboard, mobile: true, exact: true },
  { href: "/pro/patients", label: "Mes patients", icon: Users, mobile: true },
  { href: "/pro/alertes", label: "Alertes", icon: BellRing, mobile: true },
  { href: "/pro/agenda", label: "Agenda", icon: CalendarDays, mobile: true },
  { href: "/pro/compte", label: "Sécurité du compte", icon: ShieldCheck },
];

/** AUT-07 : écran d'attente avec dépôt du justificatif et motif de refus éventuel. */
function EnAttente() {
  const { data, reload } = useApi<any>("/pro/statut-validation");
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  async function send(f: File) {
    if (f.size > 4 * 1024 * 1024) return toast("error", "Fichier trop volumineux (4 Mo maximum)");
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("fichier", f);
      const r = await upload("/pro/justificatif", fd);
      toast("success", r.message);
      reload();
    } catch (e) { toast("error", errMsg(e)); } finally { setBusy(false); if (input.current) input.current.value = ""; }
  }
  return (
    <Card className="mx-auto mt-6 max-w-xl p-8 text-center">
      <div className="mx-auto grid h-16 w-16 place-items-center rounded-3xl bg-amber-50 text-amber-600"><Hourglass className="h-8 w-8" /></div>
      <h1 className="mt-4 text-2xl font-extrabold">Compte en cours de validation</h1>
      <p className="mt-2 text-ink-500">Un administrateur vérifie votre numéro d'ordre{data?.numero_ordre && <> (<b>{data.numero_ordre}</b>)</>} et votre justificatif avant d'ouvrir l'accès aux patients.</p>
      {data?.motif_refus && <Notice tone="red" className="mt-5 text-left" title="Validation refusée">{data.motif_refus} — déposez un nouveau justificatif ci-dessous.</Notice>}
      <div className="mt-6 rounded-3xl border-2 border-dashed border-ink-200 p-6">
        {data?.justificatif_depose_le ? (
          <p className="flex items-center justify-center gap-2 text-sm text-ink-700"><CheckCircle2 className="h-5 w-5 text-brand-600" />Justificatif reçu {relative(data.justificatif_depose_le)} <Badge tone="gray">{data.justificatif_type?.split("/")[1]?.toUpperCase()}</Badge></p>
        ) : <p className="flex items-center justify-center gap-2 text-sm text-ink-500"><XCircle className="h-5 w-5 text-amber-500" />Aucun justificatif déposé</p>}
        <p className="mt-2 text-xs text-ink-400">Carte professionnelle ou attestation d'inscription à l'Ordre · PDF, JPG ou PNG · 4 Mo max.</p>
        <input ref={input} type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" className="hidden" onChange={(e) => e.target.files?.[0] && send(e.target.files[0])} />
        <Button className="mt-4" loading={busy} onClick={() => input.current?.click()} icon={<FileUp className="h-4 w-4" />}>{data?.justificatif_depose_le ? "Remplacer le justificatif" : "Déposer mon justificatif"}</Button>
      </div>
    </Card>
  );
}

function Gate({ children }: { children: React.ReactNode }) {
  const { me } = useAuth();
  if (me && me.role === "PROFESSIONNEL" && !me.valide) return <EnAttente />;
  return <>{children}</>;
}

export default function ProLayout({ children }: { children: React.ReactNode }) {
  return <AppShell role="PROFESSIONNEL" nav={nav} homeLabel="Espace soignant"><Gate>{children}</Gate></AppShell>;
}
