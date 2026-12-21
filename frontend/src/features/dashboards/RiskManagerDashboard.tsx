import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Link } from "react-router";

import { useAcceptances, useAssets, useDashboardSummary, usePlans, useRisks } from "../../api/hooks";
import type { PlanStatus, Risk } from "../../api/types";
import { AcceptanceList } from "../acceptances/AcceptanceList";
import { PlanList } from "../plans/PlanList";
import { RiskHeatmap } from "../../shared/RiskHeatmap";
import { ReportsCard } from "../../shared/ReportDownloads";
import { FairExposureCard } from "../fair/FairExposureCard";
import { ListTable } from "../../shared/ListView";
import { Card, LevelBadge, PageHeader, StatCard, StatGrid, td } from "../../shared/ui";
import { ASSET_TYPE_LABEL, PLAN_STATUS_LABEL } from "../../shared/lib/labels";

const OPEN_PLAN_STATUSES: PlanStatus[] = ["assigned", "in_progress", "submitted", "rejected"];

const riskText = (r: Risk) => [r.asset_name, r.threat_name, r.reported_by_name, r.risk_owner_name];

/** Widok Risk Managera: kolejka pracy (ocena, postępowanie z ryzykiem, nadzór nad planami). */
export default function RiskManagerDashboard() {
  const { data: allRisks } = useRisks();
  const { data: assetList } = useAssets();
  const plans = usePlans();
  // Akceptacje do przeglądu: ocena wzrosła, nowy apetyt albo minął termin – RM pilnuje ponownej decyzji.
  const acceptances = useAcceptances();
  const acceptancesToReview = acceptances.data.filter((a) => a.status === "review_required" || a.status === "expired");

  const risks = allRisks.filter((r) => r.status !== "closed");
  const toAssess = risks.filter((r) => r.status === "identified");
  // Ponad apetytem i bez decyzji właściciela ryzyka – do dopilnowania przez RM.
  const missingTreatment = risks.filter((r) => r.above_appetite && !r.treatment);
  // Kafelki liczy API; listy i wykres poniżej – z rejestru ryzyk i zadań.
  const summaryApi = useDashboardSummary();
  const summary = summaryApi.data;
  const refresh = () => { plans.reload(); acceptances.reload(); summaryApi.reload(); };
  // Właściciel wybrał redukcję, ale nie ma jeszcze żadnego zadania.
  const planned = new Set(plans.data.map((p) => p.risk_id));
  const mitigateWithoutPlan = risks.filter((r) => r.treatment === "mitigate" && !planned.has(r.id));
  const toReview = plans.data.filter((p) => p.status === "submitted");
  const overdue = plans.data.filter((p) => p.overdue);
  // Przypisywanie właścicieli to zadanie RM, więc ten licznik przeniesiono z panelu admina.
  const orphanAssets = assetList.filter((a) => a.owner_id == null);

  // „Po terminie” to osobny słupek, a pozostałe statusy liczą tylko zadania w terminie.
  const planChart = [
    ...OPEN_PLAN_STATUSES.map((s) => ({
      label: PLAN_STATUS_LABEL[s],
      count: plans.data.filter((p) => p.status === s && !p.overdue).length,
    })),
    { label: "Po terminie", count: overdue.length },
  ];

  return (
    <>
      <PageHeader title="Panel Risk Managera" subtitle="Ocena ryzyk, postępowanie z ryzykiem i nadzór nad planami mitygacji" />
      <div className="mb-6 grid gap-6 lg:grid-cols-2">
        <FairExposureCard />
        <ReportsCard />
      </div>

      <StatGrid wide>
        <StatCard label="Do oceny" value={summary?.risks_unassessed ?? "…"} hint="Zgłoszone, bez oceny" tone={summary?.risks_unassessed ? "warning" : "good"} />
        <StatCard label="Ponad apetytem bez strategii" value={summary?.risks_above_appetite_without_treatment ?? "…"}
          hint={summary ? `Wynik > ${summary.appetite}` : undefined} tone={summary?.risks_above_appetite_without_treatment ? "critical" : "good"} />
        <StatCard label="Zgłoszenia do weryfikacji" value={summary?.plans_submitted ?? "…"} tone={summary?.plans_submitted ? "warning" : "good"} />
        <StatCard label="Zadania po terminie" value={summary?.plans_overdue ?? "…"} tone={summary?.plans_overdue ? "critical" : "good"} />
        <StatCard label="Do przeglądu okresowego"
          value={summary ? <Link to="/risks?review_due=true" className="hover:underline">{summary.risks_review_due}</Link> : "…"}
          hint="Termin ponownej oceny minął" tone={summary?.risks_review_due ? "warning" : "good"} />
      </StatGrid>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Macierz ryzyka – nieodłączne">
          <RiskHeatmap mode="inherent" />
        </Card>

        <Card title="Kolejka: ryzyka do oceny" className="lg:col-span-2"
          action={<Link to="/risks" className="text-xs text-slate-600 hover:underline">Rejestr →</Link>}>
          <ListTable items={toAssess} text={riskText} placeholder="Aktywo, zagrożenie lub osoba" head={["Aktywo", "Zagrożenie", "Zgłosił", "Podpowiedź skutku"]}
              row={(r) => (
              <tr key={r.id}>
                <td className={td}><Link to={`/risks/${r.id}`} className="hover:underline">{r.asset_name}</Link></td>
                <td className={td}>{r.threat_name}</td>
                <td className={`${td} text-slate-600`}>{r.reported_by_name ?? "—"}</td>
                <td className={`${td} tabular-nums`}>{r.suggested_impact}</td>
              </tr>
            )} />
        </Card>

        <Card title={`Akceptacje do przeglądu (${acceptancesToReview.length})`} className="lg:col-span-3">
          <AcceptanceList items={acceptancesToReview} onChanged={refresh} showRisk empty="Wszystkie akceptacje są aktualne" />
        </Card>

        <Card title="Zgłoszenia wykonania do weryfikacji" className="lg:col-span-3"
          action={<Link to="/plans" className="text-xs text-slate-600 hover:underline">Wszystkie plany →</Link>}>
          <PlanList plans={toReview} onChanged={refresh} showRisk empty="Nic nie czeka na weryfikację" />
        </Card>

        <Card title="Ponad apetytem, właściciel nie wybrał strategii" className="lg:col-span-2">
          <ListTable items={missingTreatment} text={riskText} placeholder="Aktywo, zagrożenie lub osoba" head={["Aktywo", "Zagrożenie", "Wynik", "Poziom", "Właściciel ryzyka"]}
              row={(r) => (
              <tr key={r.id}>
                <td className={td}><Link to={`/risks/${r.id}`} className="hover:underline">{r.asset_name}</Link></td>
                <td className={td}>{r.threat_name}</td>
                <td className={`${td} font-semibold tabular-nums`}>{r.score}</td>
                <td className={td}>{r.level && <LevelBadge level={r.level} />}</td>
                <td className={td}>{r.risk_owner_name ?? <span className="text-amber-700">brak</span>}</td>
              </tr>
            )} />
        </Card>

        <Card title="Zadania wg statusu">
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={planChart} margin={{ top: 16, right: 8, left: -16 }}>
                <CartesianGrid vertical={false} stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 10, fill: "#334155" }} axisLine={false} tickLine={false} interval={0} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: "#64748b" }} axisLine={false} tickLine={false} />
                <Tooltip cursor={{ fill: "#f1f5f9" }} formatter={(v) => [v, "Zadania"]} />
                <Bar dataKey="count" fill="#475569" radius={[4, 4, 0, 0]} barSize={24} label={{ position: "top", fontSize: 12, fill: "#334155" }} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Zadania po terminie" className="lg:col-span-3">
          <PlanList plans={overdue} onChanged={refresh} showRisk empty="Brak zadań po terminie" />
        </Card>

        <Card title="Redukcja bez planu" className="lg:col-span-2">
          <ListTable items={mitigateWithoutPlan} text={riskText} placeholder="Aktywo, zagrożenie lub osoba" head={["Aktywo", "Zagrożenie", "Wynik", "Właściciel ryzyka"]}
              row={(r) => (
              <tr key={r.id}>
                <td className={td}><Link to={`/risks/${r.id}`} className="hover:underline">{r.asset_name}</Link></td>
                <td className={td}>{r.threat_name}</td>
                <td className={`${td} tabular-nums`}>{r.score ?? "—"}</td>
                <td className={td}>{r.risk_owner_name ?? "—"}</td>
              </tr>
            )} />
        </Card>

        <Card title="Aktywa bez właściciela" action={<Link to="/assets" className="text-xs text-slate-600 hover:underline">Ewidencja →</Link>}>
          <ul className="space-y-2 text-sm">
            {orphanAssets.map((a) => (
              <li key={a.id} className="flex justify-between gap-2">
                <span>{a.name}</span>
                <span className="text-slate-500">{ASSET_TYPE_LABEL[a.asset_type]}</span>
              </li>
            ))}
            {orphanAssets.length === 0 && <li className="text-slate-500">Wszystkie aktywa mają właściciela</li>}
          </ul>
        </Card>
      </div>
    </>
  );
}
