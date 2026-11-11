import { DEMO_OWNER_ID, useAssets, usePlans, useRisks, useThreats } from "../../api/hooks";
import { useCurrentUser } from "../../auth/session";
import { Badge, Card, LevelBadge, MockNotice, PageHeader, StatCard, StatGrid, Table, td } from "../../shared/ui";
import { ASSET_TYPE_LABEL, CLASSIFICATION_LABEL, formatDate, PLAN_STATUS_LABEL, RISK_STATUS_LABEL } from "../../shared/lib/labels";
import { byId } from "../../shared/lib/lookup";
import { isOverdue } from "../../shared/lib/risk";

/** Panel pracownika: aktywa, których jest właścicielem, ryzyka na nich i przypisane mu zadania (sekcja „Moje”). */
export default function EmployeeDashboard() {
  const user = useCurrentUser();
  const { data: assets, source: assetsSource } = useAssets();
  const { data: risks } = useRisks();
  const { data: plans } = usePlans();
  const threats = byId(useThreats().data);
  const risksById = byId(risks);

  // Dopóki aktywa są przykładowe, id zalogowanego użytkownika nie pasuje do mocków –
  // pokazujemy więc przykładowego właściciela. Docelowo filtr zrobi backend na podstawie tokenu.
  const ownerId = assetsSource === "mock" ? DEMO_OWNER_ID : user.id;
  const myAssets = assets.filter((a) => a.owner_id === ownerId);
  const myAssetsById = byId(myAssets);
  const myRisks = risks.filter((r) => myAssetsById.has(r.asset_id) && r.status !== "closed");
  const myPlans = plans.filter((p) => p.responsible_id === ownerId && p.status !== "done");
  const overdue = myPlans.filter((p) => isOverdue(p.due_date, p.status));
  const severe = myRisks.filter((r) => r.level === "high" || r.level === "critical");

  return (
    <>
      <PageHeader title="Panel pracownika" subtitle="Aktywa, których jesteś właścicielem, ich ryzyka i Twoje zadania" />
      <MockNotice>
        Dane przykładowe (aktywa przykładowego właściciela). Twoje prawdziwe aktywa pojawią się tu po podłączeniu panelu do API.
      </MockNotice>

      <StatGrid>
        <StatCard label="Moje aktywa" value={myAssets.length} hint={`${myAssets.filter((a) => a.criticality === 3).length} o krytyczności 3`} />
        <StatCard label="Ryzyka na moich aktywach" value={myRisks.length} />
        <StatCard label="Wysokie i krytyczne" value={severe.length} tone={severe.length ? "critical" : "good"} />
        <StatCard label="Moje zadania po terminie" value={overdue.length} tone={overdue.length ? "warning" : "good"} hint={`z ${myPlans.length} otwartych`} />
      </StatGrid>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Moje aktywa" className="lg:col-span-2">
          <Table head={["Nazwa", "Typ", "Klasyfikacja", "C", "I", "A", "Krytyczność"]} empty={myAssets.length === 0}>
            {myAssets.map((a) => (
              <tr key={a.id}>
                <td className={td}>
                  {a.name}
                  {a.location && <span className="block text-xs text-slate-500">{a.location}</span>}
                </td>
                <td className={td}>{ASSET_TYPE_LABEL[a.asset_type]}</td>
                <td className={td}><Badge>{CLASSIFICATION_LABEL[a.classification]}</Badge></td>
                <td className={`${td} tabular-nums`}>{a.confidentiality}</td>
                <td className={`${td} tabular-nums`}>{a.integrity}</td>
                <td className={`${td} tabular-nums`}>{a.availability}</td>
                <td className={`${td} font-semibold tabular-nums`}>{a.criticality}/3</td>
              </tr>
            ))}
          </Table>
        </Card>

        <Card title="Ryzyka na moich aktywach">
          <Table head={["Aktywo / zagrożenie", "Wynik", "Poziom", "Status"]} empty={myRisks.length === 0}>
            {[...myRisks].sort((a, b) => b.score - a.score).map((r) => (
              <tr key={r.id}>
                <td className={td}>
                  {myAssetsById.get(r.asset_id)?.name}
                  <span className="block text-xs text-slate-500">{threats.get(r.threat_id)?.name}</span>
                </td>
                <td className={`${td} tabular-nums`}>{r.score}</td>
                <td className={td}><LevelBadge level={r.level} /></td>
                <td className={`${td} text-slate-600`}>{RISK_STATUS_LABEL[r.status]}</td>
              </tr>
            ))}
          </Table>
        </Card>

        <Card title="Moje zadania (plany mitygacji)">
          <Table head={["Zadanie", "Kontrola", "Termin", "Status"]} empty={myPlans.length === 0}>
            {myPlans.map((p) => {
              const late = isOverdue(p.due_date, p.status);
              const r = risksById.get(p.risk_id);
              return (
                <tr key={p.id}>
                  <td className={td}>
                    {p.title}
                    {r && <span className="block text-xs text-slate-500">dla: {threats.get(r.threat_id)?.name}</span>}
                  </td>
                  <td className={`${td} font-mono text-xs`}>{p.annex_a_control ?? "—"}</td>
                  <td className={`${td} whitespace-nowrap ${late ? "font-medium text-red-700" : ""}`}>
                    {formatDate(p.due_date)}{late && " ⚠"}
                  </td>
                  <td className={td}>
                    {late ? <Badge className="bg-red-100 text-red-800 ring-red-600/20">Po terminie</Badge> : <Badge>{PLAN_STATUS_LABEL[p.status]}</Badge>}
                  </td>
                </tr>
              );
            })}
          </Table>
        </Card>
      </div>
    </>
  );
}
