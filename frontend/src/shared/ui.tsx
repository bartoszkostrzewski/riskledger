import type { ButtonHTMLAttributes, ReactNode } from "react";

import type { RiskLevel } from "../api/types";
import { LEVEL_LABEL } from "./lib/labels";
import { LEVEL_STYLE } from "./lib/risk";

export function PageHeader({ title, subtitle }: { title: string; subtitle?: string }) {
  return (
    <header className="mb-6">
      <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
      {subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}
    </header>
  );
}

export function Card({
  title, action, children, className = "",
}: { title?: string; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white p-5 shadow-sm ${className}`}>
      {(title || action) && (
        <div className="mb-4 flex items-center justify-between gap-2">
          {title && <h2 className="text-sm font-semibold text-slate-700">{title}</h2>}
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

type Tone = "neutral" | "good" | "warning" | "critical";
const TONE_TEXT: Record<Tone, string> = {
  neutral: "text-slate-900",
  good: "text-emerald-700",
  warning: "text-amber-700",
  critical: "text-red-700",
};

export function StatCard({
  label, value, hint, tone = "neutral",
}: { label: string; value: ReactNode; hint?: string; tone?: Tone }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className={`mt-2 text-3xl font-semibold tabular-nums ${TONE_TEXT[tone]}`}>{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

export function StatGrid({ children }: { children: ReactNode }) {
  return <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-4">{children}</div>;
}

export function LevelBadge({ level }: { level: RiskLevel }) {
  return <Badge className={LEVEL_STYLE[level].badge}>{LEVEL_LABEL[level]}</Badge>;
}

export function Badge({ children, className = "bg-slate-100 text-slate-700 ring-slate-500/20" }: { children: ReactNode; className?: string }) {
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${className}`}>
      {children}
    </span>
  );
}

/** Tabela z poziomym przewijaniem na wąskich ekranach. */
export function Table({ head, children, empty }: { head: string[]; children: ReactNode; empty?: boolean }) {
  return (
    <div className="-mx-5 overflow-x-auto">
      <table className="min-w-full text-sm">
        <thead>
          <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-500">
            {head.map((h) => (
              <th key={h} className="px-5 py-2 font-medium">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {empty ? (
            <tr>
              <td colSpan={head.length} className="px-5 py-6 text-center text-slate-400">Brak pozycji</td>
            </tr>
          ) : children}
        </tbody>
      </table>
    </div>
  );
}

export const td = "px-5 py-2.5 align-middle";

export function MockNotice({ children }: { children?: ReactNode }) {
  return (
    <div className="mb-6 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2 text-sm text-amber-800">
      {children ?? "Dane przykładowe: endpointy dla tych widoków jeszcze nie istnieją."}
    </div>
  );
}

/** Mała etykieta przy karcie, której dane są jeszcze przykładowe. */
export function MockTag() {
  return <Badge className="bg-amber-50 text-amber-700 ring-amber-600/20">przykładowe</Badge>;
}

export const inputClass =
  "block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-200";

export const buttonClass =
  "rounded-md bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-60";

export const smallButtonClass =
  "rounded-md border border-slate-300 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50";

/**
 * Przycisk akcji sterowany polem `can` z API. Niedostępna akcja jest widoczna, ale wyłączona, a podpowiedź
 * mówi dlaczego – użytkownik wie, że funkcja istnieje i do kogo się zwrócić. Zapis i tak sprawdza API.
 */
export function ActionButton({
  allowed, deniedReason, busy = false, className = smallButtonClass, children, ...rest
}: {
  allowed: boolean | undefined;
  deniedReason: string;
  busy?: boolean;
} & Omit<ButtonHTMLAttributes<HTMLButtonElement>, "disabled">) {
  return (
    // {...rest} najpierw: title i disabled ustalone tutaj nie mogą zostać przypadkiem nadpisane.
    <button type="button" {...rest} className={className} disabled={!allowed || busy}
      title={allowed ? rest.title : deniedReason}>
      {children}
    </button>
  );
}

/** Plakietka relacji z obiektem z pola `my_relation` (np. „To Ty”, „Dotyczy Ciebie”). */
export function RelationBadge({ relation }: { relation: string[] | undefined }) {
  const label = relation?.map((r) => RELATION_LABEL[r]).find(Boolean);
  return label ? <Badge className="ml-2 bg-sky-50 text-sky-800 ring-sky-600/20">{label}</Badge> : null;
}

const RELATION_LABEL: Record<string, string> = {
  self: "To Ty",
  subject: "Dotyczy Ciebie",
  asset_owner: "Twoje aktywo",
  risk_owner: "Twoje ryzyko",
};
