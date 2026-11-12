import { Link } from "react-router-dom";

import { useAssets, usePlans, useRisks } from "../../api/hooks";
import type { Risk } from "../../api/types";
import { isOpenPlan, PlanList } from "../plans/PlanList";
import { Badge, Card, LevelBadge, PageHeader, StatCard, StatGrid, Table, td } from "../../shared/ui";
import { ASSET_TYPE_LABEL, CLASSIFICATION_LABEL, RISK_STATUS_LABEL, TREATMENT_LABEL } from "../../shared/lib/labels";

function RiskRows({ risks, showTreatment }: { risks: Risk[]; showTreatment?: boolean }) {
  return (
    <Table head={["Aktywo / zagrożenie", "Wynik", "Poziom", showTreatment ? "Strategia" : "Status"]} empty={risks.length === 0}>
      {risks.map((r) => (
        <tr key={r.id}>
          <td className={td}>
            <Link to={`/risks/${r.id}`} className="hover:underline">{r.asset_name}</Link>
            <span className="block text-xs text-slate-500">{r.threat_name}</span>
          </td>
          <td className={`${td} tabular-nums`}>{r.score ?? "—"}</td>
          <td className={td}>{r.level ? <LevelBadge level={r.level} /> : <span className="text-xs text-slate-500">do oceny</span>}</td>
          <td className={`${td} text-slate-600`}>
            {showTreatment
              ? r.treatment ? TREATMENT_LABEL[r.treatment]
                : r.can?.choose_treatment ? <Badge className="bg-amber-50 text-amber-800 ring-amber-600/20">wybierz strategię</Badge>
                : "—"
              : RISK_STATUS_LABEL[r.status]}
          </td>
        </tr>
      ))}
    </Table>
  );
}

/** Panel pracownika (sekcja „Moje”): własne aktywa, ich ryzyka i ryzyka, za które odpowiada. Relacje podaje API. */
export default function EmployeeDashboard() {
  const assets = useAssets();
  const risks = useRisks();
  const myAssets = assets.data.filter((a) => a.my_relation?.includes("asset_owner"));
  const critical = myAssets.filter((a) => a.criticality === 3);
  const byScore = (a: Risk, b: Risk) => (b.score ?? 0) - (a.score ?? 0);
  const onMyAssets = risks.data.filter((r) => r.my_relation?.includes("asset_owner") && r.status !== "closed").sort(byScore);
  const owned = risks.data.filter((r) => r.my_relation?.includes("risk_owner") && r.status !== "closed").sort(byScore);
  const decisions = owned.filter((r) => r.can?.choose_treatment && !r.treatment);
  const plans = usePlans();
  const myTasks = plans.data.filter((p) => p.my_relation?.includes("assignee") && isOpenPlan(p));
  const overdueTasks = myTasks.filter((p) => p.overdue);

  return (
    <>
      <PageHeader title="Panel pracownika" subtitle="Aktywa, których jesteś właścicielem, ich ryzyka i Twoje zadania" />

      <StatGrid>
        <StatCard label="Moje aktywa" value={myAssets.length} hint={`${critical.length} o krytyczności 3`} />
        <StatCard label="Ryzyka na moich aktywach" value={onMyAssets.length} />
        <StatCard label="Moje ryzyka" value={owned.length} hint="jestem właścicielem ryzyka" />
        <StatCard label="Do decyzji" value={decisions.length} hint="wybór strategii" tone={decisions.length ? "warning" : "good"} />
        <StatCard label="Moje zadania" value={myTasks.length} hint={`${overdueTasks.length} po terminie`} tone={overdueTasks.length ? "critical" : "neutral"} />
      </StatGrid>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Moje aktywa" className="lg:col-span-2"
          action={<Link to="/assets" className="text-xs text-slate-600 hover:underline">Ewidencja i dodawanie →</Link>}>
          {assets.error && <p role="alert" className="mb-3 text-sm text-red-700">Nie udało się pobrać aktywów: {assets.error}</p>}
          <Table head={["Nazwa", "Typ", "Klasyfikacja", "C", "I", "A", "Krytyczność"]} empty={!assets.loading && myAssets.length === 0}>
            {myAssets.map((a) => (
              <tr key={a.id}>
                <td className={td}>
                  {a.name}
                  {a.location && <span className="block text-xs text-slate-500">{a.location}</span>}
                </td>
                <td className={td}>{ASSET_TYPE_LABEL[a.asset_type]}</td>
                <td className={td}><Badge>{CLASSIFICATION_LABEL[a.classification ?? "internal"]}</Badge></td>
                <td className={`${td} tabular-nums`}>{a.confidentiality}</td>
                <td className={`${td} tabular-nums`}>{a.integrity}</td>
                <td className={`${td} tabular-nums`}>{a.availability}</td>
                <td className={`${td} font-semibold tabular-nums`}>{a.criticality}/3</td>
              </tr>
            ))}
          </Table>
        </Card>

        <Card title="Ryzyka na moich aktywach"
          action={<Link to="/risks" className="text-xs text-slate-600 hover:underline">Zgłoś ryzyko →</Link>}>
          {risks.error && <p role="alert" className="mb-3 text-sm text-red-700">Nie udało się pobrać ryzyk: {risks.error}</p>}
          <RiskRows risks={onMyAssets} />
        </Card>
        <Card title="Ryzyka, za które odpowiadam">
          <RiskRows risks={owned} showTreatment />
        </Card>
        <Card title="Moje zadania (plany mitygacji)" className="lg:col-span-2">
          <PlanList plans={myTasks} onChanged={plans.reload} showRisk empty="Nie masz otwartych zadań" />
        </Card>
      </div>
    </>
  );
}
