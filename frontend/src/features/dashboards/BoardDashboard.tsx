import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Link } from "react-router-dom";

import { useAcceptances, usePlans, useRisks, useRiskSettingsVersions, useRoleRequests } from "../../api/hooks";
import { AcceptanceList } from "../acceptances/AcceptanceList";
import { RoleRequestTable } from "../role-requests/RoleRequestTable";
import { RiskHeatmap } from "../../shared/RiskHeatmap";
import { Card, LevelBadge, PageHeader, StatCard, StatGrid, Table, td } from "../../shared/ui";
import { LEVEL_LABEL, TREATMENT_LABEL } from "../../shared/lib/labels";
import { LEVELS, LEVEL_STYLE } from "../../shared/lib/risk";
import { useRiskSettings } from "../../shared/RiskSettingsContext";

/** Widok zarządu: obraz ryzyka (odczyt) i decyzje zarządu: apetyt na ryzyko i wnioski o role uprzywilejowane. */
export default function BoardDashboard() {
  const requests = useRoleRequests();
  const pendingRequests = requests.data.filter((r) => r.status === "pending");
  const pendingAcceptances = useAcceptances("status=pending");
  const { data: allRisks } = useRisks();
  const { data: plans } = usePlans();

  const risks = allRisks.filter((r) => r.status !== "closed");
  const assessed = risks.filter((r) => r.score != null);
  const aboveAppetite = assessed.filter((r) => r.above_appetite);
  const { settings } = useRiskSettings();
  const pendingSettings = useRiskSettingsVersions().data.find((v) => v.status === "pending");
  const highOrCritical = risks.filter((r) => r.level === "high" || r.level === "critical");
  const overdue = plans.filter((p) => p.overdue);
  // Anulowane zadania nie wchodzą do postępu – nie będą realizowane.
  const counted = plans.filter((p) => p.status !== "cancelled");
  const done = counted.filter((p) => p.status === "verified").length;
  const progress = counted.length ? Math.round((done / counted.length) * 100) : 0;

  const byLevel = LEVELS.map((lvl) => ({ level: lvl, label: LEVEL_LABEL[lvl], count: risks.filter((r) => r.level === lvl).length }));
  const top = [...assessed].sort((a, b) => (b.score ?? 0) - (a.score ?? 0)).slice(0, 5);

  return (
    <>
      <PageHeader title="Panel zarządu" subtitle="Profil ryzyka organizacji i decyzje zarządu" />

      {pendingSettings && (
        <div className="mb-6 rounded-lg border border-violet-200 bg-violet-50 px-4 py-3 text-sm text-violet-900">
          Risk Manager wnioskuje o zmianę apetytu na ryzyko (apetyt {settings?.appetite} → <b>{pendingSettings.appetite}</b>,
          progi {pendingSettings.low_max} / {pendingSettings.medium_max} / {pendingSettings.high_max}).{" "}
          <Link to="/risk-settings" className="font-medium underline">Rozpatrz wniosek →</Link>
        </div>
      )}

      <div className="mb-6">
        <Card title={`Akceptacja ryzyka ponad apetytem – do decyzji (${pendingAcceptances.data.length})`}>
          <AcceptanceList items={pendingAcceptances.data} onChanged={pendingAcceptances.reload} showRisk
            empty="Brak wniosków o akceptację ryzyka" />
        </Card>
      </div>

      <div className="mb-6">
        <Card title={`Wnioski o role do decyzji (${pendingRequests.length})`}>
          {requests.error
            ? <p className="text-sm text-red-700">Nie udało się pobrać wniosków: {requests.error}</p>
            : <RoleRequestTable requests={pendingRequests} decide onChanged={requests.reload} />}
        </Card>
      </div>

      <StatGrid>
        <StatCard label="Otwarte ryzyka" value={risks.length} hint={`${risks.length - assessed.length} czeka na ocenę`} />
        <StatCard label="Wysokie i krytyczne" value={highOrCritical.length} tone={highOrCritical.length ? "critical" : "good"} />
        <StatCard label="Ponad apetytem" value={aboveAppetite.length} tone={aboveAppetite.length ? "warning" : "good"} hint={settings ? `Wynik P×S > ${settings.appetite} (wersja ${settings.version})` : undefined} />
        <StatCard label="Realizacja planów" value={`${progress}%`} hint={`${done}/${counted.length} zweryfikowanych, ${overdue.length} po terminie`} tone={overdue.length ? "warning" : "neutral"} />
      </StatGrid>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Macierz ryzyka – nieodłączne">
          <RiskHeatmap risks={risks} mode="inherent" />
        </Card>
        <Card title="Macierz ryzyka – szczątkowe">
          <RiskHeatmap risks={risks} mode="residual" />
        </Card>
        <Card title="Ryzyka wg poziomu">
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={byLevel} margin={{ top: 8, right: 8, left: -16 }}>
                <CartesianGrid vertical={false} stroke="#e2e8f0" />
                <XAxis dataKey="label" tick={{ fontSize: 12, fill: "#334155" }} axisLine={false} tickLine={false} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: "#64748b" }} axisLine={false} tickLine={false} />
                <Tooltip cursor={{ fill: "#f1f5f9" }} formatter={(v) => [v, "Ryzyka"]} />
                <Bar dataKey="count" radius={[4, 4, 0, 0]} barSize={28} label={{ position: "top", fontSize: 12, fill: "#334155" }}>
                  {byLevel.map((d) => (
                    <Cell key={d.level} fill={LEVEL_STYLE[d.level].hex} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card title="5 najwyższych ryzyk" className="lg:col-span-3">
          <Table head={["Aktywo", "Zagrożenie", "Wynik", "Poziom", "Szczątkowe", "Postępowanie"]}>
            {top.map((r) => (
              <tr key={r.id}>
                <td className={td}><Link to={`/risks/${r.id}`} className="hover:underline">{r.asset_name}</Link></td>
                <td className={td}>{r.threat_name}</td>
                <td className={`${td} tabular-nums`}>{r.likelihood}×{r.impact} = <b>{r.score}</b></td>
                <td className={td}>{r.level && <LevelBadge level={r.level} />}</td>
                <td className={`${td} tabular-nums`}>{r.residual_score ?? "—"}</td>
                <td className={td}>{r.treatment ? TREATMENT_LABEL[r.treatment] : <span className="text-slate-400">nie ustalono</span>}</td>
              </tr>
            ))}
          </Table>
        </Card>
      </div>
    </>
  );
}
