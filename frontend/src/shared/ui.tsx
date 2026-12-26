import { useEffect, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from "react";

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

export function StatGrid({ children, wide = false }: { children: ReactNode; wide?: boolean }) {
  return <div className={`mb-6 grid grid-cols-2 gap-4 ${wide ? "lg:grid-cols-5" : "lg:grid-cols-4"}`}>{children}</div>;
}

export function LevelBadge({ level }: { level: RiskLevel }) {
  return <Badge className={LEVEL_STYLE[level].badge}>{LEVEL_LABEL[level]}</Badge>;
}

/** Komunikat błędu; role="alert", więc czytnik ekranu odczytuje go od razu. */
export function ErrorAlert({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <p role="alert" className={`rounded-md bg-red-50 px-3 py-2 text-sm text-red-800 ${className}`.trim()}>{children}</p>;
}

/** Błąd operacji albo nic. */
export function ErrorNote({ error }: { error: string | null }) {
  return error ? <ErrorAlert>{error}</ErrorAlert> : null;
}

export function Badge({ children, className = "bg-slate-100 text-slate-700 ring-slate-500/20" }: { children: ReactNode; className?: string }) {
  return (
    <span className={`inline-flex items-center whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${className}`}>
      {children}
    </span>
  );
}

/** Kolumna tabeli; `sort` to klucz sortowania w API (np. "score"), kliknięcie odwraca kierunek. */
export type Column = string | { label: string; sort?: string };

/** Tabela z poziomym przewijaniem na wąskich ekranach. Z `onSort` nagłówki z kluczem `sort` są przyciskami. */
export function Table({ head, children, empty, sort, onSort }: {
  head: Column[];
  children: ReactNode;
  empty?: boolean;
  sort?: string;
  onSort?: (sort: string) => void;
}) {
  return (
    <div className="-mx-5 overflow-x-auto">
      <table className="min-w-full text-sm">
        <thead>
          <tr className="border-b border-slate-200 text-left text-xs uppercase tracking-wide text-slate-500">
            {head.map((column) => {
              const { label, sort: key } = typeof column === "string" ? { label: column, sort: undefined } : column;
              if (!key || !onSort) return <th key={label} className="px-5 py-2 font-medium">{label}</th>;
              const direction = sort === key ? "ascending" : sort === `-${key}` ? "descending" : "none";
              return (
                <th key={label} className="px-5 py-2 font-medium" aria-sort={direction}>
                  <button type="button" className="inline-flex items-center gap-1 uppercase tracking-wide hover:text-slate-900"
                    onClick={() => onSort(direction === "ascending" ? `-${key}` : key)}
                    title={direction === "ascending" ? "Sortuj malejąco" : "Sortuj rosnąco"}>
                    {label}
                    <span aria-hidden className={direction === "none" ? "text-slate-400" : "text-slate-700"}>
                      {direction === "descending" ? "▼" : direction === "ascending" ? "▲" : "↕"}
                    </span>
                  </button>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {empty ? (
            <tr>
              <td colSpan={head.length} className="px-5 py-6 text-center text-slate-500">Brak pozycji</td>
            </tr>
          ) : children}
        </tbody>
      </table>
    </div>
  );
}

/** Stronicowanie pod tabelą: zakres pozycji, wielkość strony, poprzednia i następna. */
export function Pagination({ page, size, total, sizes, onPage, onSize }: {
  page: number;
  size: number;
  total: number;
  sizes: readonly number[];
  onPage: (page: number) => void;
  onSize: (size: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / size));
  // Po zawężeniu filtra albo archiwizacji strona może wyjść poza zakres – wracamy na ostatnią.
  useEffect(() => {
    if (total > 0 && page > pages) onPage(pages);
  }, [total, page, pages, onPage]);

  const from = total === 0 ? 0 : (page - 1) * size + 1;
  const to = Math.min(total, page * size);
  return (
    <nav aria-label="Strony" className="mt-3 flex flex-wrap items-center justify-between gap-3 text-sm text-slate-600">
      <span>{total === 0 ? "Brak pozycji" : `Pozycje ${from}–${to} z ${total}`}</span>
      <div className="flex items-center gap-2">
        <label className="flex items-center gap-1.5">
          Na stronie
          <select className="rounded-md border border-slate-300 bg-white px-2 py-1 text-sm" value={size}
            onChange={(e) => onSize(Number(e.target.value))}>
            {sizes.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </label>
        <button type="button" className={smallButtonClass} disabled={page <= 1} onClick={() => onPage(page - 1)}>
          ← Poprzednia
        </button>
        <span className="tabular-nums">{Math.min(page, pages)} / {pages}</span>
        <button type="button" className={smallButtonClass} disabled={page >= pages} onClick={() => onPage(page + 1)}>
          Następna →
        </button>
      </div>
    </nav>
  );
}

/**
 * Pole wyszukiwania z opóźnieniem: do URL (i do API) trafia tekst dopiero po przerwie w pisaniu,
 * a nie każdy znak. Zmiana z zewnątrz (np. „wstecz” w przeglądarce) aktualizuje pole.
 */
export function SearchInput({ value, onChange, placeholder, label = "Szukaj" }: {
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
  label?: string;
}) {
  const [text, setText] = useState(value);
  // Wartość z zewnątrz (np. „wstecz” w przeglądarce) nadpisuje pole – korekta stanu w trakcie renderu,
  // wzorzec z dokumentacji Reacta zamiast efektu, który wywołałby dodatkowy render.
  const [synced, setSynced] = useState(value);
  if (value !== synced) {
    setSynced(value);
    setText(value);
  }
  const changed = useRef(onChange);
  useEffect(() => {
    changed.current = onChange;
  });
  useEffect(() => {
    if (text === value) return;
    const timer = setTimeout(() => changed.current(text), 300);
    return () => clearTimeout(timer);
  }, [text, value]);

  return (
    <label className="min-w-48 flex-1 text-sm">
      <span className="block text-slate-600">{label}</span>
      <input type="search" className={inputClass} placeholder={placeholder} value={text} onChange={(e) => setText(e.target.value)} />
    </label>
  );
}

export const td = "px-5 py-2.5 align-middle";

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

/**
 * Rozwijanie szczegółów wiersza tabeli. Przycisk, a nie kliknięcie w `<tr>`: do wiersza nie da się
 * przejść klawiaturą, a `aria-expanded` mówi czytnikowi ekranu, czy szczegóły są widoczne.
 */
export function ExpandButton({ expanded, onToggle, children, className = "" }: {
  expanded: boolean;
  onToggle: () => void;
  children: ReactNode;
  className?: string;
}) {
  return (
    <button type="button" aria-expanded={expanded} onClick={onToggle}
      className={`inline-flex items-baseline gap-1 rounded text-left hover:underline ${className}`}>
      <span aria-hidden className="text-slate-500">{expanded ? "▾" : "▸"}</span>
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
  assignee: "Twoje zadanie",
  action_owner: "Odpowiadasz",
  delegate: "Zastępstwo",
};
