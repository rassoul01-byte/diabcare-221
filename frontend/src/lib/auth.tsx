"use client";

import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, refreshSession, setAccessToken } from "./api";

export type Me = {
  id: string;
  role: "PATIENT" | "PROFESSIONNEL" | "ADMIN";
  email: string | null;
  telephone: string | null;
  telephone_verifie?: boolean;
  telephone_en_attente?: string | null;
  nom?: string | null;
  prenom?: string | null;
  profil_complet?: boolean;
  categorie?: string;
  valide?: boolean;
  peut_prescrire?: boolean;
  notifications_non_lues: number;
};

type Ctx = {
  me: Me | null;
  loading: boolean;
  reload: () => Promise<Me | null>;
  login: (tokens: { access_token: string }) => Promise<Me | null>;
  logout: () => Promise<void>;
};

const AuthCtx = createContext<Ctx>(null as unknown as Ctx);

export const homeFor = (m: Me | null) =>
  !m ? "/connexion" : m.role === "ADMIN" ? "/admin" : m.role === "PROFESSIONNEL" ? "/pro" : m.profil_complet ? "/patient" : "/patient/profil?bienvenue=1";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);

  const reload = useCallback(async () => {
    try {
      const m = await api<Me>("/auth/me");
      setMe(m);
      return m;
    } catch {
      setMe(null);
      return null;
    }
  }, []);

  useEffect(() => {
    (async () => {
      if (await refreshSession()) await reload();
      setLoading(false);
    })();
  }, [reload]);

  // compteur de notifications : rafraîchi après chaque action et toutes les 60 s
  useEffect(() => {
    if (!me) return;
    const h = () => reload();
    window.addEventListener("diabcare:refresh", h);
    const id = setInterval(h, 60_000);
    return () => {
      window.removeEventListener("diabcare:refresh", h);
      clearInterval(id);
    };
  }, [me?.id, reload]); // eslint-disable-line react-hooks/exhaustive-deps

  const login = useCallback(
    async (t: { access_token: string }) => {
      setAccessToken(t.access_token);
      return reload();
    },
    [reload],
  );

  const logout = useCallback(async () => {
    try {
      await api("/auth/logout", { method: "POST", body: {} });
    } catch {}
    setAccessToken(null);
    setMe(null);
  }, []);

  return <AuthCtx.Provider value={{ me, loading, reload, login, logout }}>{children}</AuthCtx.Provider>;
}

export const useAuth = () => useContext(AuthCtx);

/** Protège une zone par rôle et redirige si nécessaire. */
export function useRequireRole(role: Me["role"]) {
  const { me, loading } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (loading) return;
    if (!me) router.replace("/connexion");
    else if (me.role !== role) router.replace(homeFor(me));
  }, [me, loading, role, router]);
  return { me, ready: !loading && me?.role === role };
}
