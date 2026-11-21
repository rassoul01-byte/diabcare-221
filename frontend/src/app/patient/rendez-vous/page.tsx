"use client";

import { RdvView } from "@/components/rdv-view";
import { PageHeader } from "@/components/ui";

export default function RendezVous() {
  return (
    <>
      <PageHeader eyebrow="Consultations" title="Mes rendez-vous" subtitle="Proposez un créneau à votre soignant ; des rappels vous sont envoyés 24 h et 2 h avant." />
      <RdvView />
    </>
  );
}
