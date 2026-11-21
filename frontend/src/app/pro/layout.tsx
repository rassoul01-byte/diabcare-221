"use client";

import { BellRing, CalendarDays, Hourglass, LayoutDashboard, Users } from "lucide-react";
import { AppShell, type NavItem } from "@/components/shell";
import { Card } from "@/components/ui";
import { useAuth } from "@/lib/auth";

const nav: NavItem[] = [
  { href: "/pro", label: "Tableau de bord", icon: LayoutDashboard, mobile: true, exact: true },
  { href: "/pro/patients", label: "Mes patients", icon: Users, mobile: true },
  { href: "/pro/alertes", label: "Alertes", icon: BellRing, mobile: true },
  { href: "/pro/agenda", label: "Agenda", icon: CalendarDays, mobile: true },
];

function Gate({ children }: { children: React.ReactNode }) {
  const { me } = useAuth();
  if (me && me.role === "PROFESSIONNEL" && !me.valide)
    return (
      <Card className="mx-auto mt-10 max-w-xl p-8 text-center">
        <div className="mx-auto grid h-16 w-16 place-items-center rounded-3xl bg-amber-50 text-amber-600"><Hourglass className="h-8 w-8" /></div>
        <h1 className="mt-4 text-2xl font-extrabold">Compte en cours de validation</h1>
        <p className="mt-2 text-ink-500">Un administrateur vérifie votre numéro d'ordre et votre justificatif. Vous recevrez une notification dès l'activation de votre espace professionnel.</p>
      </Card>
    );
  return <>{children}</>;
}

export default function ProLayout({ children }: { children: React.ReactNode }) {
  return <AppShell role="PROFESSIONNEL" nav={nav} homeLabel="Espace soignant"><Gate>{children}</Gate></AppShell>;
}
