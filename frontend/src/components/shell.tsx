"use client";

import { Bell, CloudOff, LogOut, Menu, RefreshCw, X, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { useAuth, useRequireRole, type Me } from "@/lib/auth";
import { label, relative } from "@/lib/format";
import { useOnline } from "@/lib/hooks";
import { pending, syncNow } from "@/lib/offline";
import { Logo } from "./logo";
import { Avatar, Badge, Spinner, cx, graviteTone, useToast } from "./ui";

export type NavItem = { href: string; label: string; icon: LucideIcon; mobile?: boolean; exact?: boolean };

function useQueueCount() {
  const [n, setN] = useState(0);
  useEffect(() => {
    const up = () => pending().then((p) => setN(p.length)).catch(() => {});
    up();
    window.addEventListener("diabcare:queue", up);
    return () => window.removeEventListener("diabcare:queue", up);
  }, []);
  return n;
}

function NotificationsPanel({ onClose }: { onClose: () => void }) {
  const [items, setItems] = useState<any[] | null>(null);
  const { reload } = useAuth();
  const router = useRouter();
  useEffect(() => {
    api("/notifications", { query: { taille: 25 } }).then((r) => setItems(r.items)).catch(() => setItems([]));
  }, []);
  async function open(n: any) {
    if (!n.lue) await api(`/notifications/${n.id_notification}`, { method: "PATCH", body: { lue: true } }).catch(() => {});
    reload();
    onClose();
    if (n.lien) router.push(n.lien);
  }
  async function readAll() {
    await api("/notifications/tout-lire", { method: "POST" });
    setItems((s) => s?.map((n) => ({ ...n, lue: true })) ?? null);
    reload();
  }
  return (
    <div className="absolute right-0 top-12 z-50 w-[min(92vw,380px)] overflow-hidden rounded-3xl border border-ink-100 bg-white shadow-2xl animate-fade-up">
      <div className="flex items-center justify-between border-b border-ink-100 px-5 py-4">
        <p className="font-display text-lg font-bold">Notifications</p>
        <button onClick={readAll} className="text-sm font-semibold text-brand-700 hover:underline">Tout marquer lu</button>
      </div>
      <div className="max-h-[60vh] overflow-y-auto">
        {!items ? <div className="grid place-items-center p-8"><Spinner /></div> : items.length === 0 ? (
          <p className="p-8 text-center text-sm text-ink-500">Aucune notification pour le moment.</p>
        ) : items.map((n) => (
          <button key={n.id_notification} onClick={() => open(n)} className={cx("flex w-full gap-3 border-b border-ink-50 px-5 py-3.5 text-left transition hover:bg-ink-50", !n.lue && "bg-brand-50/40")}>
            <span className={cx("mt-1.5 h-2 w-2 shrink-0 rounded-full", n.lue ? "bg-transparent" : "bg-brand-600")} />
            <span className="min-w-0 flex-1">
              <span className="flex items-center gap-2">
                <span className="truncate text-sm font-semibold text-ink-900">{n.titre}</span>
                {n.gravite && <Badge tone={graviteTone[n.gravite]}>{label("gravite", n.gravite)}</Badge>}
              </span>
              {n.contenu && <span className="mt-0.5 line-clamp-2 block text-[13px] text-ink-500">{n.contenu}</span>}
              <span className="mt-1 block text-xs text-ink-400">{relative(n.programmee_le)}</span>
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}

export function AppShell({ role, nav, children, homeLabel }: { role: Me["role"]; nav: NavItem[]; children: ReactNode; homeLabel: string }) {
  const { me, ready } = useRequireRole(role);
  const { logout } = useAuth();
  const path = usePathname();
  const router = useRouter();
  const online = useOnline();
  const queued = useQueueCount();
  const toast = useToast();
  const [notif, setNotif] = useState(false);
  const [drawer, setDrawer] = useState(false);
  useEffect(() => setDrawer(false), [path]);

  useEffect(() => {
    const h = () => toast("success", "Mesures hors-ligne synchronisées ✓");
    window.addEventListener("diabcare:synced", h);
    return () => window.removeEventListener("diabcare:synced", h);
  }, [toast]);

  if (!ready || !me)
    return (
      <div className="grid min-h-screen place-items-center">
        <div className="flex flex-col items-center gap-3"><Logo /><Spinner /></div>
      </div>
    );

  const active = (n: NavItem) => (n.exact ? path === n.href : path === n.href || path.startsWith(n.href + "/"));
  const name = [me.prenom, me.nom].filter(Boolean).join(" ") || me.email || "";
  const mobile = nav.filter((n) => n.mobile).slice(0, 5);

  const side = (
    <nav className="flex flex-1 flex-col gap-1">
      {nav.map((n) => (
        <Link key={n.href} href={n.href} className={cx("group flex items-center gap-3 rounded-2xl px-3.5 py-2.5 text-[15px] font-semibold transition", active(n) ? "bg-brand-700 text-white shadow-[0_10px_24px_-12px_rgba(4,120,95,.9)]" : "text-ink-600 hover:bg-white hover:text-ink-900")}>
          <n.icon className={cx("h-5 w-5", active(n) ? "text-white" : "text-ink-400 group-hover:text-brand-600")} />
          {n.label}
        </Link>
      ))}
    </nav>
  );

  const user = (
    <div className="mt-4 flex items-center gap-3 rounded-2xl bg-white p-3 shadow-soft">
      <Avatar name={name} />
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-bold text-ink-900">{name}</p>
        <p className="truncate text-xs text-ink-500">{me.role === "PROFESSIONNEL" ? label("categorie", me.categorie) : label("role", me.role)}</p>
      </div>
      <button onClick={async () => { await logout(); router.replace("/connexion"); }} className="grid h-9 w-9 place-items-center rounded-xl text-ink-400 hover:bg-rose-50 hover:text-rose-600" title="Se déconnecter" aria-label="Se déconnecter">
        <LogOut className="h-4 w-4" />
      </button>
    </div>
  );

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[272px_1fr]">
      {/* Sidebar desktop */}
      <aside className="sticky top-0 hidden h-screen flex-col border-r border-ink-200/60 bg-[#eef3f1] p-5 lg:flex">
        <Link href={nav[0].href} className="mb-8 px-2"><Logo /></Link>
        <p className="mb-2 px-3 text-[11px] font-bold uppercase tracking-widest text-ink-400">{homeLabel}</p>
        {side}
        {user}
      </aside>

      {/* Drawer mobile */}
      {drawer && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-ink-950/40" onClick={() => setDrawer(false)} />
          <aside className="absolute inset-y-0 left-0 flex w-[82%] max-w-xs flex-col bg-[#eef3f1] p-5 animate-fade-up">
            <div className="mb-6 flex items-center justify-between"><Logo /><button onClick={() => setDrawer(false)} className="grid h-9 w-9 place-items-center rounded-xl hover:bg-white" aria-label="Fermer"><X className="h-5 w-5" /></button></div>
            {side}
            {user}
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-col">
        <header className="sticky top-0 z-40 flex h-16 items-center gap-3 border-b border-ink-200/50 bg-[var(--bg)]/80 px-4 backdrop-blur-xl sm:px-6 lg:px-10">
          <button className="grid h-10 w-10 place-items-center rounded-xl hover:bg-white lg:hidden" onClick={() => setDrawer(true)} aria-label="Menu"><Menu className="h-5 w-5" /></button>
          <Link href={nav[0].href} className="lg:hidden"><Logo /></Link>
          <div className="flex-1" />
          {(!online || queued > 0) && (
            <button onClick={() => syncNow()} className={cx("flex items-center gap-2 rounded-full px-3 py-1.5 text-xs font-semibold", online ? "bg-sky-50 text-sky-700" : "bg-amber-50 text-amber-800")}>
              {online ? <RefreshCw className="h-3.5 w-3.5" /> : <CloudOff className="h-3.5 w-3.5" />}
              <span className="hidden sm:inline">{online ? `${queued} en attente — synchroniser` : `Hors-ligne${queued ? ` · ${queued} en attente` : ""}`}</span>
              <span className="sm:hidden">{queued || ""}</span>
            </button>
          )}
          <div className="relative">
            <button onClick={() => setNotif(!notif)} className="relative grid h-10 w-10 place-items-center rounded-xl text-ink-600 hover:bg-white" aria-label="Notifications">
              <Bell className="h-5 w-5" />
              {me.notifications_non_lues > 0 && <span className="absolute right-1.5 top-1.5 grid h-[18px] min-w-[18px] place-items-center rounded-full bg-sun-500 px-1 text-[10px] font-bold text-white">{me.notifications_non_lues > 9 ? "9+" : me.notifications_non_lues}</span>}
            </button>
            {notif && <><div className="fixed inset-0 z-40" onClick={() => setNotif(false)} /><NotificationsPanel onClose={() => setNotif(false)} /></>}
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 pb-28 pt-6 sm:px-6 lg:px-10 lg:pb-12 lg:pt-8">{children}</main>

        {/* Bottom nav mobile */}
        <nav className="pb-safe fixed inset-x-0 bottom-0 z-40 border-t border-ink-200/60 bg-white/90 px-2 pt-1.5 backdrop-blur-xl lg:hidden">
          <div className="mx-auto flex max-w-md justify-around">
            {mobile.map((n) => (
              <Link key={n.href} href={n.href} className={cx("flex min-w-[60px] flex-col items-center gap-0.5 rounded-2xl px-2 py-1.5 text-[11px] font-semibold", active(n) ? "text-brand-700" : "text-ink-400")}>
                <span className={cx("grid h-8 w-12 place-items-center rounded-full transition", active(n) && "bg-brand-50")}><n.icon className="h-[22px] w-[22px]" /></span>
                {n.label}
              </Link>
            ))}
          </div>
        </nav>
      </div>
    </div>
  );
}
