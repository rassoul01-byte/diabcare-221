import { CheckCircle2 } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";
import { Logo } from "./logo";

export function AuthLayout({ title, subtitle, children, footer }: { title: string; subtitle?: ReactNode; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1fr_1.05fr]">
      <aside className="grain relative hidden overflow-hidden bg-gradient-to-br from-brand-800 via-brand-900 to-brand-950 p-12 text-white lg:flex lg:flex-col">
        <div className="absolute -right-24 top-24 h-80 w-80 rounded-full bg-sun-500/25 blur-3xl" />
        <div className="absolute -bottom-24 -left-10 h-80 w-80 rounded-full bg-brand-400/25 blur-3xl" />
        <Link href="/"><Logo light /></Link>
        <div className="relative mt-auto max-w-md">
          <h2 className="text-4xl font-extrabold leading-tight">Chaque mesure compte. Chaque alerte arrive à temps.</h2>
          <ul className="mt-8 space-y-4 text-brand-50">
            {["Alerte en moins de 5 secondes après une mesure anormale", "Vos données ne sont partagées qu'avec votre accord", "Fonctionne hors-ligne et par SMS"].map((t) => (
              <li key={t} className="flex gap-3"><CheckCircle2 className="h-5 w-5 shrink-0 text-sun-400" /> {t}</li>
            ))}
          </ul>
        </div>
        <p className="relative mt-12 text-sm text-brand-200">Aide au suivi — ne remplace pas un avis médical.</p>
      </aside>
      <main className="mesh flex flex-col px-5 py-8 sm:px-10">
        <Link href="/" className="lg:hidden"><Logo /></Link>
        <div className="mx-auto my-auto w-full max-w-[440px] py-10 animate-fade-up">
          <h1 className="text-[30px] font-extrabold text-ink-950">{title}</h1>
          {subtitle && <p className="mt-2 text-[15px] text-ink-500">{subtitle}</p>}
          <div className="mt-8">{children}</div>
          {footer && <div className="mt-8 text-center text-sm text-ink-500">{footer}</div>}
        </div>
      </main>
    </div>
  );
}

export function DevCode({ code }: { code?: string }) {
  if (!code) return null;
  return (
    <div className="mb-4 rounded-2xl border border-dashed border-sun-300 bg-sun-50 px-4 py-3 text-sm text-sun-800">
      <b>Mode développement</b> — code reçu par SMS/e-mail : <span className="font-mono text-base font-bold tracking-widest">{code}</span>
    </div>
  );
}
