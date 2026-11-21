"use client";

import { BellRing, CalendarDays, ClipboardList, HeartHandshake, Home, LineChart, Pill, Settings } from "lucide-react";
import { AppShell, type NavItem } from "@/components/shell";

const nav: NavItem[] = [
  { href: "/patient", label: "Accueil", icon: Home, mobile: true, exact: true },
  { href: "/patient/mesures", label: "Mesures", icon: LineChart, mobile: true },
  { href: "/patient/traitements", label: "Traitements", icon: Pill, mobile: true },
  { href: "/patient/rendez-vous", label: "Rendez-vous", icon: CalendarDays, mobile: true },
  { href: "/patient/alertes", label: "Alertes", icon: BellRing },
  { href: "/patient/bilans", label: "Bilans annuels", icon: ClipboardList },
  { href: "/patient/soignants", label: "Mes soignants", icon: HeartHandshake, mobile: true },
  { href: "/patient/parametres", label: "Paramètres", icon: Settings },
];

export default function PatientLayout({ children }: { children: React.ReactNode }) {
  return <AppShell role="PATIENT" nav={nav} homeLabel="Mon suivi">{children}</AppShell>;
}
