import { Link } from "react-router-dom";

import { useAssets } from "../../api/hooks";
import { Badge, Card, PageHeader, StatCard, StatGrid, Table, td } from "../../shared/ui";
import { ASSET_TYPE_LABEL, CLASSIFICATION_LABEL } from "../../shared/lib/labels";

/** Panel pracownika: aktywa, których jest właścicielem (sekcja „Moje”). Relację podaje API w `my_relation`. */
export default function EmployeeDashboard() {
  const assets = useAssets();
  const myAssets = assets.data.filter((a) => a.my_relation?.includes("asset_owner"));
  const critical = myAssets.filter((a) => a.criticality === 3);
  const sensitive = myAssets.filter((a) => a.classification === "confidential" || a.classification === "secret");

  return (
    <>
      <PageHeader title="Panel pracownika" subtitle="Aktywa, których jesteś właścicielem, ich ryzyka i Twoje zadania" />

      <StatGrid>
        <StatCard label="Moje aktywa" value={myAssets.length} />
        <StatCard label="O krytyczności 3" value={critical.length} tone={critical.length ? "warning" : "neutral"} />
        <StatCard label="Poufne i tajne" value={sensitive.length} />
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

        {/* Przykładowe ryzyka i plany nie pasują do prawdziwych aktywów, więc tu ich nie pokazujemy. */}
        <Card title="Ryzyka na moich aktywach">
          <p className="text-sm text-slate-500">Rejestr ryzyk jest w przygotowaniu. Tu pojawią się ryzyka Twoich aktywów.</p>
        </Card>
        <Card title="Moje zadania (plany mitygacji)">
          <p className="text-sm text-slate-500">Plany mitygacji są w przygotowaniu. Tu pojawią się przypisane Ci zadania.</p>
        </Card>
      </div>
    </>
  );
}
