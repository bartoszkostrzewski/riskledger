import { useMemo, useState } from "react";

import { usePlans } from "../../api/hooks";
import type { PlanStatus } from "../../api/types";
import { PLAN_STATUS_LABEL } from "../../shared/lib/labels";
import { Card, inputClass, PageHeader } from "../../shared/ui";
import { isOpenPlan, PlanList } from "./PlanList";

/** Wszystkie plany mitygacji widoczne dla zalogowanej osoby. Nowe zadania dodaje się w szczegółach ryzyka. */
export default function PlansPage() {
  const plans = usePlans();
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState<PlanStatus | "open" | "">("open");
  const [onlyOverdue, setOnlyOverdue] = useState(false);
  const [onlyMine, setOnlyMine] = useState(false);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return plans.data
      .filter((p) =>
        (!q || [p.title, p.asset_name, p.threat_name, p.annex_a_control ?? ""].some((x) => x.toLowerCase().includes(q)))
        && (!status || (status === "open" ? isOpenPlan(p) : p.status === status))
        && (!onlyOverdue || p.overdue)
        && (!onlyMine || p.my_relation?.includes("assignee")))
      // Najpierw po terminie, potem według terminu (bez terminu na końcu).
      .sort((a, b) => Number(b.overdue) - Number(a.overdue) || (a.due_date ?? "9999").localeCompare(b.due_date ?? "9999"));
  }, [plans.data, query, status, onlyOverdue, onlyMine]);

  return (
    <>
      <PageHeader title="Plany mitygacji" subtitle="Zadania postępowania z ryzykiem z kontrolami ISO/IEC 27001:2022 Annex A" />
      <Card title={`Zadania (${visible.length})`}>
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <label className="min-w-48 flex-1 text-sm">
            <span className="block text-slate-600">Szukaj</span>
            <input className={inputClass} placeholder="Zadanie, aktywo, zagrożenie, kontrola" value={query} onChange={(e) => setQuery(e.target.value)} />
          </label>
          <label className="text-sm">
            <span className="block text-slate-600">Status</span>
            <select className={inputClass} value={status} onChange={(e) => setStatus(e.target.value as PlanStatus | "open" | "")}>
              <option value="open">Otwarte</option>
              <option value="">Wszystkie</option>
              {Object.entries(PLAN_STATUS_LABEL).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
            </select>
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={onlyOverdue} onChange={(e) => setOnlyOverdue(e.target.checked)} />
            Po terminie
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={onlyMine} onChange={(e) => setOnlyMine(e.target.checked)} />
            Moje zadania
          </label>
        </div>
        {plans.error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">Nie udało się pobrać planów: {plans.error}</p>}
        {plans.loading && plans.data.length === 0
          ? <p className="py-6 text-center text-sm text-slate-500">Ładowanie…</p>
          : <PlanList plans={visible} onChanged={plans.reload} showRisk />}
        <p className="mt-3 text-xs text-slate-500">Nowe zadanie dodaje Risk Manager w szczegółach ryzyka.</p>
      </Card>
    </>
  );
}
