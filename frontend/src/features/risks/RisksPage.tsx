import { useState } from "react";
import { Link, useNavigate } from "react-router";

import { useRiskPage } from "../../api/hooks";
import type { RiskSort } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { LEVEL_LABEL, RISK_STATUS_LABEL, TREATMENT_LABEL } from "../../shared/lib/labels";
import { PAGE_SIZES, useListParams } from "../../shared/lib/listParams";
import {
  ActionButton, Badge, buttonClass, Card, inputClass, LevelBadge, PageHeader, Pagination, RelationBadge, SearchInput,
  Table, td,
} from "../../shared/ui";
import { RiskCreateForm } from "./RiskCreateForm";
import { ReviewDate } from "./ReviewDate";

/** Rejestr ryzyk (ISO 27001 6.1.2). Pracownik widzi tylko ryzyka swoich aktywów i te, których jest właścicielem. */
export default function RisksPage() {
  const user = useCurrentUser();
  const navigate = useNavigate();
  const [creating, setCreating] = useState(false);

  // Domyślnie od najwyższego wyniku, a nieocenione (czekają na RM) na początku.
  const list = useListParams<RiskSort>("-score");
  const level = list.get("level");
  // Komórka macierzy z heatmapy (?likelihood=4&impact=5&mode=residual): tylko otwarte ryzyka z tą oceną.
  const cell = list.get("likelihood") && list.get("impact")
    ? { l: Number(list.get("likelihood")), i: Number(list.get("impact")), residual: list.get("mode") === "residual" }
    : null;
  const risks = useRiskPage(list.apiQuery({
    q: list.get("q"), status: list.get("status"), mine: list.get("mine") === "true",
    level: level === "unassessed" ? "" : level, assessed: level === "unassessed" ? "false" : "",
    likelihood: cell?.l, impact: cell?.i, residual: cell?.residual,
    review_due: list.get("review_due") === "true" ? "true" : "",
  }));
  const visible = risks.data.items;

  return (
    <>
      <PageHeader title="Ryzyka" subtitle="Rejestr ryzyk: para aktywo – zagrożenie z oceną prawdopodobieństwa i skutku (1–5)" />

      {creating && (
        <div className="mb-6">
          <Card title={user.abilities?.assess_risks ? "Nowe ryzyko" : "Zgłoszenie ryzyka"}>
            <RiskCreateForm onCancel={() => setCreating(false)} onCreated={(r) => navigate(`/risks/${r.id}`)} />
          </Card>
        </div>
      )}

      <Card
        title={`Rejestr (${risks.data.total})`}
        action={!creating && (
          <ActionButton allowed={user.abilities?.create_risk} className={buttonClass} onClick={() => setCreating(true)}
            deniedReason="Ryzyko zgłasza właściciel aktywa albo rejestruje Risk Manager">
            {user.abilities?.assess_risks ? "Dodaj ryzyko" : "Zgłoś ryzyko"}
          </ActionButton>
        )}
      >
        {cell && (
          <p className="mb-3 flex flex-wrap items-center gap-2 rounded-md bg-sky-50 px-3 py-2 text-sm text-sky-900">
            Komórka macierzy: P = {cell.l}, S = {cell.i} ({cell.residual ? "szczątkowe" : "nieodłączne"}), tylko otwarte ryzyka.
            <button type="button" className="underline"
              onClick={() => list.set({ likelihood: null, impact: null, mode: null })}>
              Pokaż wszystkie
            </button>
          </p>
        )}
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <SearchInput placeholder="Aktywo, zagrożenie lub kod" value={list.get("q")}
            onChange={(q) => list.set({ q }, { replace: true })} />
          <label className="text-sm">
            <span className="block text-slate-600">Poziom</span>
            <select className={inputClass} value={level} onChange={(e) => list.set({ level: e.target.value })}>
              <option value="">Wszystkie</option>
              {Object.entries(LEVEL_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              <option value="unassessed">Nieocenione</option>
            </select>
          </label>
          <label className="text-sm">
            <span className="block text-slate-600">Status</span>
            <select className={inputClass} value={list.get("status")} onChange={(e) => list.set({ status: e.target.value })}>
              <option value="">Wszystkie</option>
              {Object.entries(RISK_STATUS_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={list.get("mine") === "true"} onChange={(e) => list.set({ mine: e.target.checked })} />
            Dotyczące mnie
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={list.get("review_due") === "true"}
              onChange={(e) => list.set({ review_due: e.target.checked })} />
            Do przeglądu
          </label>
        </div>

        {risks.error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">Nie udało się pobrać ryzyk: {risks.error}</p>}

        {risks.loading && visible.length === 0 ? (
          <p className="py-6 text-center text-sm text-slate-500">Ładowanie…</p>
        ) : (
          <Table
            head={[{ label: "Aktywo / zagrożenie", sort: "asset" }, { label: "P × S", sort: "score" }, "Poziom",
              { label: "Szczątkowe", sort: "residual_score" }, "Strategia", { label: "Właściciel ryzyka", sort: "risk_owner" },
              { label: "Przegląd", sort: "next_review" }, { label: "Status", sort: "status" }]}
            empty={visible.length === 0} sort={list.sort} onSort={(s) => list.setSort(s as RiskSort)}>
            {visible.map((r) => (
              <tr key={r.id} className="hover:bg-slate-50">
                <td className={td}>
                  <Link to={`/risks/${r.id}`} className="font-medium text-slate-900 hover:underline">{r.asset_name}</Link>
                  <RelationBadge relation={r.my_relation} />
                  <span className="block text-xs text-slate-500">{r.threat_code ? `${r.threat_code} · ` : ""}{r.threat_name}</span>
                </td>
                <td className={`${td} whitespace-nowrap tabular-nums`}>
                  {r.score != null ? <>{r.likelihood}×{r.impact} = <b>{r.score}</b></> : <span className="text-slate-500">—</span>}
                </td>
                <td className={td}>{r.level ? <LevelBadge level={r.level} /> : <Badge className="bg-sky-50 text-sky-800 ring-sky-600/20">do oceny</Badge>}</td>
                <td className={`${td} tabular-nums`}>{r.residual_score ?? "—"}</td>
                <td className={td}>
                  {r.treatment ? TREATMENT_LABEL[r.treatment]
                    : r.proposed_treatment ? <span className="text-slate-500">propozycja: {TREATMENT_LABEL[r.proposed_treatment]}</span>
                    : <span className="text-slate-500">—</span>}
                </td>
                <td className={td}>{r.risk_owner_name ?? <span className="text-amber-700">brak</span>}</td>
                <td className={`${td} whitespace-nowrap`}><ReviewDate risk={r} /></td>
                <td className={`${td} text-slate-600`}>{RISK_STATUS_LABEL[r.status]}</td>
              </tr>
            ))}
          </Table>
        )}
        <Pagination page={list.page} size={list.size} total={risks.data.total} sizes={PAGE_SIZES}
          onPage={list.setPage} onSize={list.setSize} />
      </Card>
    </>
  );
}
