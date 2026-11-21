"use client";

import { RdvView } from "@/components/rdv-view";
import { PageHeader } from "@/components/ui";

export default function Agenda() {
  return (
    <>
      <PageHeader eyebrow="Consultations" title="Agenda" subtitle="Rendez-vous du jour et à venir. Les chevauchements de créneaux confirmés sont bloqués automatiquement." />
      <RdvView />
    </>
  );
}
