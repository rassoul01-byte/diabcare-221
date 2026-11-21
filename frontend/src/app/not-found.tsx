import Link from "next/link";
import { Logo } from "@/components/logo";

export default function NotFound() {
  return (
    <div className="mesh grid min-h-screen place-items-center px-6 text-center">
      <div>
        <Logo />
        <p className="mt-10 font-display text-7xl font-extrabold text-brand-700">404</p>
        <h1 className="mt-2 text-2xl font-extrabold">Page introuvable</h1>
        <p className="mt-2 text-ink-500">Cette page n'existe pas ou a été déplacée.</p>
        <Link href="/" className="mt-6 inline-flex h-11 items-center rounded-xl bg-brand-700 px-5 font-semibold text-white">Retour à l'accueil</Link>
      </div>
    </div>
  );
}
