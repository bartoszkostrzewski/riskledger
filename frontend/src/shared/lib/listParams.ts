// Stan listy (filtry, sortowanie, strona) w adresie URL: link do przefiltrowanego widoku można wysłać
// komuś innemu, a „wstecz” w przeglądarce cofa ostatnią zmianę filtra.
import { useCallback } from "react";
import { useSearchParams } from "react-router";

export const PAGE_SIZES = [25, 50, 100] as const;
const DEFAULT_SIZE = 25;

type Value = string | number | boolean | null | undefined;

export interface ListParams<S extends string> {
  /** Wartość filtra z URL ("" gdy brak). */
  get: (name: string) => string;
  /** Zmiana filtrów; wraca na pierwszą stronę. Wartość pusta, false albo domyślna znika z URL. */
  set: (patch: Record<string, Value>, options?: { replace?: boolean }) => void;
  sort: S;
  setSort: (sort: S) => void;
  page: number;
  size: number;
  setPage: (page: number) => void;
  setSize: (size: number) => void;
  /** Parametry dla API: skip i limit wyliczone ze strony. */
  apiQuery: (filters: Record<string, Value>) => string;
}

/** `defaults` to wartości filtrów, których nie zapisujemy w URL (np. status „open” w planach). */
export function useListParams<S extends string>(defaultSort: S, defaults: Record<string, string> = {}): ListParams<S> {
  const [params, setParams] = useSearchParams();

  const update = useCallback((patch: Record<string, Value>, replace = false) => {
    setParams((current) => {
      const next = new URLSearchParams(current);
      for (const [name, value] of Object.entries(patch)) {
        const text = value === null || value === undefined || value === false ? "" : String(value);
        if (text === "" || text === (defaults[name] ?? (name === "sort" ? defaultSort : undefined))) next.delete(name);
        else next.set(name, text);
      }
      return next;
    }, { replace });
  }, [setParams, defaultSort, defaults]);

  const page = Math.max(1, Number(params.get("page")) || 1);
  const sizeParam = Number(params.get("size"));
  const size = (PAGE_SIZES as readonly number[]).includes(sizeParam) ? sizeParam : DEFAULT_SIZE;
  const sort = (params.get("sort") || defaultSort) as S;

  return {
    get: (name) => params.get(name) ?? defaults[name] ?? "",
    set: (patch, options) => update({ ...patch, page: null }, options?.replace),
    sort,
    setSort: (value) => update({ sort: value, page: null }),
    page,
    size,
    setPage: (value) => update({ page: value > 1 ? value : null }),
    setSize: (value) => update({ size: value === DEFAULT_SIZE ? null : value, page: null }),
    apiQuery: (filters) => {
      const query = new URLSearchParams({ sort, skip: String((page - 1) * size), limit: String(size) });
      for (const [name, value] of Object.entries(filters)) {
        if (value !== null && value !== undefined && value !== "" && value !== false) query.set(name, String(value));
      }
      return query.toString();
    },
  };
}
