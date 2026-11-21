"use client";

import Link from "next/link";
import { useState } from "react";
import { AuthLayout, DevCode } from "@/components/auth-layout";
import { Button, Field, Input, Notice } from "@/components/ui";
import { api, errMsg } from "@/lib/api";
import { OtpInput } from "@/components/otp";

export default function MotDePasse() {
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [id, setId] = useState("");
  const [code, setCode] = useState("");
  const [pwd, setPwd] = useState("");
  const [dev, setDev] = useState<string>();
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function ask(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api("/auth/password/forgot", { method: "POST", body: { identifiant: id } });
      setDev(r.dev_otp);
      setStep(2);
    } finally {
      setBusy(false);
    }
  }
  async function reset(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr(null);
    try {
      await api("/auth/password/reset", { method: "POST", body: { identifiant: id, code, nouveau_mot_de_passe: pwd } });
      setStep(3);
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout title="Mot de passe oublié" subtitle="Nous vous envoyons un code valable 30 minutes." footer={<Link href="/connexion" className="font-semibold text-brand-700 hover:underline">Retour à la connexion</Link>}>
      {step === 1 && (
        <form onSubmit={ask} className="space-y-4">
          <Field label="E-mail ou téléphone"><Input value={id} onChange={(e) => setId(e.target.value)} required autoFocus /></Field>
          <Button type="submit" loading={busy} size="lg" className="w-full">Recevoir un code</Button>
        </form>
      )}
      {step === 2 && (
        <form onSubmit={reset} className="space-y-4">
          <DevCode code={dev} />
          <Notice tone="blue">Si un compte correspond, un code vient d'être envoyé.</Notice>
          {err && <Notice tone="red">{err}</Notice>}
          <OtpInput value={code} onChange={setCode} />
          <Field label="Nouveau mot de passe" hint="10 caractères minimum, lettres et chiffres"><Input type="password" value={pwd} onChange={(e) => setPwd(e.target.value)} required minLength={10} autoComplete="new-password" /></Field>
          <Button type="submit" loading={busy} disabled={code.length !== 6} size="lg" className="w-full">Changer le mot de passe</Button>
        </form>
      )}
      {step === 3 && (
        <div className="space-y-4">
          <Notice tone="green" title="Mot de passe modifié">Toutes vos sessions ont été déconnectées par sécurité.</Notice>
          <Button href="/connexion" size="lg" className="w-full">Se connecter</Button>
        </div>
      )}
    </AuthLayout>
  );
}
