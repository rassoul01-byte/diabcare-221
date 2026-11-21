import { cx } from "./ui";

/** Goutte stylisée + battement : identité DiabCare 221 */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 48 48" className={cx("h-9 w-9", className)} aria-hidden>
      <defs>
        <linearGradient id="dc-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#34d3a6" />
          <stop offset="1" stopColor="#04785f" />
        </linearGradient>
      </defs>
      <rect width="48" height="48" rx="14" fill="url(#dc-g)" />
      <path d="M24 9c5.5 7 10 12.2 10 18a10 10 0 0 1-20 0c0-5.8 4.5-11 10-18Z" fill="#fff" opacity=".95" />
      <path d="M16.5 28h4l2-4 3 7 2-3h4" fill="none" stroke="#fe7c11" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Logo({ className, light }: { className?: string; light?: boolean }) {
  return (
    <span className={cx("inline-flex items-center gap-2.5", className)}>
      <LogoMark />
      <span className={cx("font-display text-[19px] font-extrabold tracking-tight", light ? "text-white" : "text-ink-950")}>
        DiabCare<span className="text-sun-500">221</span>
      </span>
    </span>
  );
}
