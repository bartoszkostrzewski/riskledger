import { usePlanPage } from "../../api/hooks";
import type { PlanSort } from "../../api/types";
import { PLAN_STATUS_LABEL } from "../../shared/lib/labels";
import { PAGE_SIZES, useListParams } from "../../shared/lib/listParams";
import { Card, inputClass, PageHeader, Pagination, SearchInput } from "../../shared/ui";
import { PlanList } from "./PlanList";

/** Wszystkie plany mitygacji widoczne dla zalogowanej osoby. Nowe zadania dodaje się w szczegółach ryzyka. */
export default function PlansPage() {
  // Domyślnie otwarte zadania według terminu: po terminie są na górze, bez terminu na końcu.
  const list = useListParams<PlanSort>("due_date", { status: "open" });
  const status = list.get("status");
  const plans = usePlanPage(list.apiQuery({
    q: list.get("q"), open_only: status === "open", status: status === "open" || status === "all" ? "" : status,
    overdue: list.get("overdue") === "true" ? "true" : "", mine: list.get("mine") === "true",
  }));

  return (
    <>
      <PageHeader title="Plany mitygacji" subtitle="Zadania postępowania z ryzykiem z kontrolami ISO/IEC 27001:2022 Annex A" />
      <Card title={`Zadania (${plans.data.total})`}>
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <SearchInput placeholder="Zadanie, aktywo, zagrożenie, kontrola" value={list.get("q")}
            onChange={(q) => list.set({ q }, { replace: true })} />
          <label className="text-sm">
            <span className="block text-slate-600">Status</span>
            <select className={inputClass} value={status} onChange={(e) => list.set({ status: e.target.value })}>
              <option value="open">Otwarte</option>
              <option value="all">Wszystkie</option>
              {Object.entries(PLAN_STATUS_LABEL).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
            </select>
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={list.get("overdue") === "true"} onChange={(e) => list.set({ overdue: e.target.checked })} />
            Po terminie
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={list.get("mine") === "true"} onChange={(e) => list.set({ mine: e.target.checked })} />
            Moje zadania
          </label>
        </div>
        {plans.error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">Nie udało się pobrać planów: {plans.error}</p>}
        {plans.loading && plans.data.items.length === 0
          ? <p className="py-6 text-center text-sm text-slate-500">Ładowanie…</p>
          : <PlanList plans={plans.data.items} onChanged={plans.reload} showRisk sort={list.sort} onSort={list.setSort} />}
        <Pagination page={list.page} size={list.size} total={plans.data.total} sizes={PAGE_SIZES}
          onPage={list.setPage} onSize={list.setSize} />
        <p className="mt-3 text-xs text-slate-500">Nowe zadanie dodaje Risk Manager w szczegółach ryzyka.</p>
      </Card>
    </>
  );
}
