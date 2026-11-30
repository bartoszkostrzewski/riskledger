import { Link } from "react-router";

import { useFairSummary } from "../../api/hooks";
import { formatPln } from "../../shared/lib/money";
import { Card, Table, td } from "../../shared/ui";

/**
 * Ekspozycja finansowa (FAIR): suma średnich rocznych strat otwartych ryzyk z analizą i największe z nich.
 * Sumujemy tylko średnie (ALE) – percentyli ryzyk nie wolno dodawać, bo zdarzenia mogą być powiązane.
 */
export function FairExposureCard() {
  const summary = useFairSummary();
  const data = summary.data;

  return (
    <Card title="Ekspozycja finansowa (FAIR)">
      {summary.error && <p role="alert" className="text-sm text-red-700">Nie udało się pobrać ekspozycji: {summary.error}</p>}
      {data && (
        <>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Łączna średnia roczna strata</p>
          <p className="mt-1 text-3xl font-semibold tabular-nums">{formatPln(data.total_ale)}</p>
          <p className="mt-1 text-xs text-slate-600">
            Analiza FAIR dla {data.risks_with_fair} z {data.open_risks} otwartych ryzyk
            {data.risks_with_fair < data.open_risks && " – pozostałe nie mają jeszcze oszacowanych strat"}.
          </p>
          {data.top.length > 0 && (
            <div className="mt-4">
              <Table head={["Ryzyko", "Średnio rocznie", "Zły rok (1 na 10)"]}>
                {data.top.map((item) => (
                  <tr key={item.risk_id}>
                    <td className={td}>
                      <Link to={`/risks/${item.risk_id}`} className="font-medium hover:underline">{item.asset_name}</Link>
                      <span className="block text-xs text-slate-500">{item.threat_name}</span>
                    </td>
                    <td className={`${td} tabular-nums`}>{formatPln(item.ale)}</td>
                    <td className={`${td} tabular-nums`}>{formatPln(item.p90)}</td>
                  </tr>
                ))}
              </Table>
            </div>
          )}
        </>
      )}
    </Card>
  );
}
