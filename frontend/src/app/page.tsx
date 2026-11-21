"use client";

import { Activity, ArrowRight, BellRing, BrainCircuit, HeartPulse, Lock, MessageSquareText, ShieldCheck, Smartphone, Stethoscope, WifiOff } from "lucide-react";
import Link from "next/link";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { Logo } from "@/components/logo";
import { Button } from "@/components/ui";
import { homeFor, useAuth } from "@/lib/auth";

const features = [
  { icon: Activity, title: "Glycémie en 10 secondes", text: "Saisie en 3 touches, conversion g/L ↔ mmol/L, temps dans la cible et moyennes glissantes." },
  { icon: BellRing, title: "Alertes intelligentes", text: "Hypo ou hyper détectée en moins de 5 secondes, SMS pour les situations critiques, escalade au soignant." },
  { icon: Stethoscope, title: "Votre soignant connecté", text: "Prescriptions, rappels de prise, rendez-vous et conseils : le suivi continue entre deux consultations." },
  { icon: ShieldCheck, title: "Vous décidez du partage", text: "Consentement par catégorie, retrait immédiat, et l'historique de qui a consulté votre dossier." },
  { icon: BrainCircuit, title: "IA explicable", text: "Un score de risque à 30 jours avec ses raisons en clair — une aide au suivi, jamais une décision." },
  { icon: WifiOff, title: "Fonctionne sans réseau", text: "Saisie hors-ligne synchronisée au retour du réseau, ou par simple SMS : « GLY 1,05 JEUN »." },
];

export default function Landing() {
  const { me, loading } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (!loading && me) router.replace(homeFor(me));
  }, [me, loading, router]);

  return (
    <div className="min-h-screen overflow-hidden">
      {/* HERO */}
      <section className="mesh grain relative">
        <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-5">
          <Logo />
          <nav className="flex items-center gap-2">
            <Button href="/connexion" variant="ghost" size="sm">Se connecter</Button>
            <Button href="/inscription" size="sm">Créer un compte</Button>
          </nav>
        </header>
        <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-20 pt-8 lg:grid-cols-[1.1fr_.9fr] lg:pb-28 lg:pt-14">
          <div className="animate-fade-up">
            <span className="inline-flex items-center gap-2 rounded-full border border-brand-200 bg-white/70 px-3 py-1 text-[13px] font-semibold text-brand-800 backdrop-blur">
              <span className="h-2 w-2 animate-pulse rounded-full bg-sun-500" /> Conçu au Sénégal, pour le Sénégal
            </span>
            <h1 className="mt-5 text-[40px] font-extrabold leading-[1.05] text-ink-950 sm:text-[56px]">
              Le diabète se gère <span className="relative whitespace-nowrap text-brand-700">au quotidien<svg className="absolute -bottom-2 left-0 w-full" viewBox="0 0 300 12" preserveAspectRatio="none"><path d="M2 9c60-6 120-8 296-4" stroke="#fe7c11" strokeWidth="4" fill="none" strokeLinecap="round" /></svg></span>,
              <br className="hidden sm:block" /> pas seulement en consultation.
            </h1>
            <p className="mt-6 max-w-xl text-lg leading-relaxed text-ink-600">
              DiabCare 221 relie patients et soignants : mesures, traitements, alertes et rendez-vous dans une seule application,
              même avec un réseau instable.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Button href="/inscription" size="lg" className="px-7">Commencer gratuitement <ArrowRight className="h-5 w-5" /></Button>
              <Button href="/inscription?role=pro" size="lg" variant="secondary" icon={<Stethoscope className="h-5 w-5" />}>Je suis soignant</Button>
            </div>
            <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm font-medium text-ink-500">
              <span className="flex items-center gap-1.5"><Lock className="h-4 w-4 text-brand-600" /> Données chiffrées</span>
              <span className="flex items-center gap-1.5"><Smartphone className="h-4 w-4 text-brand-600" /> Installable sur mobile</span>
              <span className="flex items-center gap-1.5"><MessageSquareText className="h-4 w-4 text-brand-600" /> Saisie par SMS</span>
            </div>
          </div>

          {/* Maquette téléphone */}
          <div className="relative mx-auto w-full max-w-[360px] animate-fade-up [animation-delay:.15s]">
            <div className="absolute -left-10 top-20 hidden h-40 w-40 rounded-full bg-sun-300/40 blur-3xl lg:block" />
            <div className="relative rounded-[2.6rem] border-[10px] border-ink-950 bg-[#f4f7f6] p-4 shadow-[0_40px_80px_-30px_rgba(2,44,37,.6)]">
              <div className="mx-auto mb-3 h-5 w-24 rounded-full bg-ink-950" />
              <p className="text-xs font-semibold text-ink-500">Bonjour Awa 👋</p>
              <p className="font-display text-lg font-extrabold text-ink-950">Votre journée</p>
              <div className="mt-3 rounded-3xl bg-gradient-to-br from-brand-600 to-brand-800 p-4 text-white">
                <p className="text-xs font-semibold text-brand-100">Dernière glycémie · à jeun</p>
                <p className="mt-1 font-display text-4xl font-extrabold">1,08 <span className="text-base font-semibold text-brand-100">g/L</span></p>
                <div className="mt-3 flex items-end gap-1">
                  {[38, 52, 44, 70, 48, 58, 40, 46, 62, 50, 42, 55].map((h, i) => (
                    <span key={i} className="w-full rounded-t-md bg-white/30" style={{ height: h * 0.6 }} />
                  ))}
                </div>
              </div>
              <div className="mt-3 grid grid-cols-2 gap-3">
                <div className="rounded-2xl bg-white p-3 shadow-soft">
                  <p className="text-[11px] font-semibold text-ink-500">Dans la cible</p>
                  <p className="font-display text-2xl font-extrabold text-brand-700">78 %</p>
                </div>
                <div className="rounded-2xl bg-white p-3 shadow-soft">
                  <p className="text-[11px] font-semibold text-ink-500">Observance</p>
                  <p className="font-display text-2xl font-extrabold text-sun-600">92 %</p>
                </div>
              </div>
              <div className="mt-3 flex items-center gap-3 rounded-2xl bg-white p-3 shadow-soft">
                <div className="grid h-9 w-9 place-items-center rounded-xl bg-sun-50 text-sun-600"><HeartPulse className="h-5 w-5" /></div>
                <div className="text-xs">
                  <p className="font-bold text-ink-900">Metformine 850 mg</p>
                  <p className="text-ink-500">Prise de 20:00 — dans 25 min</p>
                </div>
              </div>
            </div>
            <div className="absolute -right-4 top-28 animate-float rounded-2xl bg-white px-3 py-2 text-xs font-semibold shadow-lift sm:-right-10">
              <span className="text-brand-700">●</span> Synchronisé hors-ligne
            </div>
          </div>
        </div>
      </section>

      {/* FEATURES */}
      <section className="mx-auto max-w-6xl px-5 py-20">
        <p className="text-center text-[13px] font-bold uppercase tracking-widest text-brand-700">Tout le parcours de soin</p>
        <h2 className="mx-auto mt-2 max-w-2xl text-center text-3xl font-extrabold text-ink-950 sm:text-4xl">Une plateforme, trois espaces, un même objectif : moins de complications.</h2>
        <div className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {features.map((f, i) => (
            <div key={f.title} className="card group p-6 transition hover:-translate-y-1 hover:shadow-lift animate-fade-up" style={{ animationDelay: `${i * 60}ms` }}>
              <div className="grid h-12 w-12 place-items-center rounded-2xl bg-brand-50 text-brand-700 transition group-hover:bg-brand-700 group-hover:text-white">
                <f.icon className="h-6 w-6" />
              </div>
              <h3 className="mt-4 text-lg font-bold text-ink-900">{f.title}</h3>
              <p className="mt-1.5 text-[15px] leading-relaxed text-ink-500">{f.text}</p>
            </div>
          ))}
        </div>
      </section>

      {/* SMS */}
      <section className="mx-auto max-w-6xl px-5 pb-20">
        <div className="grain relative overflow-hidden rounded-4xl bg-gradient-to-br from-brand-800 to-brand-950 p-8 text-white sm:p-12">
          <div className="absolute -right-16 -top-16 h-64 w-64 rounded-full bg-sun-500/30 blur-3xl" />
          <div className="relative grid items-center gap-8 lg:grid-cols-2">
            <div>
              <h2 className="text-3xl font-extrabold">Pas de smartphone ? Pas de problème.</h2>
              <p className="mt-3 text-brand-100">Envoyez votre glycémie par SMS. Elle est enregistrée, analysée, et votre soignant est prévenu si besoin.</p>
              <Button href="/inscription" variant="sun" size="lg" className="mt-6">Créer mon compte</Button>
            </div>
            <div className="space-y-3 font-mono text-sm">
              <div className="ml-auto w-fit rounded-2xl rounded-br-md bg-white px-4 py-2.5 font-semibold text-ink-900">GLY 1,05 JEUN</div>
              <div className="w-fit max-w-xs rounded-2xl rounded-bl-md bg-brand-600/80 px-4 py-2.5">DiabCare: glycémie 1,05 g/L enregistrée. ✓</div>
              <div className="ml-auto w-fit rounded-2xl rounded-br-md bg-white px-4 py-2.5 font-semibold text-ink-900">TA 135/85</div>
              <div className="w-fit max-w-xs rounded-2xl rounded-bl-md bg-brand-600/80 px-4 py-2.5">DiabCare: tension 135/85 enregistrée.</div>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-ink-200/70 py-8">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-5 text-sm text-ink-500 sm:flex-row">
          <Logo />
          <p>Aide au suivi — ne remplace pas une consultation médicale.</p>
          <Link href="/connexion" className="font-semibold text-brand-700 hover:underline">Espace professionnel</Link>
        </div>
      </footer>
    </div>
  );
}
