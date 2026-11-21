"use client";

import { Download, Lock, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { Badge, Button, Card, Empty, Field, Input, PageHeader, Skeleton } from "@/components/ui";
import { dateTimeFr, label } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { download } from "@/lib/api";

const tone = (a: string) => (a.includes("REFUSE") || a.includes("ECHEC") || a.includes("REUTILISATION") ? "red" : a.includes("SUPPRESSION") || a.includes("ADMIN") ? "orange" : a.includes("LECTURE") || a.includes("EXPORT") ? "blue" : a.includes("CONSENTEMENT") ? "violet" : "gray");

export default function Audit() {
  const [f, setF] = useState({ utilisateur: "", action: "", entite: "", debut: "", fin: "" });
  const [q, setQ] = useState(f);
  const [page, setPage] = useState(1);
  useEffect(() => {
    const a = new URLSearchParams(window.location.search).get("action");
    if (a) { setF((x) => ({ ...x, action: a })); setQ((x) => ({ ...x, action: a })); }
  }, []);
  const clean = Object.fromEntries(Object.entries(q).filter(([, v]) => v)) as Record<string, string>;
  const { data, loading } = useApi<any>("/admin/audit", { ...clean, page });
  const { data: actions } = useApi<string[]>("/admin/audit/actions");
  const exporter = () => download("/admin/audit/export?" + new URLSearchParams(clean).toString(), "audit-diabcare.csv");
  return (
    <>
      <PageHeader eyebrow="ADM-04 · TRA-02" title="Journal d'audit" subtitle={<span className="flex items-center gap-1.5"><Lock className="h-4 w-4" />Ajout seul : aucune ligne ne peut être modifiée ou supprimée (garanti par la base).</span>} />
      <Card className="mb-4 p-4">
        <form onSubmit={(e) => { e.preventDefault(); setQ(f); setPage(1); }} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[1fr_1fr_1fr_.8fr_.8fr_auto] lg:items-end">
          <Field label="Utilisateur"><Input value={f.utilisateur} onChange={(e) => setF({ ...f, utilisateur: e.target.value })} placeholder="e-mail ou id" /></Field>
          <Field label="Action"><Input list="actions" value={f.action} onChange={(e) => setF({ ...f, action: e.target.value })} placeholder="LECTURE, CONNEXION…" /><datalist id="actions">{(actions || []).map((a) => <option key={a} value={a} />)}</datalist></Field>
          <Field label="Entité"><Input value={f.entite} onChange={(e) => setF({ ...f, entite: e.target.value })} placeholder="patient, prescription…" /></Field>
          <Field label="Du"><Input type="date" value={f.debut} onChange={(e) => setF({ ...f, debut: e.target.value })} /></Field>
          <Field label="Au"><Input type="date" value={f.fin} onChange={(e) => setF({ ...f, fin: e.target.value })} /></Field>
          <div className="flex gap-2"><Button type="submit" icon={<Search className="h-4 w-4" />}>Filtrer</Button><Button type="button" variant="secondary" onClick={exporter} icon={<Download className="h-4 w-4" />} title="Exporter en CSV (filtres appliqués)">CSV</Button></div>
        </form>
      </Card>
      <Card className="overflow-x-auto">
        {loading && !data ? <Skeleton className="m-5 h-60" /> : !data?.items?.length ? <Empty title="Aucune entrée" /> : (
          <table className="w-full text-sm">
            <thead><tr className="text-left text-xs font-semibold uppercase tracking-wider text-ink-400"><th className="px-5 py-3">Date</th><th className="px-3">Utilisateur</th><th className="px-3">Action</th><th className="px-3">Entité</th><th className="px-3">Détails</th><th className="px-3">IP</th></tr></thead>
            <tbody>
              {data.items.map((a: any) => (
                <tr key={a.id_audit} className="border-t border-ink-100 align-top hover:bg-ink-50/60">
                  <td className="whitespace-nowrap px-5 py-2.5 text-ink-500">{dateTimeFr(a.cree_le)}</td>
                  <td className="px-3 py-2.5"><p className="max-w-[200px] truncate">{a.email || "—"}</p>{a.role && <p className="text-xs text-ink-400">{label("role", a.role)}</p>}</td>
                  <td className="px-3 py-2.5"><Badge tone={tone(a.action) as any}>{a.action}</Badge></td>
                  <td className="px-3 py-2.5 text-ink-600">{a.entite || "—"}</td>
                  <td className="max-w-[320px] px-3 py-2.5"><code className="line-clamp-2 break-all text-xs text-ink-500">{JSON.stringify(a.details)}</code></td>
                  <td className="px-3 py-2.5 font-mono text-xs text-ink-400">{a.ip || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {data?.total > 50 && <div className="flex items-center justify-between border-t border-ink-100 p-3 text-sm text-ink-500"><span>{data.total} entrées</span><div className="flex gap-2"><Button size="sm" variant="secondary" disabled={page === 1} onClick={() => setPage(page - 1)}>Précédent</Button><Button size="sm" variant="secondary" disabled={page * 50 >= data.total} onClick={() => setPage(page + 1)}>Suivant</Button></div></div>}
      </Card>
    </>
  );
}
