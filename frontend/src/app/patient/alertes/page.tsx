"use client";

import { AlertesView } from "@/components/alertes-view";
import { Notice, PageHeader } from "@/components/ui";

export default function Alertes() {
  return (
    <>
      <PageHeader eyebrow="Sécurité" title="Mes alertes" subtitle="Détectées automatiquement à chaque mesure. Acquittez-les pour indiquer que vous les avez vues." />
      <Notice tone="red" className="mb-5" title="En cas d'hypoglycémie sévère ou de malaise">Prenez 15 g de sucre rapide, recontrôlez après 15 minutes et appelez le SAMU (1515) si les symptômes persistent.</Notice>
      <AlertesView />
    </>
  );
}
