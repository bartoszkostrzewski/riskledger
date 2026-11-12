import type { Risk } from "../api/types";
import { LEVEL_LABEL } from "./lib/labels";
import { LEVELS, LEVEL_STYLE, riskLevel, type Thresholds } from "./lib/risk";
import { useRiskSettings } from "./RiskSettingsContext";

const SCALE = [1, 2, 3, 4, 5];

/**
 * Macierz 5×5 (prawdopodobieństwo × skutek). Kolor komórki = poziom wyniku P×I,
 * liczba = ile ryzyk w niej leży. Tryb „residual” pomija ryzyka bez oceny szczątkowej.
 */
export function RiskHeatmap({ risks, mode = "inherent" }: { risks: Risk[]; mode?: "inherent" | "residual" }) {
  // Kolory komórek według obowiązujących progów z API.
  const { settings } = useRiskSettings();
  if (!settings) return <p className="text-sm text-slate-500">Ładowanie progów…</p>;
  const counts = new Map<string, number>();
  for (const r of risks) {
    const l = mode === "inherent" ? r.likelihood : r.residual_likelihood;
    const i = mode === "inherent" ? r.impact : r.residual_impact;
    if (l == null || i == null) continue;
    const key = `${l}-${i}`;
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }

  return (
    <div>
      <div className="flex">
        <div className="flex w-6 items-center justify-center">
          <span className="-rotate-90 whitespace-nowrap text-xs text-slate-500">Prawdopodobieństwo</span>
        </div>
        <div className="flex-1">
          <div className="grid grid-cols-[1.25rem_repeat(5,minmax(0,1fr))] gap-0.5">
            {[...SCALE].reverse().map((l) => (
              <Row key={l} l={l} counts={counts} thresholds={settings} />
            ))}
            <div />
            {SCALE.map((i) => (
              <div key={i} className="pt-1 text-center text-xs text-slate-500">{i}</div>
            ))}
          </div>
          <p className="mt-1 text-center text-xs text-slate-500">Skutek</p>
        </div>
      </div>
      <ul className="mt-3 flex flex-wrap gap-3 text-xs text-slate-600">
        {LEVELS.map((lvl) => (
          <li key={lvl} className="flex items-center gap-1.5">
            <span className={`h-3 w-3 rounded-sm ${LEVEL_STYLE[lvl].cell}`} />
            {LEVEL_LABEL[lvl]}
          </li>
        ))}
      </ul>
    </div>
  );
}

function Row({ l, counts, thresholds }: { l: number; counts: Map<string, number>; thresholds: Thresholds }) {
  return (
    <>
      <div className="flex items-center justify-center text-xs text-slate-500">{l}</div>
      {SCALE.map((i) => {
        const n = counts.get(`${l}-${i}`) ?? 0;
        const lvl = riskLevel(l * i, thresholds);
        return (
          <div
            key={i}
            title={`P=${l}, S=${i}, wynik ${l * i} (${LEVEL_LABEL[lvl]}): ${n} ryzyk`}
            className={`flex aspect-square items-center justify-center rounded text-sm font-semibold text-slate-900 ${LEVEL_STYLE[lvl].cell} ${n ? "" : "opacity-40"}`}
          >
            {n || ""}
          </div>
        );
      })}
    </>
  );
}
