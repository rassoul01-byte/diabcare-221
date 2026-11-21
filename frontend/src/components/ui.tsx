"use client";

import clsx from "clsx";
import { AlertTriangle, CheckCircle2, Info, Loader2, X, XCircle } from "lucide-react";
import Link from "next/link";
import {
  createContext,
  forwardRef,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ButtonHTMLAttributes,
  type InputHTMLAttributes,
  type ReactNode,
  type SelectHTMLAttributes,
  type TextareaHTMLAttributes,
} from "react";

export const cx = clsx;

/* ------------------------------------------------------------------ Button */
type BtnProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost" | "danger" | "sun" | "white";
  size?: "sm" | "md" | "lg" | "icon";
  loading?: boolean;
  href?: string;
  icon?: ReactNode;
};
const variants = {
  primary: "bg-brand-700 text-white hover:bg-brand-800 shadow-[0_8px_20px_-8px_rgba(4,120,95,.7)] active:translate-y-px",
  sun: "bg-sun-500 text-white hover:bg-sun-600 shadow-[0_8px_20px_-8px_rgba(254,124,17,.8)] active:translate-y-px",
  secondary: "bg-white text-ink-800 border border-ink-200 hover:border-ink-300 hover:bg-ink-50",
  ghost: "text-ink-600 hover:bg-ink-100 hover:text-ink-900",
  danger: "bg-rose-600 text-white hover:bg-rose-700",
  white: "bg-white text-brand-800 hover:bg-brand-50 shadow-soft",
};
const sizes = { sm: "h-9 px-3 text-sm gap-1.5", md: "h-11 px-4 text-[15px] gap-2", lg: "h-13 px-6 py-3.5 text-base gap-2", icon: "h-10 w-10" };

export const Button = forwardRef<HTMLButtonElement, BtnProps>(function Button(
  { variant = "primary", size = "md", loading, className, children, href, icon, disabled, ...p },
  ref,
) {
  const cls = cx(
    "inline-flex select-none items-center justify-center rounded-xl font-semibold transition-all duration-150 disabled:pointer-events-none disabled:opacity-50",
    variants[variant],
    sizes[size],
    className,
  );
  const inner = (
    <>
      {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : icon}
      {children}
    </>
  );
  if (href)
    return (
      <Link href={href} className={cls}>
        {inner}
      </Link>
    );
  return (
    <button ref={ref} className={cls} disabled={disabled || loading} {...p}>
      {inner}
    </button>
  );
});

/* ------------------------------------------------------------------ Card */
export function Card({ className, children, as: As = "div", ...p }: { className?: string; children: ReactNode; as?: any } & Record<string, any>) {
  return (
    <As className={cx("card", className)} {...p}>
      {children}
    </As>
  );
}

export function CardHeader({ title, subtitle, action, icon }: { title: ReactNode; subtitle?: ReactNode; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3 px-5 pt-5">
      <div className="flex min-w-0 items-center gap-3">
        {icon && <div className="grid h-10 w-10 shrink-0 place-items-center rounded-2xl bg-brand-50 text-brand-700">{icon}</div>}
        <div className="min-w-0">
          <h3 className="truncate text-[17px] font-bold text-ink-900">{title}</h3>
          {subtitle && <p className="mt-0.5 text-sm text-ink-500">{subtitle}</p>}
        </div>
      </div>
      {action}
    </div>
  );
}

/* ------------------------------------------------------------------ Form fields */
export function Field({ label, hint, error, children, className }: { label?: ReactNode; hint?: ReactNode; error?: string | null; children: ReactNode; className?: string }) {
  return (
    <label className={cx("block", className)}>
      {label && <span className="label">{label}</span>}
      {children}
      {error ? <span className="mt-1 block text-xs font-medium text-rose-600">{error}</span> : hint && <span className="mt-1 block text-xs text-ink-500">{hint}</span>}
    </label>
  );
}

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input({ className, ...p }, ref) {
  return <input ref={ref} className={cx("input", className)} {...p} />;
});

export function Select({ className, children, ...p }: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select className={cx("input appearance-none bg-[url('data:image/svg+xml;utf8,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%2216%22 height=%2216%22 viewBox=%220 0 24 24%22 fill=%22none%22 stroke=%22%23667591%22 stroke-width=%222%22><path d=%22m6 9 6 6 6-6%22/></svg>')] bg-[right_.75rem_center] bg-no-repeat pr-9", className)} {...p}>
      {children}
    </select>
  );
}

export function Textarea({ className, ...p }: TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={cx("input min-h-[90px] resize-y", className)} {...p} />;
}

export function Toggle({ checked, onChange, label, description, disabled }: { checked: boolean; onChange: (v: boolean) => void; label?: ReactNode; description?: ReactNode; disabled?: boolean }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className="flex w-full items-center justify-between gap-4 rounded-2xl px-1 py-2 text-left disabled:opacity-50"
    >
      <span className="min-w-0">
        {label && <span className="block text-[15px] font-semibold text-ink-800">{label}</span>}
        {description && <span className="block text-sm text-ink-500">{description}</span>}
      </span>
      <span className={cx("relative h-7 w-12 shrink-0 rounded-full transition-colors", checked ? "bg-brand-600" : "bg-ink-200")}>
        <span className={cx("absolute top-1 h-5 w-5 rounded-full bg-white shadow transition-all", checked ? "left-6" : "left-1")} />
      </span>
    </button>
  );
}

/** Choix segmenté (radio visuel) — saisie rapide en un toucher */
export function Segmented<T extends string>({ value, onChange, options, className, size = "md" }: { value: T; onChange: (v: T) => void; options: { value: T; label: ReactNode; icon?: ReactNode }[]; className?: string; size?: "sm" | "md" }) {
  return (
    <div className={cx("scroll-x flex gap-1.5 rounded-2xl bg-ink-100/70 p-1", className)} role="radiogroup">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={value === o.value}
          onClick={() => onChange(o.value)}
          className={cx(
            "flex shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-xl font-semibold transition-all",
            size === "sm" ? "px-3 py-1.5 text-[13px]" : "flex-1 px-3 py-2 text-sm",
            value === o.value ? "bg-white text-brand-800 shadow-soft" : "text-ink-500 hover:text-ink-800",
          )}
        >
          {o.icon}
          {o.label}
        </button>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ Badges */
const tones = {
  green: "bg-brand-50 text-brand-700 ring-1 ring-inset ring-brand-200",
  amber: "bg-amber-50 text-amber-700 ring-1 ring-inset ring-amber-200",
  orange: "bg-sun-50 text-sun-700 ring-1 ring-inset ring-sun-200",
  red: "bg-rose-50 text-rose-700 ring-1 ring-inset ring-rose-200",
  blue: "bg-sky-50 text-sky-700 ring-1 ring-inset ring-sky-200",
  gray: "bg-ink-100 text-ink-600 ring-1 ring-inset ring-ink-200",
  violet: "bg-violet-50 text-violet-700 ring-1 ring-inset ring-violet-200",
};
export type Tone = keyof typeof tones;
export function Badge({ tone = "gray", children, className, dot }: { tone?: Tone; children: ReactNode; className?: string; dot?: boolean }) {
  return (
    <span className={cx("chip", tones[tone], className)}>
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}
export const graviteTone: Record<string, Tone> = { INFO: "blue", MODEREE: "amber", ELEVEE: "orange", CRITIQUE: "red" };
export const niveauTone: Record<string, Tone> = { FAIBLE: "green", MODERE: "amber", ELEVE: "red" };

/* ------------------------------------------------------------------ Misc */
export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cx("h-5 w-5 animate-spin text-brand-600", className)} />;
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx("skeleton", className)} />;
}

export function Empty({ icon, title, text, action }: { icon?: ReactNode; title: string; text?: ReactNode; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-10 text-center">
      {icon && <div className="mb-3 grid h-14 w-14 place-items-center rounded-3xl bg-brand-50 text-brand-600">{icon}</div>}
      <p className="font-display text-[17px] font-bold text-ink-800">{title}</p>
      {text && <p className="mt-1 max-w-sm text-sm text-ink-500">{text}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function Notice({ tone = "blue", title, children, className }: { tone?: "blue" | "amber" | "red" | "green"; title?: ReactNode; children?: ReactNode; className?: string }) {
  const map = {
    blue: ["bg-sky-50 border-sky-200 text-sky-900", <Info key="i" className="h-5 w-5 text-sky-600" />],
    amber: ["bg-amber-50 border-amber-200 text-amber-900", <AlertTriangle key="i" className="h-5 w-5 text-amber-600" />],
    red: ["bg-rose-50 border-rose-200 text-rose-900", <XCircle key="i" className="h-5 w-5 text-rose-600" />],
    green: ["bg-brand-50 border-brand-200 text-brand-900", <CheckCircle2 key="i" className="h-5 w-5 text-brand-600" />],
  } as const;
  return (
    <div className={cx("flex gap-3 rounded-2xl border p-4 text-sm", map[tone][0], className)}>
      <div className="shrink-0">{map[tone][1]}</div>
      <div className="min-w-0">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div className={cx(title && "mt-0.5", "opacity-90")}>{children}</div>}
      </div>
    </div>
  );
}

export function PageHeader({ title, subtitle, action, eyebrow }: { title: ReactNode; subtitle?: ReactNode; action?: ReactNode; eyebrow?: ReactNode }) {
  return (
    <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="animate-fade-up">
        {eyebrow && <p className="mb-1 text-[13px] font-semibold uppercase tracking-wider text-brand-700">{eyebrow}</p>}
        <h1 className="text-[26px] font-extrabold leading-tight text-ink-950 sm:text-[30px]">{title}</h1>
        {subtitle && <p className="mt-1 text-[15px] text-ink-500">{subtitle}</p>}
      </div>
      {action && <div className="flex flex-wrap gap-2">{action}</div>}
    </div>
  );
}

export function Tabs<T extends string>({ value, onChange, tabs }: { value: T; onChange: (v: T) => void; tabs: { value: T; label: ReactNode; count?: number }[] }) {
  return (
    <div className="scroll-x -mx-4 mb-5 flex gap-1 border-b border-ink-200/70 px-4 sm:mx-0 sm:px-0">
      {tabs.map((t) => (
        <button
          key={t.value}
          onClick={() => onChange(t.value)}
          className={cx(
            "relative shrink-0 whitespace-nowrap px-3.5 pb-3 pt-1 text-[15px] font-semibold transition-colors",
            value === t.value ? "text-brand-800" : "text-ink-500 hover:text-ink-800",
          )}
        >
          {t.label}
          {t.count !== undefined && t.count > 0 && <span className="ml-1.5 rounded-full bg-ink-100 px-1.5 text-xs text-ink-600">{t.count}</span>}
          {value === t.value && <span className="absolute inset-x-2 -bottom-px h-[3px] rounded-full bg-brand-600" />}
        </button>
      ))}
    </div>
  );
}

/* ------------------------------------------------------------------ Modal (bottom sheet sur mobile) */
export function Modal({ open, onClose, title, children, footer, wide }: { open: boolean; onClose: () => void; title: ReactNode; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    document.addEventListener("keydown", k);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", k);
      document.body.style.overflow = "";
    };
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-end justify-center sm:items-center sm:p-6" role="dialog" aria-modal="true">
      <div className="absolute inset-0 bg-ink-950/40 backdrop-blur-[2px] animate-[fade-up_.2s_ease_both]" onClick={onClose} />
      <div className={cx("relative flex max-h-[92vh] w-full flex-col rounded-t-4xl bg-white shadow-2xl animate-fade-up sm:rounded-4xl", wide ? "sm:max-w-3xl" : "sm:max-w-lg")}>
        <div className="mx-auto mt-2.5 h-1.5 w-10 rounded-full bg-ink-200 sm:hidden" />
        <div className="flex items-center justify-between gap-3 px-6 pb-2 pt-4 sm:pt-6">
          <h2 className="text-xl font-extrabold text-ink-950">{title}</h2>
          <button onClick={onClose} className="grid h-9 w-9 place-items-center rounded-full text-ink-500 hover:bg-ink-100" aria-label="Fermer">
            <X className="h-5 w-5" />
          </button>
        </div>
        <div className="overflow-y-auto px-6 pb-4 pt-2">{children}</div>
        {footer && <div className="pb-safe flex gap-2 border-t border-ink-100 px-6 pt-4 sm:pb-5">{footer}</div>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ Toasts */
type ToastT = { id: number; tone: "success" | "error" | "info" | "warning"; text: string };
const ToastCtx = createContext<(tone: ToastT["tone"], text: string) => void>(() => {});
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastT[]>([]);
  const push = useCallback((tone: ToastT["tone"], text: string) => {
    const id = Date.now() + Math.random();
    setItems((s) => [...s.slice(-2), { id, tone, text }]);
    setTimeout(() => setItems((s) => s.filter((t) => t.id !== id)), tone === "error" ? 6000 : 4000);
  }, []);
  const icon = { success: <CheckCircle2 className="h-5 w-5 text-brand-400" />, error: <XCircle className="h-5 w-5 text-rose-400" />, info: <Info className="h-5 w-5 text-sky-400" />, warning: <AlertTriangle className="h-5 w-5 text-amber-400" /> };
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="pointer-events-none fixed inset-x-0 bottom-20 z-[60] flex flex-col items-center gap-2 px-4 lg:bottom-6 lg:items-end lg:px-6" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className="pointer-events-auto flex max-w-md items-start gap-3 rounded-2xl bg-ink-950 px-4 py-3 text-[14px] font-medium text-white shadow-2xl animate-fade-up">
            {icon[t.tone]}
            <span>{t.text}</span>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  );
}

/* ------------------------------------------------------------------ Stat */
export function Stat({ label, value, unit, sub, icon, tone = "brand", className }: { label: ReactNode; value: ReactNode; unit?: ReactNode; sub?: ReactNode; icon?: ReactNode; tone?: "brand" | "sun" | "rose" | "sky" | "violet"; className?: string }) {
  const bg = { brand: "bg-brand-50 text-brand-700", sun: "bg-sun-50 text-sun-600", rose: "bg-rose-50 text-rose-600", sky: "bg-sky-50 text-sky-600", violet: "bg-violet-50 text-violet-600" }[tone];
  return (
    <Card className={cx("p-4 sm:p-5", className)}>
      <div className="flex items-center justify-between">
        <p className="text-[13px] font-semibold text-ink-500">{label}</p>
        {icon && <div className={cx("grid h-9 w-9 place-items-center rounded-xl", bg)}>{icon}</div>}
      </div>
      <p className="mt-2 font-display text-[28px] font-extrabold leading-none text-ink-950">
        {value}
        {unit && <span className="ml-1 text-sm font-semibold text-ink-400">{unit}</span>}
      </p>
      {sub && <div className="mt-2 text-[13px] text-ink-500">{sub}</div>}
    </Card>
  );
}

/** Anneau de progression (TIR, observance…) */
export function Ring({ value, size = 120, stroke = 12, color = "#10b98a", track = "#e6f6f0", children }: { value: number; size?: number; stroke?: number; color?: string; track?: string; children?: ReactNode }) {
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const v = Math.max(0, Math.min(100, value || 0));
  return (
    <div className="relative" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} stroke={track} strokeWidth={stroke} fill="none" />
        <circle cx={size / 2} cy={size / 2} r={r} stroke={color} strokeWidth={stroke} fill="none" strokeLinecap="round" strokeDasharray={c} strokeDashoffset={c * (1 - v / 100)} style={{ transition: "stroke-dashoffset 1s cubic-bezier(.2,.8,.2,1)" }} />
      </svg>
      <div className="absolute inset-0 grid place-items-center text-center">{children}</div>
    </div>
  );
}

export function Avatar({ name, className }: { name?: string | null; className?: string }) {
  const ini = (name || "?").split(" ").filter(Boolean).map((s) => s[0]).slice(0, 2).join("").toUpperCase();
  const hues = ["from-brand-400 to-brand-700", "from-sun-300 to-sun-600", "from-sky-400 to-indigo-600", "from-violet-400 to-fuchsia-600", "from-rose-300 to-rose-600"];
  const h = hues[(name || "").split("").reduce((a, c) => a + c.charCodeAt(0), 0) % hues.length];
  return <div className={cx("grid shrink-0 place-items-center rounded-2xl bg-gradient-to-br font-bold text-white", h, className || "h-10 w-10 text-sm")}>{ini}</div>;
}
