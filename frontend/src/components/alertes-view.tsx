"use client";

import { AlertOctagon, AlertTriangle, BellRing, CheckCheck, Eye, Info } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { dateTimeFr, label, relative } from "@/lib/format";
import { refreshAll, useApi } from "@/lib/hooks";
import { Badge, Button, Card, Empty, Segmented, Skeleton, cx, graviteTone, useToast } from "./ui";

const icon: Record<string, any> = { CRITIQUE: AlertOctagon, ELEVEE: AlertTriangle, MODEREE: BellRing, INFO: Info };
const ring: Record<string, string> = { CRITIQUE: "bg-rose-50 text-rose-600", ELEVEE: "bg-sun-50 text-sun-600", MODEREE: "bg-amber-50 text-amber-600", INFO: "bg-sky-50 text-sky-600" };

export function AlertesView({ patientId, compact }: { patientId?: string; compact?: boolean }) {
  const { me } = useAuth();
  const isPro = me?.role === "PROFESSIONNEL";
  const [statut, setStatut] = useState("OUVERTE,ACQUITTEE");
  const [gravite, setGravite] = useState("");
  const { data, loading } = useApi<any>("/alertes", { statut: statut || undefined, gravite: gravite || undefined, patient_id: patientId, taille: compact ? 10 : 50 });
  const toast = useToast();

  async function act(a: any, action: "ACQUITTER" | "RESOUDRE") {
    try {
      await api(`/alertes/${a.id_alerte}`, { method: "PATCH", body: { action } });
      toast("success", action === "ACQUITTER" ? "Alerte acquittée" : "Alerte résolue");
      refreshAll();
    } catch (e) {
      toast("error", errMsg(e));
    }
  }

  return (
    <div>
      <div className="mb-4 flex flex-col gap-3 sm:flex-row">
        <Segmented value={statut} onChange={setStatut} className="sm:w-96" options={[{ value: "OUVERTE,ACQUITTEE", label: "En cours" }, { value: "RESOLUE", label: "Résolues" }, { value: "", label: "Toutes" }]} />
        <Segmented size="sm" value={gravite} onChange={setGravite} options={[{ value: "", label: "Toutes gravités" }, { value: "CRITIQUE", label: "Critiques" }, { value: "ELEVEE", label: "Élevées" }, { value: "MODEREE", label: "Modérées" }, { value: "INFO", label: "Info" }]} />
      </div>
      {loading && !data ? <Skeleton className="h-40" /> : !data?.items?.length ? <Card><Empty icon={<CheckCheck className="h-6 w-6" />} title="Aucune alerte" text="Rien à signaler pour ces filtres." /></Card> : (
        <div className="space-y-3">
          {data.items.map((a: any) => {
            const I = icon[a.gravite];
            return (
              <Card key={a.id_alerte} className={cx("flex flex-col gap-4 p-4 sm:flex-row sm:items-start", a.statut === "OUVERTE" && a.gravite === "CRITIQUE" && "border-rose-200 bg-rose-50/30")}>
                <div className={cx("grid h-12 w-12 shrink-0 place-items-center rounded-2xl", ring[a.gravite], a.statut === "OUVERTE" && a.gravite === "CRITIQUE" && "animate-pulse-ring")}><I className="h-6 w-6" /></div>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={graviteTone[a.gravite]} dot>{label("gravite", a.gravite)}</Badge>
                    <Badge tone="gray">{label("indicateur", a.indicateur)}</Badge>
                    <Badge tone={a.statut === "RESOLUE" ? "green" : a.statut === "ACQUITTEE" ? "blue" : "amber"}>{label("statut_alerte", a.statut)}</Badge>
                    {a.occurrences > 1 && <Badge tone="violet">×{a.occurrences}</Badge>}
                  </div>
                  {isPro && !patientId && <Link href={`/pro/patients/${a.id_patient}`} className="mt-2 block font-semibold text-ink-900 hover:text-brand-700">{a.prenom} {a.nom}</Link>}
                  <p className="mt-1.5 text-[15px] text-ink-700">{a.message}</p>
                  <p className="mt-1 text-xs text-ink-400" title={dateTimeFr(a.declenchee_le)}>{a.regle_libelle || "Prédiction IA"} · {relative(a.declenchee_le)}{a.acquittee_le && ` · acquittée ${relative(a.acquittee_le)}`}</p>
                </div>
                {a.statut !== "RESOLUE" && (
                  <div className="flex gap-2 sm:flex-col">
                    {a.statut === "OUVERTE" && <Button size="sm" variant="secondary" onClick={() => act(a, "ACQUITTER")} icon={<Eye className="h-4 w-4" />}>Acquitter</Button>}
                    {isPro && <Button size="sm" onClick={() => act(a, "RESOUDRE")} icon={<CheckCheck className="h-4 w-4" />}>Résoudre</Button>}
                  </div>
                )}
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
