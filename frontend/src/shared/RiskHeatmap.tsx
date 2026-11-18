import { useNavigate } from "react-router";

import { useRiskMatrix } from "../api/hooks";
import { LEVEL_LABEL } from "./lib/labels";
import { LEVELS, LEVEL_STYLE } from "./lib/risk";

const SCALE = [1, 2, 3, 4, 5];
const MODE_LABEL = { inherent: "nieodłączne", residual: "szczątkowe" } as const;

/**
 * Macierz 5×5 (prawdopodobieństwo × skutek) liczona w API: kolor = poziom według obowiązujących progów,
 * obramowanie = ponad apetytem, liczba = ile widocznych otwartych ryzyk leży w komórce.
 * Kliknięcie komórki otwiera rejestr ryzyk zawężony do tej komórki.
 */
export function RiskHeatmap({ mode = "inherent" }: { mode?: "inherent" | "residual" }) {
  const matrix = useRiskMatrix(mode);
  const navigate = useNavigate();
  if (matrix.error) return <p className="text-sm text-red-700">Nie udało się pobrać macierzy: {matrix.error}</p>;
  if (!matrix.data) return <p className="text-sm text-slate-500">Ładowanie…</p>;
  const { cells, appetite, not_assessed: notAssessed } = matrix.data;

  return (
    <div role="group" aria-label={`Macierz ryzyka ${MODE_LABEL[mode]}go 5×5`}>
      <div className="flex">
        <div className="flex w-6 items-center justify-center" aria-hidden>
          <span className="-rotate-90 whitespace-nowrap text-xs text-slate-500">Prawdopodobieństwo</span>
        </div>
        <div className="flex-1">
          <div className="grid grid-cols-[1.25rem_repeat(5,minmax(0,1fr))] gap-0.5">
            {/* API zwraca wiersze od P = 5 do P = 1, w wierszu S od 1 do 5. */}
            {[...SCALE].reverse().map((l) => (
              <div key={l} className="contents">
                <div className="flex items-center justify-center text-xs text-slate-500">{l}</div>
                {cells.filter((c) => c.likelihood === l).map((c) => {
                  // Pełny opis jako nazwa przycisku: sama liczba w komórce nic nie mówi czytnikowi ekranu.
                  const description = `P=${c.likelihood}, S=${c.impact}, wynik ${c.score} (${LEVEL_LABEL[c.level]})`
                    + `${c.above_appetite ? ", ponad apetytem" : ""}: ${c.count} ryzyk`;
                  return (
                  <button
                    key={c.impact}
                    type="button"
                    disabled={c.count === 0}
                    onClick={() => navigate(`/risks?likelihood=${c.likelihood}&impact=${c.impact}&mode=${mode}`)}
                    title={description}
                    aria-label={description}
                    className={`flex aspect-square items-center justify-center rounded text-sm font-semibold text-slate-900 ${LEVEL_STYLE[c.level].cell} ${c.count ? "hover:ring-2 hover:ring-slate-500" : "opacity-40"} ${c.above_appetite ? "ring-1 ring-inset ring-slate-700/40" : ""}`}
                  >
                    {c.count || ""}
                  </button>
                  );
                })}
              </div>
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
        <li className="flex items-center gap-1.5">
          <span className="h-3 w-3 rounded-sm ring-1 ring-inset ring-slate-700/40" />
          ponad apetytem ({">"} {appetite})
        </li>
      </ul>
      {notAssessed > 0 && (
        <p className="mt-2 text-xs text-slate-500">Bez oceny {MODE_LABEL[mode]}: {notAssessed} (poza macierzą)</p>
      )}
    </div>
  );
}
