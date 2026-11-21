"use client";

import { KeyRound, Laptop, LogOut, Phone, ShieldCheck, Smartphone } from "lucide-react";
import { useState } from "react";
import { api, errMsg } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { relative } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { DevCode } from "./auth-layout";
import { OtpInput } from "./otp";
import { Badge, Button, Card, CardHeader, Field, Input, Notice, Skeleton, useToast } from "./ui";

function device(agent: string | null) {
  const a = (agent || "").toLowerCase();
  if (/android|iphone|mobile/.test(a)) return { icon: Smartphone, label: /iphone/.test(a) ? "iPhone" : "Mobile" };
  return { icon: Laptop, label: a.includes("windows") ? "Ordinateur Windows" : a.includes("mac") ? "Mac" : a ? "Navigateur" : "Appareil" };
}

function Password() {
  const [f, setF] = useState({ a: "", n: "", c: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const toast = useToast();
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    if (f.n !== f.c) return setErr("Les nouveaux mots de passe ne correspondent pas");
    setBusy(true);
    try {
      const r = await api("/auth/password/change", { method: "POST", body: { ancien_mot_de_passe: f.a, nouveau_mot_de_passe: f.n } });
      toast("success", r.message);
      setF({ a: "", n: "", c: "" });
    } catch (e) { setErr(errMsg(e)); } finally { setBusy(false); }
  }
  return (
    <Card>
      <CardHeader title="Mot de passe" icon={<KeyRound className="h-5 w-5" />} subtitle="Vos autres appareils seront déconnectés" />
      <form onSubmit={submit} className="space-y-3 p-5">
        {err && <Notice tone="red">{err}</Notice>}
        <Field label="Mot de passe actuel"><Input type="password" autoComplete="current-password" value={f.a} onChange={(e) => setF({ ...f, a: e.target.value })} required /></Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="Nouveau" hint="10 caractères min., lettres et chiffres"><Input type="password" autoComplete="new-password" value={f.n} onChange={(e) => setF({ ...f, n: e.target.value })} required minLength={10} /></Field>
          <Field label="Confirmer"><Input type="password" autoComplete="new-password" value={f.c} onChange={(e) => setF({ ...f, c: e.target.value })} required /></Field>
        </div>
        <Button type="submit" loading={busy}>Changer le mot de passe</Button>
      </form>
    </Card>
  );
}

function Telephone() {
  const { me, reload } = useAuth();
  const [tel, setTel] = useState("");
  const [step, setStep] = useState<{ dev?: string } | null>(null);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const toast = useToast();
  async function ask(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    setBusy(true);
    try { const r = await api("/me/telephone", { method: "POST", body: { telephone: tel } }); setStep({ dev: r.dev_otp }); toast("info", r.message); }
    catch (e) { setErr(errMsg(e)); } finally { setBusy(false); }
  }
  async function verify() {
    setBusy(true);
    setErr(null);
    try { await api("/me/telephone/verifier", { method: "POST", body: { code } }); toast("success", "Numéro vérifié"); setStep(null); setTel(""); setCode(""); reload(); }
    catch (e) { setErr(errMsg(e)); setCode(""); } finally { setBusy(false); }
  }
  return (
    <Card>
      <CardHeader title="Téléphone" icon={<Phone className="h-5 w-5" />} subtitle="Utilisé pour les alertes SMS et la saisie par SMS" />
      <div className="space-y-3 p-5">
        <div className="flex items-center gap-2 text-sm">
          <span className="font-semibold text-ink-800">{me?.telephone || "Aucun numéro"}</span>
          {me?.telephone && me.telephone_verifie ? <Badge tone="green"><ShieldCheck className="h-3.5 w-3.5" />vérifié</Badge> : me?.telephone ? <Badge tone="amber">non vérifié</Badge> : null}
        </div>
        {err && <Notice tone="red">{err}</Notice>}
        {!step ? (
          <form onSubmit={ask} className="flex flex-col gap-2 sm:flex-row">
            <Input type="tel" value={tel} onChange={(e) => setTel(e.target.value)} placeholder="77 123 45 67" required />
            <Button type="submit" loading={busy} variant="secondary" className="shrink-0">{me?.telephone ? "Changer" : "Ajouter"}</Button>
          </form>
        ) : (
          <div className="space-y-3">
            <DevCode code={step.dev} />
            <p className="text-sm text-ink-500">Saisissez le code reçu par SMS. Votre numéro actuel reste actif tant que le nouveau n'est pas vérifié.</p>
            <OtpInput value={code} onChange={setCode} />
            <div className="flex gap-2"><Button variant="ghost" onClick={() => setStep(null)}>Annuler</Button><Button onClick={verify} loading={busy} disabled={code.length !== 6}>Vérifier</Button></div>
          </div>
        )}
      </div>
    </Card>
  );
}

function Sessions() {
  const { data, reload } = useApi<any[]>("/auth/sessions");
  const [busy, setBusy] = useState(false);
  const toast = useToast();
  async function revoke() {
    setBusy(true);
    try { const r = await api("/auth/sessions/revoquer", { method: "POST" }); toast("success", `${r.revoquees} appareil(s) déconnecté(s)`); reload(); }
    catch (e) { toast("error", errMsg(e)); } finally { setBusy(false); }
  }
  const autres = (data || []).filter((s) => !s.courante).length;
  return (
    <Card className="lg:col-span-2">
      <CardHeader title="Appareils connectés" icon={<Laptop className="h-5 w-5" />} subtitle="Déconnectez un appareil perdu ou partagé" action={autres > 0 && <Button size="sm" variant="secondary" loading={busy} onClick={revoke} icon={<LogOut className="h-4 w-4" />}>Déconnecter les autres ({autres})</Button>} />
      <div className="mt-2">
        {!data ? <Skeleton className="m-5 h-24" /> : data.map((s) => {
          const d = device(s.agent);
          return (
            <div key={s.id_session} className="flex items-center gap-3 border-t border-ink-100 px-5 py-3">
              <div className="grid h-10 w-10 place-items-center rounded-xl bg-ink-50 text-ink-600"><d.icon className="h-5 w-5" /></div>
              <div className="min-w-0 flex-1"><p className="text-sm font-semibold">{d.label}{s.courante && <Badge tone="green" className="ml-2">cet appareil</Badge>}</p><p className="truncate text-xs text-ink-400">Connecté {relative(s.created_at)}{s.ip && ` · ${s.ip}`}</p></div>
            </div>
          );
        })}
      </div>
    </Card>
  );
}

export function AccountSecurity() {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Password />
      <Telephone />
      <Sessions />
    </div>
  );
}
