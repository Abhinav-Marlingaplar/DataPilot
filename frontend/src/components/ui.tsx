import { useRef, type ButtonHTMLAttributes, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { gsap, useGsap } from "../lib/motion";
import type { ColumnType, JobStatus } from "../lib/types";

export const cx = (...c: (string | false | undefined)[]) => c.filter(Boolean).join(" ");

export function Spinner({ className = "size-5" }: { className?: string }) {
  return (
    <svg className={cx("animate-spin", className)} viewBox="0 0 24 24" fill="none" aria-label="Loading">
      <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" className="opacity-20" />
      <path d="M22 12a10 10 0 0 0-10-10" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

/** Skeleton placeholder shown while a page loads (calmer than a spinner). */
export function PageLoader() {
  const block = "skeleton animate-shimmer rounded-2xl";
  return (
    <div className="space-y-6" aria-busy="true" aria-label="Loading">
      <div className={`${block} h-9 w-56`} />
      <div className="grid gap-4 sm:grid-cols-3">
        {[0, 1, 2].map((i) => <div key={i} className={`${block} h-28`} />)}
      </div>
      <div className={`${block} h-64`} />
    </div>
  );
}

/** Wraps a page: elements marked data-enter glide in one after another. */
export function Page({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useGsap(ref, (g) => {
    g.to("[data-enter]", { opacity: 1, y: 0, duration: 0.6, ease: "power3.out", stagger: 0.07, delay: 0.05 });
  });
  return <div ref={ref}>{children}</div>;
}

/** A number that counts up from zero the first time it is shown. */
export function CountUp({ value, className }: { value: number; className?: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  useGsap(ref, () => {
    const o = { n: 0 };
    gsap.to(o, {
      n: value, duration: 1.1, ease: "power2.out", delay: 0.15,
      onUpdate: () => { if (ref.current) ref.current.textContent = Math.round(o.n).toLocaleString(); },
    });
  }, [value]);
  return <span ref={ref} className={className}>{value.toLocaleString()}</span>;
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "danger" | "ghost";
  loading?: boolean;
}

export const buttonStyles = (variant: NonNullable<ButtonProps["variant"]> = "primary") =>
  cx(
    "group inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2.5 text-sm font-medium select-none",
    "transition-all duration-200 ease-out active:scale-[0.97] disabled:pointer-events-none disabled:opacity-50",
    {
      primary: "btn-shine bg-gradient-to-b from-indigo-500 to-indigo-600 text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.22),0_8px_22px_-10px_rgb(79_70_229/0.7)] ring-1 ring-inset ring-indigo-700/30 hover:-translate-y-px hover:from-indigo-500 hover:to-indigo-500 hover:shadow-[inset_0_1px_0_rgb(255_255_255/0.25),0_14px_30px_-12px_rgb(79_70_229/0.75)]",
      secondary: "bg-white/80 text-slate-700 ring-1 ring-inset ring-slate-900/10 shadow-soft backdrop-blur hover:-translate-y-px hover:bg-white hover:ring-slate-900/15 hover:shadow-md",
      danger: "bg-white text-rose-600 ring-1 ring-inset ring-rose-200 hover:bg-rose-50",
      ghost: "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
    }[variant],
  );

export function Button({ variant = "primary", loading, className, children, disabled, ...rest }: ButtonProps) {
  return (
    <button {...rest} disabled={disabled || loading} className={cx(buttonStyles(variant), className)}>
      {loading && <Spinner className="size-4" />}
      {children}
    </button>
  );
}

export function Card({ children, className, hover }: { children: ReactNode; className?: string; hover?: boolean }) {
  return (
    <div
      className={cx(
        "rounded-2xl border border-white/70 bg-white/75 shadow-soft ring-1 ring-slate-900/[0.06] backdrop-blur-xl",
        hover && "transition-all duration-300 hover:-translate-y-0.5 hover:bg-white/90 hover:shadow-lift hover:ring-indigo-500/20",
        className,
      )}
    >
      {children}
    </div>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div data-enter className="mb-8 flex flex-wrap items-end justify-between gap-3">
      <div className="min-w-0">
        <h1 className="truncate bg-gradient-to-br from-slate-900 to-slate-600 bg-clip-text pb-0.5 text-3xl font-semibold tracking-tight text-transparent">{title}</h1>
        {subtitle && <p className="mt-1.5 text-[15px] text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex gap-2">{actions}</div>}
    </div>
  );
}

export function StatCard({ label, value, hint, icon }: { label: string; value: ReactNode; hint?: string; icon?: string }) {
  return (
    <div data-enter className="h-full">
      <Card hover className="group h-full p-5">
        <div className="flex items-start justify-between">
          <p className="text-sm font-medium text-slate-500">{label}</p>
          {icon && (
            <span className="flex size-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500/10 to-violet-500/10 text-indigo-600 ring-1 ring-inset ring-indigo-500/15 transition-transform duration-300 group-hover:scale-110 group-hover:-rotate-3">
              <svg className="size-[18px]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={icon} /></svg>
            </span>
          )}
        </div>
        <p className="mt-2 text-3xl font-semibold tracking-tight text-slate-900 tabular-nums">{value}</p>
        {hint && <p className="mt-1 text-xs text-slate-400">{hint}</p>}
      </Card>
    </div>
  );
}

export function ErrorBanner({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <div role="alert" className="animate-page rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
      {message}
    </div>
  );
}

export function EmptyState({ title, text, action }: { title: string; text: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center">
      <div className="animate-float mb-4 flex size-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-500">
        <svg className="size-6" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <path d="M4 19V5m0 14h16M8 15v-4m4 4V8m4 7v-2" />
        </svg>
      </div>
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      <p className="mt-1 max-w-sm text-sm text-slate-500">{text}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

const TYPE_STYLES: Record<ColumnType, string> = {
  numeric: "bg-sky-50 text-sky-700 ring-sky-600/15",
  categorical: "bg-violet-50 text-violet-700 ring-violet-600/15",
  boolean: "bg-emerald-50 text-emerald-700 ring-emerald-600/15",
  datetime: "bg-amber-50 text-amber-700 ring-amber-600/15",
  text: "bg-slate-100 text-slate-600 ring-slate-500/15",
};

const pill = "inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset";

export const TypeBadge = ({ type }: { type: ColumnType }) => <span className={cx(pill, TYPE_STYLES[type])}>{type}</span>;

const STATUS_STYLES: Record<JobStatus, string> = {
  QUEUED: "bg-slate-100 text-slate-600 ring-slate-500/15",
  PROCESSING: "bg-sky-50 text-sky-700 ring-sky-600/15",
  COMPLETED: "bg-emerald-50 text-emerald-700 ring-emerald-600/15",
  FAILED: "bg-rose-50 text-rose-700 ring-rose-600/15",
};

export const StatusBadge = ({ status }: { status: JobStatus }) => (
  <span className={cx(pill, STATUS_STYLES[status])}>{status.toLowerCase()}</span>
);

/** The DataPilot logo (icon + wordmark). `height` sets its size, e.g. "h-8". */
export function Logo({ className = "", to = "/", height = "h-8" }: { className?: string; to?: string; height?: string }) {
  return (
    <Link to={to} aria-label="DataPilot home" className={cx("group inline-flex items-center", className)}>
      <img src="/datapilot-horizontal.svg" alt="DataPilot" className={cx("w-auto transition-transform duration-300 group-hover:scale-[1.03]", height)} />
    </Link>
  );
}
