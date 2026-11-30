import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import type { Assessment } from "../../api/types";
import { formatDate } from "../../shared/lib/labels";
import { useRiskSettings } from "../../shared/RiskSettingsContext";

// Dwie serie z palety kategorialnej (sprawdzona rozróżnialność, także przy zaburzeniach widzenia barw);
// szczątkowe dodatkowo linią przerywaną, żeby nie rozróżniać ich tylko kolorem.
const INHERENT = "#2a78d6";
const RESIDUAL = "#eb6834";
const GRID = "#e2e8f0";
const AXIS = "#64748b";
const APPETITE = "#475569";

interface Point {
  label: string;
  inherent: number;
  residual: number | null;
}

/** Trend oceny ryzyka w czasie (z historii ocen): wynik nieodłączny i szczątkowy na tle apetytu. */
export function RiskTrendChart({ history }: { history: Assessment[] }) {
  const { settings } = useRiskSettings();
  if (history.length === 0) return null;
  // Historia przychodzi od najnowszej; wykres czyta się od lewej, od najstarszej.
  const points: Point[] = [...history].reverse().map((a) => ({
    label: formatDate(a.assessed_at), inherent: a.score, residual: a.residual_score,
  }));
  const first = points[0];
  const last = points[points.length - 1];

  return (
    <figure className="mb-6">
      <figcaption className="mb-2 text-sm font-medium text-slate-700">
        Trend wyniku ryzyka (P × S)
        {points.length === 1 && <span className="ml-2 font-normal text-slate-500">– linia pojawi się po kolejnej ocenie</span>}
      </figcaption>
      <div className="h-56" role="img"
        aria-label={`Trend wyniku ryzyka: ${points.length} ocen, od ${first.inherent} (${first.label}) do ${last.inherent} (${last.label})`
          + (last.residual != null ? `, ostatni wynik szczątkowy ${last.residual}` : "")}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ top: 8, right: 24, bottom: 8, left: 0 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="label" stroke={AXIS} fontSize={11} tickLine={false} padding={{ left: 16, right: 16 }} />
            <YAxis domain={[0, 25]} ticks={[0, 5, 10, 15, 20, 25]} stroke={AXIS} fontSize={11} tickLine={false} width={32} />
            {settings && (
              <ReferenceLine y={settings.appetite} stroke={APPETITE} strokeDasharray="2 4"
                label={{ value: `apetyt ${settings.appetite}`, position: "insideTopRight", fontSize: 11, fill: APPETITE }} />
            )}
            <Tooltip formatter={(value: number, name: string) => [value, name]} />
            <Legend verticalAlign="top" height={24} iconType="plainline" wrapperStyle={{ fontSize: 12 }} />
            <Line name="Nieodłączne" dataKey="inherent" stroke={INHERENT} strokeWidth={2} dot={{ r: 4 }}
              activeDot={{ r: 5 }} isAnimationActive={false} />
            <Line name="Szczątkowe" dataKey="residual" stroke={RESIDUAL} strokeWidth={2} strokeDasharray="6 3"
              dot={{ r: 4 }} activeDot={{ r: 5 }} connectNulls isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </figure>
  );
}
