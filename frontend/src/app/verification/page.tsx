"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import { OtpInput } from "@/components/otp";
import { AuthLayout, DevCode } from "@/components/auth-layout";
import { Clock3 } from "lucide-react";
import { Button, Notice } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { homeFor, useAuth } from "@/lib/auth";

function Verify() {
  const id = useSearchParams().get("id") || "";
  const router = useRouter();
  const { login } = useAuth();
  const [code, setCode] = useState("");
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [dev, setDev] = useState<string | undefined>();
  const [cool, setCool] = useState(30);
  const [attente, setAttente] = useState<string | null>(null);

  useEffect(() => { setDev(sessionStorage.getItem("dc_dev_otp") || undefined); }, []);
  useEffect(() => { if (cool > 0) { const t = setTimeout(() => setCool(cool - 1), 1000); return () => clearTimeout(t); } }, [cool]);

  async function submit(e?: React.FormEvent) {
    e?.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      const t = await api("/auth/verify-otp", { method: "POST", body: { identifiant: id, code } });
      sessionStorage.removeItem("dc_dev_otp");
      if (t.statut === "A_VALIDER") { setAttente(t.message); return; }
      const me = await login(t);
      router.replace(homeFor(me));
    } catch (e) {
      setErr(errMsg(e));
      setCode("");
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => { if (code.length === 6 && !busy) submit(); /* eslint-disable-next-line */ }, [code]);

  async function resend() {
    const r = await api("/auth/resend-otp", { method: "POST", body: { identifiant: id } });
    if (r.dev_otp) { setDev(r.dev_otp); sessionStorage.setItem("dc_dev_otp", r.dev_otp); }
    setCool(30);
  }

  if (attente) return (
    <AuthLayout title="Compte en attente de validation" subtitle="Encore une petite étape avant d'accéder à DiabCare 221.">
      <div className="space-y-5">
        <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          <Clock3 className="mt-0.5 h-5 w-5 shrink-0" />
          <p>{attente}</p>
        </div>
        <Button href="/" variant="secondary" size="lg" className="w-full">Retour à l'accueil</Button>
      </div>
    </AuthLayout>
  );

  return (
    <AuthLayout title="Vérifiez votre identité" subtitle={<>Saisissez le code à 6 chiffres envoyé à <b className="text-ink-800">{id}</b>. Il expire dans 10 minutes.</>}>
      <form onSubmit={submit} className="space-y-5">
        <DevCode code={dev} />
        {err && <Notice tone="red">{err}</Notice>}
        <OtpInput value={code} onChange={setCode} />
        <Button type="submit" loading={busy} disabled={code.length !== 6} size="lg" className="w-full">Valider</Button>
        <p className="text-center text-sm text-ink-500">
          Rien reçu ? {cool > 0 ? <span>Renvoyer dans {cool} s</span> : <button type="button" onClick={resend} className="font-semibold text-brand-700 hover:underline">Renvoyer le code</button>}
        </p>
      </form>
    </AuthLayout>
  );
}

export default function Page() {
  return <Suspense><Verify /></Suspense>;
}
