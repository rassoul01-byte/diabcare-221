"use client";

import { Activity, BrainCircuit, Megaphone, Pill, ScrollText, ShieldCheck, SlidersHorizontal, Users } from "lucide-react";
import { AppShell, type NavItem } from "@/components/shell";

const nav: NavItem[] = [
  { href: "/admin", label: "Supervision", icon: Activity, mobile: true, exact: true },
  { href: "/admin/utilisateurs", label: "Comptes", icon: Users, mobile: true },
  { href: "/admin/regles", label: "Règles d'alerte", icon: SlidersHorizontal, mobile: true },
  { href: "/admin/audit", label: "Journal d'audit", icon: ScrollText, mobile: true },
  { href: "/admin/medicaments", label: "Médicaments", icon: Pill },
  { href: "/admin/ia", label: "Modèle IA", icon: BrainCircuit, mobile: true },
  { href: "/admin/annonces", label: "Annonces", icon: Megaphone },
  { href: "/admin/compte", label: "Sécurité du compte", icon: ShieldCheck },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return <AppShell role="ADMIN" nav={nav} homeLabel="Administration">{children}</AppShell>;
}
