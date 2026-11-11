import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { useAssets, usePlans, useRisks, useRoleRequests, useThreats } from "../../api/hooks";
import { useCurrentUser } from "../../auth/session";
import { RoleRequestTable } from "../role-requests/RoleRequestTable";
import { RiskHeatmap } from "../../shared/RiskHeatmap";
import { Card, LevelBadge, MockNotice, PageHeader, StatCard, StatGrid, Table, td } from "../../shared/ui";
import { LEVEL_LABEL, TREATMENT_LABEL } from "../../shared/lib/labels";
import { byId } from "../../shared/lib/lookup";
import { isAboveAppetite, isOverdue, LEVELS, LEVEL_STYLE, RISK_APPETITE } from "../../shared/lib/risk";

/** Widok zarządu: obraz ryzyka (odczyt) i decyzje zarządu – na razie wnioski o role uprzywilejowane. */
export default function BoardDashboard() {
  const me = useCurrentUser();
  const requests = useRoleRequests();
  const pendingRequests = requests.data.filter((r) => r.status === "pending");
  const { data: allRisks } = useRisks();
  const { data: plans } = usePlans();
  const assets = byId(useAssets().data);
  const threats = byId(useThreats().data);

  const risks = allRisks.filter((r) => r.status !== "closed");
  const aboveAppetite = risks.filter((r) => isAboveAppetite(r.score));
  const highOrCritical = risks.filter((r) => r.level === "high" || r.level === "critical");
  const overdue = plans.filter((p) => isOverdue(p.due_date, p.status));
  const done = plans.filter((p) => p.status === "done").length;
  const progress = plans.length ? Math.round((done / plans.length) * 100) : 0;

  const byLevel = LEVELS.map((lvl) => ({ level: lvl, label: LEVEL_LABEL[lvl], count: risks.filter((r) => r.level === lvl).length }));
  const top = [...risks].sort((a, b) => b.score - a.score).slice(0, 5);

  return (
    <>
      <PageHeader title="Panel zarządu" subtitle="Profil ryzyka organizacji i decyzje zarządu" />

      <div className="mb-6">
        <Card title={`Wnioski o role do decyzji (${pendingRequests.length})`}>
          {requests.error
            ? <p className="text-sm text-red-700">Nie udało się pobrać wniosków: {requests.error}</p>
            : <RoleRequestTable requests={pendingRequests} decide currentUserId={me.id} onChanged={requests.reload} />}
        </Card>
      </div>

      <MockNotice>Profil ryzyka poniżej to dane przykładowe: endpointy ryzyk i planów jeszcze nie istnieją.</MockNotice>

      <StatGrid>
        <StatCard label="Otwarte ryzyka" value={risks.length} />
        <StatCard label="Wysokie i krytyczne" value={highOrCritical.length} tone={highOrCritical.length ? "critical" : "good"} />
        <StatCard label="Ponad apetytem" value={aboveAppetite.length} tone={aboveAppetite.length ? "warning" : "good"} hint={`Wynik P×S > ${RISK_APPETITE}`} />
        <StatCard label="Realizacja planów" value={`${progress}%`} hint={`${done}/${plans.length} zakończonych, ${overdue.length} po terminie`} tone={overdue.length ? "warning" : "neutral"} />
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
                <td className={td}>{assets.get(r.asset_id)?.name}</td>
                <td className={td}>{threats.get(r.threat_id)?.name}</td>
                <td className={`${td} tabular-nums`}>{r.likelihood}×{r.impact} = <b>{r.score}</b></td>
                <td className={td}><LevelBadge level={r.level} /></td>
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
