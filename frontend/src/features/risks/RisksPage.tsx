import { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";

import { useRisks } from "../../api/hooks";
import type { RiskLevel, RiskStatus } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { LEVEL_LABEL, RISK_STATUS_LABEL, TREATMENT_LABEL } from "../../shared/lib/labels";
import { ActionButton, Badge, buttonClass, Card, inputClass, LevelBadge, PageHeader, RelationBadge, Table, td } from "../../shared/ui";
import { RiskCreateForm } from "./RiskCreateForm";

/** Rejestr ryzyk (ISO 27001 6.1.2). Pracownik widzi tylko ryzyka swoich aktywów i te, których jest właścicielem. */
export default function RisksPage() {
  const user = useCurrentUser();
  const navigate = useNavigate();
  const risks = useRisks();
  const [creating, setCreating] = useState(false);

  const [query, setQuery] = useState("");
  const [level, setLevel] = useState<RiskLevel | "unassessed" | "">("");
  const [status, setStatus] = useState<RiskStatus | "">("");
  const [onlyMine, setOnlyMine] = useState(false);
  // Komórka macierzy z heatmapy (?likelihood=4&impact=5&mode=inherent): tylko otwarte ryzyka z tą oceną.
  const [params, setParams] = useSearchParams();
  const cell = params.get("likelihood") && params.get("impact")
    ? { l: Number(params.get("likelihood")), i: Number(params.get("impact")), residual: params.get("mode") === "residual" }
    : null;

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return risks.data
      .filter((r) =>
        (!q || r.asset_name.toLowerCase().includes(q) || r.threat_name.toLowerCase().includes(q))
        && (!level || (level === "unassessed" ? r.level == null : r.level === level))
        && (!status || r.status === status)
        && (!onlyMine || (r.my_relation?.length ?? 0) > 0)
        && (!cell || (r.status !== "closed" && (cell.residual
          ? r.residual_likelihood === cell.l && r.residual_impact === cell.i
          : r.likelihood === cell.l && r.impact === cell.i))))
      // Najpierw nieocenione (czekają na RM), potem od najwyższego wyniku.
      .sort((a, b) => (b.score ?? 100) - (a.score ?? 100) || a.id - b.id);
  }, [risks.data, query, level, status, onlyMine, cell?.l, cell?.i, cell?.residual]);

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
        title={`Rejestr (${visible.length})`}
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
            <button type="button" className="underline" onClick={() => setParams({})}>Pokaż wszystkie</button>
          </p>
        )}
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <label className="min-w-48 flex-1 text-sm">
            <span className="block text-slate-600">Szukaj</span>
            <input className={inputClass} placeholder="Aktywo lub zagrożenie" value={query} onChange={(e) => setQuery(e.target.value)} />
          </label>
          <label className="text-sm">
            <span className="block text-slate-600">Poziom</span>
            <select className={inputClass} value={level} onChange={(e) => setLevel(e.target.value as RiskLevel | "unassessed" | "")}>
              <option value="">Wszystkie</option>
              {Object.entries(LEVEL_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              <option value="unassessed">Nieocenione</option>
            </select>
          </label>
          <label className="text-sm">
            <span className="block text-slate-600">Status</span>
            <select className={inputClass} value={status} onChange={(e) => setStatus(e.target.value as RiskStatus | "")}>
              <option value="">Wszystkie</option>
              {Object.entries(RISK_STATUS_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={onlyMine} onChange={(e) => setOnlyMine(e.target.checked)} />
            Dotyczące mnie
          </label>
        </div>

        {risks.error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">Nie udało się pobrać ryzyk: {risks.error}</p>}

        {risks.loading && risks.data.length === 0 ? (
          <p className="py-6 text-center text-sm text-slate-500">Ładowanie…</p>
        ) : (
          <Table head={["Aktywo / zagrożenie", "P × S", "Poziom", "Szczątkowe", "Strategia", "Właściciel ryzyka", "Status"]}
            empty={visible.length === 0}>
            {visible.map((r) => (
              <tr key={r.id} className="hover:bg-slate-50">
                <td className={td}>
                  <Link to={`/risks/${r.id}`} className="font-medium text-slate-900 hover:underline">{r.asset_name}</Link>
                  <RelationBadge relation={r.my_relation} />
                  <span className="block text-xs text-slate-500">{r.threat_code ? `${r.threat_code} · ` : ""}{r.threat_name}</span>
                </td>
                <td className={`${td} whitespace-nowrap tabular-nums`}>
                  {r.score != null ? <>{r.likelihood}×{r.impact} = <b>{r.score}</b></> : <span className="text-slate-400">—</span>}
                </td>
                <td className={td}>{r.level ? <LevelBadge level={r.level} /> : <Badge className="bg-sky-50 text-sky-800 ring-sky-600/20">do oceny</Badge>}</td>
                <td className={`${td} tabular-nums`}>{r.residual_score ?? "—"}</td>
                <td className={td}>
                  {r.treatment ? TREATMENT_LABEL[r.treatment]
                    : r.proposed_treatment ? <span className="text-slate-500">propozycja: {TREATMENT_LABEL[r.proposed_treatment]}</span>
                    : <span className="text-slate-400">—</span>}
                </td>
                <td className={td}>{r.risk_owner_name ?? <span className="text-amber-700">brak</span>}</td>
                <td className={`${td} text-slate-600`}>{RISK_STATUS_LABEL[r.status]}</td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </>
  );
}
