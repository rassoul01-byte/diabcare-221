"use client";

import { CalendarClock, CheckCircle2, CircleAlert, CircleDashed, Clock, Plus } from "lucide-react";
import { useState } from "react";
import { MeasureModal } from "@/components/measure-forms";
import { Badge, Button, Card, PageHeader, Skeleton, cx } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { dateFr } from "@/lib/format";
import { useApi } from "@/lib/hooks";

const S: Record<string, { tone: any; label: string; icon: any; ring: string }> = {
  A_JOUR: { tone: "green", label: "À jour", icon: CheckCircle2, ring: "bg-brand-50 text-brand-700" },
  BIENTOT: { tone: "amber", label: "Bientôt", icon: Clock, ring: "bg-amber-50 text-amber-600" },
  EN_RETARD: { tone: "red", label: "En retard", icon: CircleAlert, ring: "bg-rose-50 text-rose-600" },
  JAMAIS: { tone: "gray", label: "Jamais réalisé", icon: CircleDashed, ring: "bg-ink-100 text-ink-500" },
};

export default function Bilans() {
  const { me } = useAuth();
  const { data, loading } = useApi<any[]>(`/patients/${me!.id}/examens/calendrier`);
  const [open, setOpen] = useState(false);
  const retard = (data || []).filter((e) => e.statut === "EN_RETARD" || e.statut === "JAMAIS").length;
  return (
    <>
      <PageHeader eyebrow="Prévention des complications" title="Bilans annuels" subtitle="Yeux, pieds, reins, cœur : les examens qui protègent sur le long terme." action={<Button onClick={() => setOpen(true)} icon={<Plus className="h-4 w-4" />}>Ajouter un examen</Button>} />
      {retard > 0 && <Card className="mb-5 flex items-center gap-4 border-amber-200 bg-amber-50/60 p-4"><CalendarClock className="h-8 w-8 text-amber-600" /><p className="text-[15px] text-amber-900"><b>{retard} examen{retard > 1 ? "s" : ""}</b> à programmer. Parlez-en à votre médecin lors du prochain rendez-vous.</p></Card>}
      {loading && !data ? <Skeleton className="h-60" /> : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {(data || []).map((e) => {
            const s = S[e.statut];
            return (
              <Card key={e.type_examen} className="p-5">
                <div className="flex items-start justify-between">
                  <div className={cx("grid h-12 w-12 place-items-center rounded-2xl", s.ring)}><s.icon className="h-6 w-6" /></div>
                  <Badge tone={s.tone}>{s.label}</Badge>
                </div>
                <p className="mt-4 font-display text-lg font-bold">{e.libelle}</p>
                <dl className="mt-2 space-y-1 text-sm">
                  <div className="flex justify-between"><dt className="text-ink-500">Dernier</dt><dd className="font-semibold">{dateFr(e.dernier)}</dd></div>
                  <div className="flex justify-between"><dt className="text-ink-500">Échéance</dt><dd className={cx("font-semibold", e.statut === "EN_RETARD" && "text-rose-600")}>{dateFr(e.prochaine_echeance)}</dd></div>
                </dl>
                {e.resultat && <p className="mt-3 rounded-xl bg-ink-50 px-3 py-2 text-sm text-ink-600">{e.resultat}</p>}
              </Card>
            );
          })}
        </div>
      )}
      {open && <MeasureModal type="examens" open onClose={() => setOpen(false)} patientId={me!.id} />}
    </>
  );
}
