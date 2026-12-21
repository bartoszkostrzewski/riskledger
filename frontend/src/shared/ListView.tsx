// Długie listy bez stronicowania po stronie API: pokazujemy kilka pozycji, resztę po „Pokaż więcej”,
// a przy dłuższej liście – pole wyszukiwania (po danych już pobranych, bez dodatkowych zapytań).
import { useState, type ReactNode } from "react";

import { SearchInput, smallButtonClass, Table, type Column } from "./ui";

export const LIST_PAGE = 10;
export const LIST_STEP = 20;

type Text = string | number | null | undefined;

export interface ListViewState<T> {
  query: string;
  setQuery: (query: string) => void;
  /** Pozycje pasujące do wyszukiwania. */
  filtered: T[];
  /** Pozycje do wyświetlenia (pasujące, przycięte do rozwiniętej liczby). */
  visible: T[];
  shown: number;
  total: number;
  page: number;
  more: () => void;
  collapse: () => void;
}

const normalize = (text: string) => text.toLocaleLowerCase("pl").trim();

export function useListView<T>(items: readonly T[], text: (item: T) => Text[], page = LIST_PAGE): ListViewState<T> {
  const [query, setQueryState] = useState("");
  const [shown, setShown] = useState(page);
  const needle = normalize(query);
  const filtered = needle
    ? items.filter((item) => text(item).some((field) => field != null && normalize(String(field)).includes(needle)))
    : [...items];
  return {
    query,
    setQuery: (value) => { setQueryState(value); setShown(page); },
    filtered,
    visible: filtered.slice(0, shown),
    shown,
    total: items.length,
    page,
    more: () => setShown((n) => n + LIST_STEP),
    collapse: () => setShown(page),
  };
}

/** Wyszukiwarka nad listą (gdy dłuższa niż strona) i „Pokaż więcej / Zwiń” pod nią. */
export function ListView<T>({ view, placeholder, children, onCollapse }: {
  view: ListViewState<T>;
  placeholder: string;
  children: ReactNode;
  onCollapse?: () => void;
}) {
  const searchable = view.total > view.page || view.query !== "";
  const count = view.filtered.length;
  return (
    <>
      {searchable && (
        <div className="mb-3">
          <SearchInput placeholder={placeholder} value={view.query} onChange={view.setQuery} />
        </div>
      )}
      {children}
      {(count > view.page || view.query) && (
        <div className="mt-3 flex flex-wrap items-center gap-3 text-sm text-slate-600">
          <span>
            Pokazano {Math.min(view.shown, count)} z {count}
            {view.query && ` pasujących (wszystkich: ${view.total})`}
          </span>
          {view.shown < count && (
            <button type="button" className={smallButtonClass} onClick={view.more}>Pokaż więcej</button>
          )}
          {view.shown > view.page && (
            <button type="button" className={smallButtonClass} onClick={() => { view.collapse(); onCollapse?.(); }}>Zwiń</button>
          )}
        </div>
      )}
    </>
  );
}

/** Tabela z wyszukiwaniem i zwijaniem – do list w panelach. `row` zwraca cały wiersz (`<tr key=…>`). */
export function ListTable<T>({ items, text, placeholder, head, row, loading = false }: {
  items: readonly T[];
  text: (item: T) => Text[];
  placeholder: string;
  head: Column[];
  row: (item: T) => ReactNode;
  loading?: boolean;
}) {
  const view = useListView(items, text);
  return (
    <ListView view={view} placeholder={placeholder}>
      <Table head={head} empty={!loading && view.visible.length === 0}>{view.visible.map(row)}</Table>
    </ListView>
  );
}
