/**
 * Client HTTP de l'API DiabCare.
 * - Jeton d'accès conservé uniquement en mémoire (jamais dans localStorage → résiste au vol par XSS persistant).
 * - Jeton de rafraîchissement dans un cookie httpOnly posé par l'API : renouvellement transparent sur 401.
 */
export type ApiError = { status: number; code: string; message: string; details?: Record<string, unknown> };

let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;
const listeners = new Set<(t: string | null) => void>();

export function setAccessToken(t: string | null) {
  accessToken = t;
  listeners.forEach((l) => l(t));
}
export function onTokenChange(fn: (t: string | null) => void) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}
export const hasToken = () => !!accessToken;

export async function refreshSession(): Promise<boolean> {
  if (!refreshing) {
    refreshing = fetch("/api/v1/auth/refresh", { method: "POST", credentials: "same-origin" })
      .then(async (r) => {
        if (!r.ok) {
          setAccessToken(null);
          return false;
        }
        const j = await r.json();
        setAccessToken(j.access_token);
        return true;
      })
      .catch(() => false)
      .finally(() => {
        setTimeout(() => (refreshing = null), 0);
      });
  }
  return refreshing;
}

type Opts = Omit<RequestInit, "body"> & { body?: unknown; query?: Record<string, string | number | boolean | undefined | null>; raw?: boolean };

export async function api<T = any>(path: string, opts: Opts = {}, retry = true): Promise<T> {
  const { body, query, raw, headers, ...rest } = opts;
  let url = path.startsWith("/api") ? path : `/api/v1${path}`;
  if (query) {
    const qs = new URLSearchParams();
    Object.entries(query).forEach(([k, v]) => v !== undefined && v !== null && v !== "" && qs.set(k, String(v)));
    const s = qs.toString();
    if (s) url += (url.includes("?") ? "&" : "?") + s;
  }
  const h: Record<string, string> = { Accept: "application/json", ...(headers as Record<string, string>) };
  if (body !== undefined) h["Content-Type"] = "application/json";
  if (accessToken) h.Authorization = `Bearer ${accessToken}`;
  let res: Response;
  try {
    res = await fetch(url, { ...rest, headers: h, credentials: "same-origin", body: body !== undefined ? JSON.stringify(body) : undefined });
  } catch {
    throw { status: 0, code: "OFFLINE", message: "Connexion impossible. Vérifiez votre réseau." } as ApiError;
  }
  if (res.status === 401 && retry && !url.includes("/auth/")) {
    if (await refreshSession()) return api<T>(path, opts, false);
  }
  if (!res.ok) {
    let err: ApiError = { status: res.status, code: "HTTP_" + res.status, message: "Une erreur est survenue" };
    try {
      const j = await res.json();
      if (j?.error) err = { status: res.status, ...j.error };
    } catch {}
    throw err;
  }
  if (raw) return res as unknown as T;
  if (res.status === 204) return undefined as T;
  return res.json();
}

export const errMsg = (e: unknown) => (e as ApiError)?.message || "Une erreur est survenue";

export async function download(path: string, filename: string) {
  const res = await api<Response>(path, { raw: true });
  const blob = await res.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}

/** Envoi multipart (justificatifs). Le navigateur fixe lui-même l'en-tête Content-Type avec la frontière. */
export async function upload<T = any>(path: string, form: FormData, retry = true): Promise<T> {
  const h: Record<string, string> = { Accept: "application/json" };
  if (accessToken) h.Authorization = `Bearer ${accessToken}`;
  const res = await fetch(`/api/v1${path}`, { method: "POST", body: form, headers: h, credentials: "same-origin" });
  if (res.status === 401 && retry && (await refreshSession())) return upload<T>(path, form, false);
  const j = await res.json().catch(() => ({}));
  if (!res.ok) throw { status: res.status, ...(j.error || { code: "HTTP_" + res.status, message: "Envoi impossible" }) } as ApiError;
  return j;
}

/** Ouvre un fichier protégé (ex. justificatif) dans un nouvel onglet sans exposer le jeton dans l'URL. */
export async function openProtected(path: string) {
  const win = window.open("", "_blank");
  const res = await api<Response>(path, { raw: true });
  const url = URL.createObjectURL(await res.blob());
  if (win) win.location.href = url;
  else window.location.href = url;
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}
