"use client";

import { Sparkles } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { ProfilForm } from "@/components/profil-form";
import { Card, PageHeader, Skeleton } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useApi } from "@/lib/hooks";

function Profil() {
  const bienvenue = useSearchParams().get("bienvenue");
  const router = useRouter();
  const { reload, me } = useAuth();
  const { data, loading } = useApi<any>(me?.profil_complet ? "/patients/me" : null);
  return (
    <div className="mx-auto max-w-3xl">
      {bienvenue ? (
        <div className="grain relative mb-6 overflow-hidden rounded-4xl bg-gradient-to-br from-brand-600 to-brand-900 p-6 text-white sm:p-8">
          <Sparkles className="absolute right-6 top-6 h-10 w-10 text-sun-300" />
          <h1 className="text-3xl font-extrabold">Bienvenue sur DiabCare 221 !</h1>
          <p className="mt-2 max-w-lg text-brand-100">Complétez votre profil en une minute : il permet d'adapter les alertes à votre situation.</p>
        </div>
      ) : <PageHeader eyebrow="Compte" title="Mon profil" />}
      <Card className="p-6">
        {loading ? <Skeleton className="h-80" /> : <ProfilForm initial={data} submitLabel={bienvenue ? "Commencer mon suivi" : "Enregistrer"} onSaved={async () => { await reload(); if (bienvenue) router.replace("/patient"); }} />}
      </Card>
    </div>
  );
}

export default function Page() {
  return <Suspense><Profil /></Suspense>;
}
