import fr from "@/i18n/fr.json";

export const t = fr;
const TZ = "Africa/Dakar";

export const num = (v: unknown, d = 2) =>
  v === null || v === undefined || v === "" ? "—" : Number(v).toLocaleString("fr-FR", { maximumFractionDigits: d, minimumFractionDigits: 0 });

export const pct = (v: unknown, d = 0) => (v === null || v === undefined ? "—" : `${num(Number(v), d)} %`);

export const dateFr = (v: string | Date | null | undefined, opts: Intl.DateTimeFormatOptions = { day: "2-digit", month: "short", year: "numeric" }) =>
  v ? new Date(v).toLocaleDateString("fr-FR", { timeZone: TZ, ...opts }) : "—";

export const timeFr = (v: string | Date | null | undefined) =>
  v ? new Date(v).toLocaleTimeString("fr-FR", { timeZone: TZ, hour: "2-digit", minute: "2-digit" }) : "—";

export const dateTimeFr = (v: string | Date | null | undefined) =>
  v ? `${dateFr(v, { day: "2-digit", month: "short" })} · ${timeFr(v)}` : "—";

export function relative(v: string | Date | null | undefined) {
  if (!v) return "—";
  const s = (Date.now() - new Date(v).getTime()) / 1000;
  const fut = s < 0;
  const a = Math.abs(s);
  const f = (n: number, u: string) => (fut ? `dans ${n} ${u}` : `il y a ${n} ${u}`);
  if (a < 60) return fut ? "dans un instant" : "à l'instant";
  if (a < 3600) return f(Math.round(a / 60), "min");
  if (a < 86400) return f(Math.round(a / 3600), "h");
  if (a < 86400 * 30) return f(Math.round(a / 86400), "j");
  return dateFr(v);
}

/** Valeur locale pour <input type="datetime-local"> */
export function localInput(d = new Date()) {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}
export const toIso = (local: string) => new Date(local).toISOString();
export const today = () => new Date().toISOString().slice(0, 10);

export const label = (group: keyof typeof fr.enums, key: string | null | undefined) =>
  key ? ((fr.enums[group] as Record<string, string>)[key] ?? key) : "—";

export type Zone = "bas" | "cible" | "haut" | "critique";
export function glyZone(v: number, min = 0.7, max = 1.8): Zone {
  if (v < 0.54 || v > 2.5) return "critique";
  if (v < min) return "bas";
  if (v > max) return "haut";
  return "cible";
}
export const zoneColor: Record<Zone, string> = { bas: "#f59e0b", cible: "#10b98a", haut: "#fe7c11", critique: "#e11d48" };

export function greeting() {
  const h = Number(new Date().toLocaleString("fr-FR", { timeZone: TZ, hour: "2-digit", hour12: false }));
  return h < 12 ? "Bonjour" : h < 18 ? "Bon après-midi" : "Bonsoir";
}
