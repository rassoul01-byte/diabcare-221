"use client";

import { MeasuresView } from "@/components/measures-view";
import { PageHeader } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/lib/hooks";

export default function Mesures() {
  const { me } = useAuth();
  const { data: p } = useApi<any>("/patients/me");
  const { data: tr } = useApi<any>(`/patients/${me!.id}/traitements`);
  const lignes = (tr?.prescriptions || []).flatMap((pr: any) => pr.lignes).filter((l: any) => l.est_insuline);
  const types: any[] = ["glycemies", "tensions", "poids", "hba1c", ...(p?.sous_insuline || lignes.length ? ["insuline"] : []), "repas", "activites"];
  return (
    <>
      <PageHeader eyebrow="Mon suivi" title="Mes mesures" subtitle="Glycémie, tension, poids, HbA1c et habitudes de vie." />
      <MeasuresView pid={me!.id} types={types} canEdit cible={p ? { min: Number(p.glycemie_cible_min), max: Number(p.glycemie_cible_max) } : undefined} lignesInsuline={lignes} />
    </>
  );
}
