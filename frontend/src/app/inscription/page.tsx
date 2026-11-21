"use client";

import { HeartHandshake, Stethoscope, UserRound } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { AuthLayout } from "@/components/auth-layout";
import { Button, Field, Input, Notice, Segmented, Select, cx } from "@/components/ui";
import { api, errMsg } from "@/lib/api";

function strength(p: string) {
  let s = 0;
  if (p.length >= 10) s++;
  if (/[a-z]/.test(p) && /[A-Z]/.test(p)) s++;
  if (/\d/.test(p)) s++;
  if (/[^A-Za-z0-9]/.test(p) || p.length >= 14) s++;
  return s;
}

function Form() {
  const params = useSearchParams();
  const router = useRouter();
  const [role, setRole] = useState<"PATIENT" | "PROFESSIONNEL">(params.get("role") === "pro" ? "PROFESSIONNEL" : "PATIENT");
  const [mode, setMode] = useState<"email" | "tel">("email");
  const [f, setF] = useState({ email: "", telephone: "", mot_de_passe: "", confirm: "", nom: "", prenom: "", categorie: "MEDECIN", specialite: "", numero_ordre: "", structure: "" });
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [cgu, setCgu] = useState(false);
  const set = (k: keyof typeof f) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setF({ ...f, [k]: e.target.value });
  const s = strength(f.mot_de_passe);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setErr(null);
    if (f.mot_de_passe !== f.confirm) return setErr("Les mots de passe ne correspondent pas");
    setBusy(true);
    try {
      const body: any = { role, mot_de_passe: f.mot_de_passe, [mode === "email" ? "email" : "telephone"]: mode === "email" ? f.email : f.telephone };
      if (role === "PROFESSIONNEL")
        body.professionnel = { nom: f.nom, prenom: f.prenom, categorie: f.categorie, specialite: f.specialite, numero_ordre: f.numero_ordre, structure: f.structure || null };
      const r = await api("/auth/register", { method: "POST", body });
      const ident = mode === "email" ? f.email : f.telephone;
      if (r.dev_otp) sessionStorage.setItem("dc_dev_otp", r.dev_otp);
      router.push(`/verification?id=${encodeURIComponent(ident)}`);
    } catch (e) {
      setErr(errMsg(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <div className="grid grid-cols-2 gap-3">
        {([["PATIENT", "Je suis patient", UserRound], ["PROFESSIONNEL", "Je suis soignant", Stethoscope]] as const).map(([r, l, I]) => (
          <button key={r} type="button" onClick={() => setRole(r)} className={cx("rounded-2xl border-2 p-4 text-left transition", role === r ? "border-brand-600 bg-brand-50/60 shadow-glow" : "border-ink-200 bg-white hover:border-ink-300")}>
            <I className={cx("h-6 w-6", role === r ? "text-brand-700" : "text-ink-400")} />
            <p className="mt-2 font-bold text-ink-900">{l}</p>
          </button>
        ))}
      </div>
      {err && <Notice tone="red">{err}</Notice>}
      <Segmented value={mode} onChange={setMode} options={[{ value: "email", label: "E-mail" }, { value: "tel", label: "Téléphone" }]} />
      {mode === "email" ? (
        <Field label="E-mail"><Input type="email" autoComplete="email" value={f.email} onChange={set("email")} required placeholder="vous@exemple.sn" /></Field>
      ) : (
        <Field label="Téléphone" hint="Un code vous sera envoyé par SMS"><Input type="tel" autoComplete="tel" value={f.telephone} onChange={set("telephone")} required placeholder="77 123 45 67" /></Field>
      )}
      {role === "PROFESSIONNEL" && (
        <div className="space-y-4 rounded-2xl border border-ink-200 bg-white/70 p-4">
          <div className="grid grid-cols-2 gap-3">
            <Field label="Prénom"><Input value={f.prenom} onChange={set("prenom")} required /></Field>
            <Field label="Nom"><Input value={f.nom} onChange={set("nom")} required /></Field>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Profession">
              <Select value={f.categorie} onChange={set("categorie")}>
                <option value="MEDECIN">Médecin</option><option value="ENDOCRINOLOGUE">Endocrinologue</option>
                <option value="INFIRMIER">Infirmier·ère</option><option value="DIETETICIEN">Diététicien·ne</option>
              </Select>
            </Field>
            <Field label="N° d'ordre"><Input value={f.numero_ordre} onChange={set("numero_ordre")} required /></Field>
          </div>
          <Field label="Spécialité"><Input value={f.specialite} onChange={set("specialite")} required placeholder="Diabétologie" /></Field>
          <Field label="Structure"><Input value={f.structure} onChange={set("structure")} placeholder="Hôpital, centre de santé…" /></Field>
          <p className="flex gap-2 text-xs text-ink-500"><HeartHandshake className="h-4 w-4 shrink-0 text-brand-600" /> Votre compte sera activé après vérification de votre numéro d'ordre par un administrateur.</p>
        </div>
      )}
      <Field label="Mot de passe" hint="10 caractères minimum, avec lettres et chiffres">
        <Input type="password" autoComplete="new-password" value={f.mot_de_passe} onChange={set("mot_de_passe")} required minLength={10} />
        <div className="mt-2 flex gap-1">
          {[0, 1, 2, 3].map((i) => <span key={i} className={cx("h-1.5 flex-1 rounded-full transition", i < s ? ["bg-rose-500", "bg-amber-500", "bg-brand-400", "bg-brand-600"][s - 1] : "bg-ink-200")} />)}
        </div>
      </Field>
      <Field label="Confirmer le mot de passe"><Input type="password" autoComplete="new-password" value={f.confirm} onChange={set("confirm")} required /></Field>
      <label className="flex items-start gap-3 text-sm text-ink-600">
        <input type="checkbox" checked={cgu} onChange={(e) => setCgu(e.target.checked)} className="mt-0.5 h-4 w-4 accent-brand-700" required />
        <span>J'accepte que mes données de santé soient traitées pour mon suivi, conformément à la loi n° 2008-12. Je peux les exporter ou retirer mes consentements à tout moment.</span>
      </label>
      <Button type="submit" loading={busy} disabled={!cgu} size="lg" className="w-full">Créer mon compte</Button>
    </form>
  );
}

export default function Inscription() {
  return (
    <AuthLayout title="Créer un compte" subtitle="Gratuit, en moins d'une minute." footer={<>Déjà inscrit ? <Link href="/connexion" className="font-semibold text-brand-700 hover:underline">Se connecter</Link></>}>
      <Suspense><Form /></Suspense>
    </AuthLayout>
  );
}
