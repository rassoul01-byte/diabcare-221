"use client";

import { Eye, EyeOff, LogIn, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { AuthLayout, DevCode } from "@/components/auth-layout";
import { OtpInput } from "@/components/otp";
import { Button, Field, Input, Notice } from "@/components/ui";
import { api, errMsg, type ApiError } from "@/lib/api";
import { homeFor, useAuth } from "@/lib/auth";

const DEMO = [
  ["Patiente", "awa.diop@demo.sn"],
  ["Endocrinologue", "dr.ndiaye@diabcare.sn"],
  ["Admin", "admin@diabcare.sn"],
];

export default function Connexion() {
  const router = useRouter();
  const { login } = useAuth();
  const [id, setId] = useState("");
  const [pwd, setPwd] = useState("");
  const [show, setShow] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [mfa, setMfa] = useState<{ dev?: string } | null>(null);
  const [code, setCode] = useState("");

  async function finish(t: any) {
    const me = await login(t);
    router.replace(homeFor(me));
  }

  async function verifyMfa(e?: React.FormEvent) {
    e?.preventDefault();
    setErr(null);
    setBusy(true);
    try {
      await finish(await api("/auth/login/mfa", { method: "POST", body: { identifiant: id, code } }));
    } catch (e) {
      setErr(errMsg(e));
      setCode("");
    } finally {
      setBusy(false);
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setBusy(true);
    try {
      const t = await api("/auth/login", { method: "POST", body: { identifiant: id, mot_de_passe: pwd } });
      if (t.mfa_requis) {
        setMfa({ dev: t.dev_otp });
        return;
      }
      await finish(t);
    } catch (e) {
      const a = e as ApiError;
      if (a.code === "NOT_VERIFIED") router.push(`/verification?id=${encodeURIComponent(id)}`);
      setErr(errMsg(e));
    } finally {
      setBusy(false);
    }
  }

  if (mfa)
    return (
      <AuthLayout title="Vérification en deux étapes" subtitle={<>Compte administrateur : saisissez le code envoyé à <b className="text-ink-800">{id}</b>.</>}
        footer={<button onClick={() => { setMfa(null); setCode(""); setErr(null); }} className="font-semibold text-brand-700 hover:underline">Retour</button>}>
        <form onSubmit={verifyMfa} className="space-y-5">
          <DevCode code={mfa.dev} />
          {err && <Notice tone="red">{err}</Notice>}
          <OtpInput value={code} onChange={(v) => { setCode(v); }} />
          <Button type="submit" loading={busy} disabled={code.length !== 6} size="lg" className="w-full" icon={<ShieldCheck className="h-5 w-5" />}>Valider</Button>
        </form>
      </AuthLayout>
    );

  return (
    <AuthLayout
      title="Bon retour 👋"
      subtitle="Connectez-vous avec votre e-mail ou votre numéro de téléphone."
      footer={<>Pas encore de compte ? <Link href="/inscription" className="font-semibold text-brand-700 hover:underline">Créer un compte</Link></>}
    >
      <form onSubmit={submit} className="space-y-4">
        {err && <Notice tone="red">{err}</Notice>}
        <Field label="E-mail ou téléphone">
          <Input autoFocus autoComplete="username" value={id} onChange={(e) => setId(e.target.value)} placeholder="awa@exemple.sn ou 77 123 45 67" required />
        </Field>
        <Field label={<span className="flex justify-between">Mot de passe <Link href="/mot-de-passe" className="font-semibold text-brand-700 hover:underline">Oublié ?</Link></span>}>
          <div className="relative">
            <Input type={show ? "text" : "password"} autoComplete="current-password" value={pwd} onChange={(e) => setPwd(e.target.value)} required className="pr-11" />
            <button type="button" onClick={() => setShow(!show)} className="absolute right-2 top-1/2 grid h-8 w-8 -translate-y-1/2 place-items-center rounded-lg text-ink-400 hover:text-ink-700" aria-label="Afficher le mot de passe">
              {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
        </Field>
        <Button type="submit" loading={busy} className="w-full" size="lg" icon={<LogIn className="h-5 w-5" />}>Se connecter</Button>
      </form>
      {process.env.NODE_ENV !== "production" && (
        <div className="mt-6 rounded-2xl border border-ink-200 bg-white/70 p-4">
          <p className="text-xs font-bold uppercase tracking-wider text-ink-500">Comptes de démonstration · mot de passe <span className="font-mono normal-case">Diabcare2026</span></p>
          <div className="mt-2 flex flex-wrap gap-2">
            {DEMO.map(([l, e]) => (
              <button key={e} type="button" onClick={() => { setId(e); setPwd("Diabcare2026"); }} className="rounded-xl bg-ink-100 px-3 py-1.5 text-sm font-semibold text-ink-700 hover:bg-brand-50 hover:text-brand-800">{l}</button>
            ))}
          </div>
        </div>
      )}
    </AuthLayout>
  );
}
