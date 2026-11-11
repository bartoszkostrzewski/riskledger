import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Link } from "react-router-dom";

import { useAssets, usePlans, useRisks, useSampleAssets, useSampleDirectory, useSampleThreats } from "../../api/hooks";
import type { PlanStatus } from "../../api/types";
import { RiskHeatmap } from "../../shared/RiskHeatmap";
import { Badge, Card, LevelBadge, MockNotice, PageHeader, StatCard, StatGrid, Table, td } from "../../shared/ui";
import { ASSET_TYPE_LABEL, formatDate, PLAN_STATUS_LABEL } from "../../shared/lib/labels";
import { byId } from "../../shared/lib/lookup";
import { isAboveAppetite, isOverdue, RISK_APPETITE } from "../../shared/lib/risk";

const PLAN_STATUSES: PlanStatus[] = ["planned", "in_progress", "done"];

/** Widok Risk Managera: kolejka pracy (ocena, postępowanie z ryzykiem, nadzór nad planami). */
export default function RiskManagerDashboard() {
  const { data: allRisks } = useRisks();
  const { data: plans } = usePlans();
  // Przykładowe ryzyka wskazują na przykładowe aktywa; aktywa bez właściciela są już prawdziwe.
  const assets = byId(useSampleAssets().data);
  const { data: assetList } = useAssets();
  const threats = byId(useSampleThreats().data);
  const users = byId(useSampleDirectory().data);

  const risks = allRisks.filter((r) => r.status !== "closed");
  const toAssess = risks.filter((r) => r.status === "identified");
  const planned = new Set(plans.map((p) => p.risk_id));
  // Reguła docelowa: ryzyko ponad apetytem wymaga co najmniej jednego planu (chyba że świadomie zaakceptowane).
  const missingPlan = risks.filter((r) => isAboveAppetite(r.score) && !planned.has(r.id) && r.treatment !== "accept");
  const overdue = plans.filter((p) => isOverdue(p.due_date, p.status));
  const accepted = risks.filter((r) => r.status === "accepted");
  // Przypisywanie właścicieli to zadanie RM, więc ten licznik przeniesiono z panelu admina.
  const orphanAssets = assetList.filter((a) => a.owner_id == null);

  // „Po terminie” liczymy z dat, nie ze statusu w bazie, żeby wykres był spójny z tabelą niżej.
  const planChart = [
    ...PLAN_STATUSES.map((s) => ({
      label: PLAN_STATUS_LABEL[s],
      count: plans.filter((p) => p.status === s && !isOverdue(p.due_date, p.status)).length,
    })),
    { label: PLAN_STATUS_LABEL.overdue, count: overdue.length },
  ];

  const riskName = (riskId: number) => {
    const r = allRisks.find((x) => x.id === riskId);
    return r ? `${assets.get(r.asset_id)?.name} – ${threats.get(r.threat_id)?.name}` : `#${riskId}`;
  };

  return (
    <>
      <PageHeader title="Panel Risk Managera" subtitle="Ocena ryzyk, postępowanie z ryzykiem i nadzór nad planami mitygacji" />
      <MockNotice>Ryzyka i plany mitygacji to dane przykładowe. Karta „Aktywa bez właściciela” pokazuje prawdziwą ewidencję.</MockNotice>

      <StatGrid>
        <StatCard label="Do oceny" value={toAssess.length} hint="Status: zidentyfikowane" tone={toAssess.length ? "warning" : "good"} />
        <StatCard label="Ponad apetytem bez planu" value={missingPlan.length} hint={`Wynik > ${RISK_APPETITE}`} tone={missingPlan.length ? "critical" : "good"} />
        <StatCard label="Plany po terminie" value={overdue.length} tone={overdue.length ? "warning" : "good"} />
        <StatCard label="Zaakceptowane ryzyka" value={accepted.length} hint="Do okresowego przeglądu" />
      </StatGrid>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Macierz ryzyka – nieodłączne">
          <RiskHeatmap risks={risks} />
        </Card>

        <Card title="Kolejka: ryzyka do oceny" className="lg:col-span-2">
          <Table head={["Aktywo", "Zagrożenie", "Wstępnie P×S", "Poziom"]} empty={toAssess.length === 0}>
            {toAssess.map((r) => (
              <tr key={r.id}>
                <td className={td}>{assets.get(r.asset_id)?.name}</td>
                <td className={td}>{threats.get(r.threat_id)?.name}</td>
                <td className={`${td} tabular-nums`}>{r.likelihood}×{r.impact} = {r.score}</td>
                <td className={td}><LevelBadge level={r.level} /></td>
              </tr>
            ))}
          </Table>
        </Card>

        <Card title="Ponad apetytem, brak planu mitygacji" className="lg:col-span-2">
          <Table head={["Aktywo", "Zagrożenie", "Wynik", "Poziom"]} empty={missingPlan.length === 0}>
            {missingPlan.map((r) => (
              <tr key={r.id}>
                <td className={td}>{assets.get(r.asset_id)?.name}</td>
                <td className={td}>{threats.get(r.threat_id)?.name}</td>
                <td className={`${td} font-semibold tabular-nums`}>{r.score}</td>
                <td className={td}><LevelBadge level={r.level} /></td>
              </tr>
            ))}
          </Table>
        </Card>

        <Card title="Plany mitygacji wg statusu">
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={planChart} margin={{ top: 16, right: 8, left: -16 }}>
                <CartesianGrid vertical={false} stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: "#334155" }} axisLine={false} tickLine={false} interval={0} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: "#64748b" }} axisLine={false} tickLine={false} />
                <Tooltip cursor={{ fill: "#f1f5f9" }} formatter={(v) => [v, "Plany"]} />
                <Bar dataKey="count" fill="#475569" radius={[4, 4, 0, 0]} barSize={28} label={{ position: "top", fontSize: 12, fill: "#334155" }} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="Plany po terminie" className="lg:col-span-3">
          <Table head={["Plan", "Ryzyko", "Kontrola", "Odpowiedzialny", "Termin", "Status"]} empty={overdue.length === 0}>
            {overdue.map((p) => (
              <tr key={p.id}>
                <td className={td}>{p.title}</td>
                <td className={`${td} text-slate-600`}>{riskName(p.risk_id)}</td>
                <td className={`${td} font-mono text-xs`}>{p.annex_a_control ?? "—"}</td>
                <td className={td}>{p.responsible_id ? users.get(p.responsible_id)?.full_name : "—"}</td>
                <td className={`${td} whitespace-nowrap font-medium text-red-700`}>{formatDate(p.due_date)}</td>
                <td className={td}><Badge>{PLAN_STATUS_LABEL[p.status]}</Badge></td>
              </tr>
            ))}
          </Table>
        </Card>

        <Card title="Aktywa bez właściciela" action={<Link to="/assets" className="text-xs text-slate-600 hover:underline">Ewidencja →</Link>}>
          <ul className="space-y-2 text-sm">
            {orphanAssets.map((a) => (
              <li key={a.id} className="flex justify-between gap-2">
                <span>{a.name}</span>
                <span className="text-slate-500">{ASSET_TYPE_LABEL[a.asset_type]}</span>
              </li>
            ))}
            {orphanAssets.length === 0 && <li className="text-slate-400">Wszystkie aktywa mają właściciela</li>}
          </ul>
        </Card>
      </div>
    </>
  );
}
