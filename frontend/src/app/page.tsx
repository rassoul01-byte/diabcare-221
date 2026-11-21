"use client";

import {
  Activity, ArrowRight, BarChart3, Bell, BellRing, BrainCircuit, CalendarDays, Check, ClipboardCheck, HeartPulse, Home,
  Lock, MessageSquareText, Pill, ShieldCheck, Signal, Smartphone, Stethoscope, TriangleAlert, User, UserCog, Users, Wifi, WifiOff,
} from "lucide-react";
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

const espaces = [
  {
    icon: User, nom: "Patient", accroche: "Votre diabète, dans votre poche.", tone: "bg-brand-50 text-brand-700",
    points: ["Glycémie, tension, poids, HbA1c, repas, activité", "Rappels de prise et observance", "Alertes et conseils personnalisés", "Partage contrôlé avec vos soignants"],
  },
  {
    icon: Stethoscope, nom: "Soignant", accroche: "Vos patients, priorisés par le risque.", tone: "bg-sun-50 text-sun-600", vedette: true,
    points: ["Tableau de bord trié par urgence", "Prescriptions et ajustements à distance", "Agenda de rendez-vous sans chevauchement", "Score de risque IA expliqué"],
  },
  {
    icon: UserCog, nom: "Administration", accroche: "Une plateforme sûre et traçable.", tone: "bg-ink-100 text-ink-700",
    points: ["Validation des professionnels", "Règles d'alerte validées médicalement", "Journal d'audit infalsifiable", "Supervision et annonces"],
  },
];

const etapes = [
  { n: "1", icon: Smartphone, titre: "Je crée mon compte", texte: "Avec mon numéro de téléphone, vérifié par SMS. Moins de deux minutes." },
  { n: "2", icon: ClipboardCheck, titre: "Je saisis mes mesures", texte: "Dans l'application, même hors-ligne, ou par SMS depuis n'importe quel téléphone." },
  { n: "3", icon: Users, titre: "Mon soignant me suit", texte: "Il voit mes tendances, reçoit les alertes critiques et ajuste mon traitement." },
];

/* Glycémies de la semaine (g/L) pour le mini-graphique du téléphone */
const semaine = [1.32, 1.18, 1.45, 1.12, 0.98, 1.21, 1.08];
const W = 240, H = 74, MIN = 0.5, MAX = 2.0;
const px = (i: number) => (i / (semaine.length - 1)) * W;
const py = (v: number) => H - ((v - MIN) / (MAX - MIN)) * H;
const ligne = semaine.map((v, i) => `${i ? "L" : "M"}${px(i).toFixed(1)} ${py(v).toFixed(1)}`).join(" ");
const aire = `${ligne} L${W} ${H} L0 ${H} Z`;

function Telephone() {
  return (
    <div className="relative mx-auto w-[min(320px,86vw)]">
      {/* Boutons latéraux */}
      <span className="absolute -left-[3px] top-[110px] h-8 w-[3px] rounded-l bg-ink-800" />
      <span className="absolute -left-[3px] top-[160px] h-14 w-[3px] rounded-l bg-ink-800" />
      <span className="absolute -left-[3px] top-[228px] h-14 w-[3px] rounded-l bg-ink-800" />
      <span className="absolute -right-[3px] top-[180px] h-20 w-[3px] rounded-r bg-ink-800" />

      <div className="rounded-[3.2rem] bg-ink-950 p-[11px] shadow-[0_50px_100px_-30px_rgba(2,44,37,.65),inset_0_0_0_1.5px_rgba(255,255,255,.08)]">
        <div className="relative flex aspect-[9/19.5] flex-col overflow-hidden rounded-[2.5rem] bg-[#f3f6f5]">
          {/* Barre d'état + île */}
          <div className="relative flex items-center justify-between px-7 pb-1 pt-3.5 text-[11px] font-bold text-ink-900">
            <span>09:41</span>
            <span className="absolute left-1/2 top-2.5 h-[26px] w-[92px] -translate-x-1/2 rounded-full bg-ink-950" />
            <span className="flex items-center gap-1"><Signal className="h-3 w-3" /><Wifi className="h-3 w-3" /><span className="ml-0.5 h-[10px] w-[20px] rounded-[3px] border border-ink-900 p-[1.5px]"><span className="block h-full w-3/4 rounded-[1px] bg-ink-900" /></span></span>
          </div>

          <div className="flex flex-1 flex-col gap-2.5 px-4 pt-3">
            {/* En-tête */}
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <span className="grid h-9 w-9 place-items-center rounded-full bg-gradient-to-br from-sun-300 to-sun-500 text-xs font-extrabold text-white">AD</span>
                <div className="leading-tight">
                  <p className="text-[11px] font-medium text-ink-500">Bonjour Awa 👋</p>
                  <p className="font-display text-[15px] font-extrabold text-ink-950">Votre journée</p>
                </div>
              </div>
              <span className="relative grid h-9 w-9 place-items-center rounded-full bg-white shadow-soft">
                <Bell className="h-4 w-4 text-ink-700" />
                <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-sun-500 ring-2 ring-white" />
              </span>
            </div>

            {/* Carte glycémie */}
            <div className="relative overflow-hidden rounded-[1.4rem] bg-gradient-to-br from-brand-600 via-brand-700 to-brand-900 p-3.5 text-white">
              <div className="absolute -right-8 -top-10 h-28 w-28 rounded-full bg-white/10" />
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-[10.5px] font-semibold text-brand-100">Dernière glycémie · à jeun</p>
                  <p className="mt-0.5 font-display text-[34px] font-extrabold leading-none">1,08 <span className="text-sm font-semibold text-brand-100">g/L</span></p>
                </div>
                <span className="rounded-full bg-white/15 px-2 py-0.5 text-[10px] font-bold">Dans la cible</span>
              </div>
              <svg viewBox={`0 0 ${W} ${H}`} className="mt-2 h-[74px] w-full overflow-visible" preserveAspectRatio="none">
                <defs>
                  <linearGradient id="aireGly" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#fff" stopOpacity=".35" /><stop offset="1" stopColor="#fff" stopOpacity="0" /></linearGradient>
                </defs>
                <rect x="0" y={py(1.3)} width={W} height={py(0.7) - py(1.3)} fill="#fff" opacity=".08" rx="4" />
                <path d={aire} fill="url(#aireGly)" />
                <path d={ligne} fill="none" stroke="#fff" strokeWidth="2.2" strokeLinejoin="round" strokeLinecap="round" vectorEffect="non-scaling-stroke" />
                <circle cx={px(6)} cy={py(1.08)} r="4" fill="#fe7c11" stroke="#fff" strokeWidth="2" />
              </svg>
              <div className="mt-1 flex justify-between text-[9.5px] font-semibold text-brand-100/80">
                {["L", "M", "M", "J", "V", "S", "D"].map((j, i) => <span key={i}>{j}</span>)}
              </div>
            </div>

            {/* Indicateurs */}
            <div className="grid grid-cols-2 gap-2.5">
              <div className="rounded-2xl bg-white p-3 shadow-soft">
                <p className="text-[10px] font-semibold text-ink-500">Temps dans la cible</p>
                <p className="font-display text-xl font-extrabold text-brand-700">78 %</p>
                <span className="mt-1 block h-1.5 rounded-full bg-brand-50"><span className="block h-full w-[78%] rounded-full bg-brand-500" /></span>
              </div>
              <div className="rounded-2xl bg-white p-3 shadow-soft">
                <p className="text-[10px] font-semibold text-ink-500">Observance</p>
                <p className="font-display text-xl font-extrabold text-sun-600">92 %</p>
                <span className="mt-1 block h-1.5 rounded-full bg-sun-50"><span className="block h-full w-[92%] rounded-full bg-sun-500" /></span>
              </div>
            </div>

            {/* Rappel de prise */}
            <div className="flex items-center gap-2.5 rounded-2xl bg-white p-2.5 shadow-soft">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-sun-50 text-sun-600"><Pill className="h-[18px] w-[18px]" /></span>
              <div className="min-w-0 flex-1 text-[11px] leading-tight">
                <p className="font-bold text-ink-900">Metformine 850 mg</p>
                <p className="text-ink-500">Prise de 20:00 · dans 25 min</p>
              </div>
              <span className="flex items-center gap-1 rounded-full bg-brand-600 px-2.5 py-1 text-[10px] font-bold text-white"><Check className="h-3 w-3" />Pris</span>
            </div>

            {/* Prochain rendez-vous */}
            <div className="flex items-center gap-2.5 rounded-2xl bg-white p-2.5 shadow-soft">
              <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-brand-50 text-brand-700"><CalendarDays className="h-[18px] w-[18px]" /></span>
              <div className="min-w-0 flex-1 text-[11px] leading-tight">
                <p className="font-bold text-ink-900">Dr Ndiaye · Endocrinologie</p>
                <p className="text-ink-500">Mardi 25 nov. · 10:30</p>
              </div>
            </div>

            {/* Barre d'onglets */}
            <div className="mt-auto -mx-4 border-t border-ink-100 bg-white/90 px-6 pb-5 pt-2.5 backdrop-blur">
              <div className="flex items-center justify-between text-ink-400">
                {[Home, BarChart3, HeartPulse, CalendarDays, User].map((I, i) => (
                  <span key={i} className={i === 0 ? "grid h-8 w-8 place-items-center rounded-xl bg-brand-50 text-brand-700" : "grid h-8 w-8 place-items-center"}><I className="h-[18px] w-[18px]" /></span>
                ))}
              </div>
              <span className="mx-auto mt-2.5 block h-1 w-24 rounded-full bg-ink-900" />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function TelephoneSms() {
  const msgs: [boolean, string, string][] = [
    [true, "GLY 1,05 JEUN", "07:12"],
    [false, "DiabCare : glycémie à jeun 1,05 g/L enregistrée. Dans la cible ✓", "07:12"],
    [true, "TA 135/85", "07:15"],
    [false, "DiabCare : tension 135/85 enregistrée. Légèrement élevée, pensez à limiter le sel.", "07:15"],
  ];
  return (
    <div className="mx-auto w-full max-w-[340px] rounded-[2.2rem] bg-ink-950/60 p-2.5 shadow-2xl ring-1 ring-white/10 backdrop-blur">
      <div className="overflow-hidden rounded-[1.7rem] bg-[#f3f6f5] text-ink-900">
        <div className="flex items-center gap-2.5 border-b border-ink-100 bg-white px-4 py-3">
          <span className="grid h-8 w-8 place-items-center rounded-full bg-brand-600 text-white"><HeartPulse className="h-4 w-4" /></span>
          <div className="leading-tight">
            <p className="text-sm font-bold">DiabCare 221</p>
            <p className="text-[11px] text-ink-500">SMS · fonctionne sur tout téléphone</p>
          </div>
        </div>
        <div className="space-y-2.5 px-3 py-4 text-[13px]">
          {msgs.map(([moi, t, h], i) => (
            <div key={i} className={moi ? "flex justify-end" : "flex"}>
              <div className={moi ? "max-w-[78%] rounded-2xl rounded-br-md bg-brand-600 px-3.5 py-2 font-mono font-semibold text-white" : "max-w-[85%] rounded-2xl rounded-bl-md bg-white px-3.5 py-2 shadow-soft"}>
                {t}
                <span className={moi ? "ml-2 text-[10px] font-sans font-medium text-brand-100" : "ml-2 text-[10px] text-ink-400"}>{h}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function Landing() {
  const { me, loading } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (!loading && me) router.replace(homeFor(me));
  }, [me, loading, router]);

  return (
    <div className="min-h-screen overflow-x-hidden">
      {/* EN-TÊTE */}
      <header className="sticky top-0 z-30 border-b border-transparent bg-[#f4f7f6]/75 backdrop-blur-lg">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3.5">
          <Logo />
          <nav className="flex items-center gap-1 sm:gap-2">
            <a href="#espaces" className="hidden rounded-lg px-3 py-2 text-sm font-semibold text-ink-600 hover:text-ink-950 md:block">Espaces</a>
            <a href="#fonctionnement" className="hidden rounded-lg px-3 py-2 text-sm font-semibold text-ink-600 hover:text-ink-950 md:block">Fonctionnement</a>
            <Button href="/connexion" variant="ghost" size="sm" className="whitespace-nowrap">Se connecter</Button>
            <Button href="/inscription" size="sm" className="whitespace-nowrap"><span className="sm:hidden">S'inscrire</span><span className="hidden sm:inline">Créer un compte</span></Button>
          </nav>
        </div>
      </header>

      {/* HERO */}
      <section className="mesh grain relative -mt-[62px] pt-[62px]">
        <div className="mx-auto grid max-w-6xl items-center gap-14 px-5 pb-20 pt-10 lg:grid-cols-[1.05fr_.95fr] lg:pb-24 lg:pt-14">
          <div className="animate-fade-up">
            <span className="inline-flex items-center gap-2 rounded-full border border-brand-200 bg-white/70 px-3 py-1 text-[13px] font-semibold text-brand-800 backdrop-blur">
              <span className="h-2 w-2 animate-pulse rounded-full bg-sun-500" /> Conçu au Sénégal, pour le Sénégal
            </span>
            <h1 className="mt-5 text-[40px] font-extrabold leading-[1.05] tracking-tight text-ink-950 sm:text-[58px]">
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
            <div className="mt-10 grid max-w-lg gap-2.5 sm:grid-cols-3 sm:gap-3">
              {[
                { icon: Lock, t: "Données chiffrées", s: "Accès sur consentement" },
                { icon: Smartphone, t: "Installable", s: "Android, iPhone, PC" },
                { icon: MessageSquareText, t: "Par SMS", s: "Sans smartphone" },
              ].map(({ icon: I, t, s }) => (
                <div key={t} className="flex items-center gap-3 rounded-2xl border border-white/80 bg-white/60 p-3 backdrop-blur sm:block">
                  <I className="h-5 w-5 shrink-0 text-brand-600" />
                  <div><p className="text-sm font-bold text-ink-900 sm:mt-1.5">{t}</p>
                  <p className="text-xs text-ink-500">{s}</p></div>
                </div>
              ))}
            </div>
          </div>

          {/* Téléphone + cartes flottantes */}
          <div className="relative animate-fade-up [animation-delay:.15s]">
            <div className="absolute left-1/2 top-1/2 h-[420px] w-[420px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-gradient-to-br from-brand-300/40 to-sun-300/40 blur-3xl" />
            <div className="relative">
              <Telephone />
              <div className="absolute -left-2 bottom-[16%] hidden w-[210px] animate-float rounded-2xl bg-white p-3 shadow-lift sm:block lg:-left-20">
                <div className="flex items-start gap-2.5">
                  <span className="grid h-8 w-8 shrink-0 animate-pulse-ring place-items-center rounded-full bg-red-50 text-red-600"><TriangleAlert className="h-4 w-4" /></span>
                  <div className="text-xs leading-snug">
                    <p className="font-bold text-ink-900">Hypoglycémie 0,62 g/L</p>
                    <p className="text-ink-500">Resucrage conseillé · soignant prévenu</p>
                  </div>
                </div>
              </div>
              <div className="absolute -right-2 bottom-[4%] hidden animate-float rounded-2xl bg-white px-3.5 py-2.5 shadow-lift [animation-delay:-3s] sm:block lg:-right-10">
                <p className="flex items-center gap-2 text-xs font-bold text-ink-900"><span className="h-2 w-2 rounded-full bg-brand-500" />Synchronisé hors-ligne</p>
                <p className="mt-0.5 text-[11px] text-ink-500">3 mesures envoyées au retour du réseau</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* TROIS ESPACES */}
      <section id="espaces" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-20">
        <p className="text-center text-[13px] font-bold uppercase tracking-widest text-brand-700">Tout le parcours de soin</p>
        <h2 className="mx-auto mt-2 max-w-2xl text-center text-3xl font-extrabold tracking-tight text-ink-950 sm:text-4xl">Une plateforme, trois espaces, un même objectif : moins de complications.</h2>
        <div className="mt-12 grid gap-5 lg:grid-cols-3">
          {espaces.map((e) => (
            <div key={e.nom} className={e.vedette ? "relative rounded-4xl bg-gradient-to-br from-brand-800 to-brand-950 p-7 text-white shadow-lift lg:-translate-y-3" : "card p-7"}>
              <div className="flex items-center gap-3">
                <span className={e.vedette ? "grid h-12 w-12 place-items-center rounded-2xl bg-white/10 text-sun-300" : `grid h-12 w-12 place-items-center rounded-2xl ${e.tone}`}><e.icon className="h-6 w-6" /></span>
                <div>
                  <p className={e.vedette ? "text-xs font-bold uppercase tracking-wider text-brand-200" : "text-xs font-bold uppercase tracking-wider text-ink-400"}>Espace</p>
                  <h3 className="text-xl font-extrabold">{e.nom}</h3>
                </div>
              </div>
              <p className={e.vedette ? "mt-4 text-[15px] font-semibold text-brand-50" : "mt-4 text-[15px] font-semibold text-ink-800"}>{e.accroche}</p>
              <ul className="mt-4 space-y-2.5">
                {e.points.map((p) => (
                  <li key={p} className={e.vedette ? "flex gap-2.5 text-sm text-brand-100" : "flex gap-2.5 text-sm text-ink-600"}>
                    <Check className={e.vedette ? "mt-0.5 h-4 w-4 shrink-0 text-sun-300" : "mt-0.5 h-4 w-4 shrink-0 text-brand-600"} />{p}
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </section>

      {/* FONCTIONNALITÉS */}
      <section className="border-y border-ink-200/60 bg-white/60">
        <div className="mx-auto max-w-6xl px-5 py-20">
          <div className="flex flex-col justify-between gap-4 md:flex-row md:items-end">
            <div>
              <p className="text-[13px] font-bold uppercase tracking-widest text-brand-700">Fonctionnalités</p>
              <h2 className="mt-2 max-w-xl text-3xl font-extrabold tracking-tight text-ink-950 sm:text-4xl">Pensé pour la réalité du terrain.</h2>
            </div>
            <p className="max-w-md text-ink-500">Réseau instable, téléphones simples, consultations espacées : chaque fonctionnalité répond à une contrainte réelle.</p>
          </div>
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
        </div>
      </section>

      {/* FONCTIONNEMENT */}
      <section id="fonctionnement" className="mx-auto max-w-6xl scroll-mt-20 px-5 py-20">
        <p className="text-center text-[13px] font-bold uppercase tracking-widest text-brand-700">Comment ça marche</p>
        <h2 className="mt-2 text-center text-3xl font-extrabold tracking-tight text-ink-950 sm:text-4xl">Trois étapes pour être suivi.</h2>
        <div className="relative mt-12 grid gap-8 md:grid-cols-3">
          <div className="absolute left-[16%] right-[16%] top-7 hidden border-t-2 border-dashed border-brand-200 md:block" />
          {etapes.map((e) => (
            <div key={e.n} className="relative text-center">
              <div className="relative mx-auto grid h-14 w-14 place-items-center rounded-2xl bg-white text-brand-700 shadow-lift ring-1 ring-brand-100">
                <e.icon className="h-6 w-6" />
                <span className="absolute -right-2 -top-2 grid h-6 w-6 place-items-center rounded-full bg-sun-500 text-xs font-extrabold text-white">{e.n}</span>
              </div>
              <h3 className="mt-5 text-lg font-bold text-ink-900">{e.titre}</h3>
              <p className="mx-auto mt-1.5 max-w-xs text-[15px] leading-relaxed text-ink-500">{e.texte}</p>
            </div>
          ))}
        </div>
      </section>

      {/* SMS */}
      <section className="mx-auto max-w-6xl px-5 pb-20">
        <div className="grain relative overflow-hidden rounded-4xl bg-gradient-to-br from-brand-800 to-brand-950 p-8 text-white sm:p-12">
          <div className="absolute -right-16 -top-16 h-64 w-64 rounded-full bg-sun-500/30 blur-3xl" />
          <div className="absolute -bottom-24 left-1/3 h-64 w-64 rounded-full bg-brand-400/20 blur-3xl" />
          <div className="relative grid items-center gap-10 lg:grid-cols-2">
            <div>
              <span className="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-bold text-brand-100"><MessageSquareText className="h-3.5 w-3.5" />Accessible à tous</span>
              <h2 className="mt-4 text-3xl font-extrabold tracking-tight sm:text-4xl">Pas de smartphone ? Pas de problème.</h2>
              <p className="mt-3 max-w-md text-brand-100">Envoyez votre glycémie ou votre tension par SMS. Elle est enregistrée, analysée, et votre soignant est prévenu si besoin.</p>
              <div className="mt-6 grid max-w-sm grid-cols-2 gap-2 font-mono text-sm">
                {[["GLY 1,05 JEUN", "Glycémie à jeun"], ["TA 135/85", "Tension"], ["POIDS 72", "Poids"], ["GLY 1,60 APRES", "Après repas"]].map(([c, d]) => (
                  <div key={c} className="rounded-xl bg-white/10 px-3 py-2"><p className="font-bold">{c}</p><p className="font-sans text-[11px] text-brand-200">{d}</p></div>
                ))}
              </div>
              <Button href="/inscription" variant="sun" size="lg" className="mt-7">Créer mon compte</Button>
            </div>
            <TelephoneSms />
          </div>
        </div>
      </section>

      {/* APPEL FINAL */}
      <section className="mx-auto max-w-3xl px-5 pb-20 text-center">
        <h2 className="text-3xl font-extrabold tracking-tight text-ink-950 sm:text-4xl">Prêt à mieux vivre avec le diabète ?</h2>
        <p className="mt-3 text-lg text-ink-500">Gratuit pour les patients. Vos données restent les vôtres.</p>
        <div className="mt-7 flex flex-wrap justify-center gap-3">
          <Button href="/inscription" size="lg" className="px-7">Créer mon compte <ArrowRight className="h-5 w-5" /></Button>
          <Button href="/connexion" size="lg" variant="secondary">J'ai déjà un compte</Button>
        </div>
      </section>

      <footer className="border-t border-ink-200/70 bg-white/50">
        <div className="mx-auto grid max-w-6xl gap-8 px-5 py-10 text-sm sm:grid-cols-[1.4fr_1fr_1fr]">
          <div>
            <Logo />
            <p className="mt-3 max-w-xs text-ink-500">Plateforme de suivi des patients diabétiques au Sénégal.</p>
          </div>
          <div>
            <p className="font-bold text-ink-900">Patients</p>
            <ul className="mt-3 space-y-2 text-ink-500">
              <li><Link href="/inscription" className="hover:text-brand-700">Créer un compte</Link></li>
              <li><Link href="/connexion" className="hover:text-brand-700">Se connecter</Link></li>
            </ul>
          </div>
          <div>
            <p className="font-bold text-ink-900">Professionnels</p>
            <ul className="mt-3 space-y-2 text-ink-500">
              <li><Link href="/inscription?role=pro" className="hover:text-brand-700">Rejoindre DiabCare</Link></li>
              <li><Link href="/connexion" className="hover:text-brand-700">Espace professionnel</Link></li>
            </ul>
          </div>
        </div>
        <div className="border-t border-ink-200/60">
          <p className="mx-auto max-w-6xl px-5 py-4 text-xs text-ink-400">© {new Date().getFullYear()} DiabCare 221 · Aide au suivi — ne remplace pas une consultation, un diagnostic ou une prescription.</p>
        </div>
      </footer>
    </div>
  );
}
