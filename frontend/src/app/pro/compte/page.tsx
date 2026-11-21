"use client";

import { AccountSecurity } from "@/components/account-security";
import { PageHeader } from "@/components/ui";

export default function Compte() {
  return (
    <>
      <PageHeader eyebrow="Compte" title="Sécurité du compte" subtitle="Mot de passe, téléphone vérifié et appareils connectés." />
      <AccountSecurity />
    </>
  );
}
