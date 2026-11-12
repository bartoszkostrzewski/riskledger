import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Link } from "react-router-dom";

import {
  useAssets, usePlans, useRisks, useSampleAssets, useSampleDirectory, useSampleRisks, useSampleThreats,
} from "../../api/hooks";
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
  const { data: assetList } = useAssets();
  // Plany są jeszcze przykładowe i wskazują na przykładowe ryzyka, aktywa i osoby.
  const { data: plans } = usePlans();
  const sampleRisks = byId(useSampleRisks().data);
  const sampleAssets = byId(useSampleAssets().data);
  const sampleThreats = byId(useSampleThreats().data);
  const users = byId(useSampleDirectory().data);

  const risks = allRisks.filter((r) => r.status !== "closed");
  const toAssess = risks.filter((r) => r.status === "identified");
  // Ponad apetytem i bez decyzji właściciela ryzyka – do dopilnowania przez RM.
  const missingTreatment = risks.filter((r) => r.score != null && isAboveAppetite(r.score) && !r.treatment);
  const withoutOwner = risks.filter((r) => r.risk_owner_id == null);
  const overdue = plans.filter((p) => isOverdue(p.due_date, p.status));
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
    const r = sampleRisks.get(riskId);
    return r ? `${sampleAssets.get(r.asset_id)?.name} – ${sampleThreats.get(r.threat_id)?.name}` : `#${riskId}`;
  };

  return (
    <>
      <PageHeader title="Panel Risk Managera" subtitle="Ocena ryzyk, postępowanie z ryzykiem i nadzór nad planami mitygacji" />
      <MockNotice>Plany mitygacji (wykres i „Plany po terminie”) to dane przykładowe. Ryzyka i aktywa pochodzą z rejestru.</MockNotice>

      <StatGrid>
        <StatCard label="Do oceny" value={toAssess.length} hint="Zgłoszone, bez oceny" tone={toAssess.length ? "warning" : "good"} />
        <StatCard label="Ponad apetytem bez strategii" value={missingTreatment.length} hint={`Wynik > ${RISK_APPETITE}`} tone={missingTreatment.length ? "critical" : "good"} />
        <StatCard label="Bez właściciela ryzyka" value={withoutOwner.length} tone={withoutOwner.length ? "warning" : "good"} />
        <StatCard label="Plany po terminie" value={overdue.length} tone={overdue.length ? "warning" : "good"} hint="przykładowe" />
      </StatGrid>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Macierz ryzyka – nieodłączne">
          <RiskHeatmap risks={risks} />
        </Card>

        <Card title="Kolejka: ryzyka do oceny" className="lg:col-span-2"
          action={<Link to="/risks" className="text-xs text-slate-600 hover:underline">Rejestr →</Link>}>
          <Table head={["Aktywo", "Zagrożenie", "Zgłosił", "Podpowiedź skutku"]} empty={toAssess.length === 0}>
            {toAssess.map((r) => (
              <tr key={r.id}>
                <td className={td}><Link to={`/risks/${r.id}`} className="hover:underline">{r.asset_name}</Link></td>
                <td className={td}>{r.threat_name}</td>
                <td className={`${td} text-slate-600`}>{r.reported_by_name ?? "—"}</td>
                <td className={`${td} tabular-nums`}>{r.suggested_impact}</td>
              </tr>
            ))}
          </Table>
        </Card>

        <Card title="Ponad apetytem, właściciel nie wybrał strategii" className="lg:col-span-2">
          <Table head={["Aktywo", "Zagrożenie", "Wynik", "Poziom", "Właściciel ryzyka"]} empty={missingTreatment.length === 0}>
            {missingTreatment.map((r) => (
              <tr key={r.id}>
                <td className={td}><Link to={`/risks/${r.id}`} className="hover:underline">{r.asset_name}</Link></td>
                <td className={td}>{r.threat_name}</td>
                <td className={`${td} font-semibold tabular-nums`}>{r.score}</td>
                <td className={td}>{r.level && <LevelBadge level={r.level} />}</td>
                <td className={td}>{r.risk_owner_name ?? <span className="text-amber-700">brak</span>}</td>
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
