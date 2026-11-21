"use client";

import { AlertesView } from "@/components/alertes-view";
import { PageHeader } from "@/components/ui";

export default function AlertesPro() {
  return (
    <>
      <PageHeader eyebrow="Priorisation" title="Alertes patients" subtitle="Uniquement les données que vos patients vous ont autorisé à consulter. Les alertes critiques non acquittées vous sont escaladées après 15 min." />
      <AlertesView />
    </>
  );
}
