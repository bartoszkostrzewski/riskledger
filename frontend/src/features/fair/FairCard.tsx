import { useState, type FormEvent } from "react";
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { apiPost } from "../../api/client";
import { useRiskFair } from "../../api/hooks";
import type { FairAssessment, FairCreate, Risk } from "../../api/types";
import { Field, FormActions, FormError } from "../../shared/form";
import { formatDateTime } from "../../shared/lib/labels";
import { formatPercent, formatPln, formatPlnCompact } from "../../shared/lib/money";
import { useSubmit } from "../../shared/lib/useSubmit";
import { buttonClass, Card, ExpandButton, smallButtonClass, StatCard, StatGrid, Table, td } from "../../shared/ui";

// Jedna seria – jeden kolor (sprawdzony kontrast z tłem), siatka i osie wycofane.
const LINE = "#0369a1";
const GRID = "#e2e8f0";
const AXIS = "#64748b";

/** Krzywa przekroczenia strat (LEC): szansa, że strata w roku przekroczy kwotę. Oś kwot logarytmiczna. */
function LecChart({ fair }: { fair: FairAssessment }) {
  // Pierwszy punkt (kwota 0) nie mieści się na osi logarytmicznej – jego wartość to „szansa na stratę” w kafelku.
  const points = fair.lec.filter((p) => p.loss > 0).map((p) => ({ loss: p.loss, probability: p.probability * 100 }));
  if (points.length < 2) return <p className="text-sm text-slate-600">Za mało różnych strat, by narysować krzywą.</p>;
  return (
    <figure>
      <figcaption className="mb-2 text-sm font-medium text-slate-700">Krzywa przekroczenia strat (roczna strata)</figcaption>
      <div className="h-64" role="img"
        aria-label={`Krzywa przekroczenia strat: z prawdopodobieństwem 10% strata w roku przekroczy ${formatPln(fair.p90)}, z prawdopodobieństwem 5% – ${formatPln(fair.p95)}`}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={points} margin={{ top: 8, right: 16, bottom: 8, left: 8 }}>
            <CartesianGrid stroke={GRID} />
            <XAxis dataKey="loss" type="number" scale="log" domain={["dataMin", "dataMax"]} tickFormatter={formatPlnCompact}
              stroke={AXIS} fontSize={11} tickLine={false} allowDataOverflow />
            <YAxis dataKey="probability" domain={[0, 100]} tickFormatter={(v: number) => `${v}%`} stroke={AXIS} fontSize={11}
              tickLine={false} width={44} />
            <Tooltip
              formatter={(value: number) => [`${value.toLocaleString("pl-PL", { maximumFractionDigits: 1 })}%`, "Szansa przekroczenia"]}
              labelFormatter={(loss: number) => `Strata w roku > ${formatPln(loss)}`} />
            <Line type="monotone" dataKey="probability" stroke={LINE} strokeWidth={2} dot={false} activeDot={{ r: 4 }}
              isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      {/* Wartości z wykresu w formie tabeli: czytnik ekranu i osoby, które nie odczytają linii. */}
      <table className="mt-2 w-full text-xs text-slate-600">
        <caption className="sr-only">Kluczowe punkty krzywej przekroczenia strat</caption>
        <thead><tr><th scope="col" className="text-left font-medium">Szansa przekroczenia w roku</th><th scope="col" className="text-right font-medium">Kwota</th></tr></thead>
        <tbody>
          <tr><td>50% (mediana)</td><td className="text-right tabular-nums">{formatPln(fair.p50)}</td></tr>
          <tr><td>10%</td><td className="text-right tabular-nums">{formatPln(fair.p90)}</td></tr>
          <tr><td>5%</td><td className="text-right tabular-nums">{formatPln(fair.p95)}</td></tr>
        </tbody>
      </table>
    </figure>
  );
}

type Draft = Record<keyof Omit<FairCreate, "rationale">, string> & { rationale: string };

const fromLatest = (latest?: FairAssessment): Draft => ({
  frequency_min: latest ? String(latest.frequency_min) : "",
  frequency_most_likely: latest ? String(latest.frequency_most_likely) : "",
  frequency_max: latest ? String(latest.frequency_max) : "",
  loss_min: latest ? String(latest.loss_min) : "",
  loss_most_likely: latest ? String(latest.loss_most_likely) : "",
  loss_max: latest ? String(latest.loss_max) : "",
  rationale: latest?.rationale ?? "",
});

const ROWS = [
  { key: "frequency", label: "Zdarzenia straty na rok", step: "0.01", hint: "np. 0,5 = średnio co dwa lata" },
  { key: "loss", label: "Strata z jednego zdarzenia (PLN)", step: "1", hint: "koszt obsługi, przestoju, kar, odtworzenia" },
] as const;
const POINTS = [["min", "minimum"], ["most_likely", "najbardziej prawdopodobna"], ["max", "maksimum"]] as const;

function FairForm({ riskId, latest, onDone, onCancel }: {
  riskId: number;
  latest?: FairAssessment;
  onDone: () => void;
  onCancel: () => void;
}) {
  const [draft, setDraft] = useState<Draft>(() => fromLatest(latest));
  const submit = useSubmit();
  const set = (key: keyof Draft, value: string) => {
    setDraft((d) => ({ ...d, [key]: value }));
    submit.clearField(key);
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const payload = {
      ...Object.fromEntries(Object.entries(draft).filter(([k]) => k !== "rationale")
        .map(([k, v]) => [k, Number(String(v).replace(",", "."))])),
      rationale: draft.rationale.trim(),
    } as FairCreate;
    void submit.run(async () => {
      await apiPost(`/api/v1/risks/${riskId}/fair`, payload);
      onDone();
    });
  };

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <FormError error={submit.error} fieldMessages={submit.fieldMessages} />
      <p className="text-sm text-slate-600">
        Podaj szacunki trzypunktowe. Symulacja losuje 10 000 lat: liczbę zdarzeń w roku i stratę z każdego zdarzenia.
      </p>
      {ROWS.map((row) => (
        <fieldset key={row.key}>
          <legend className="text-sm font-medium text-slate-700">{row.label} <span className="font-normal text-slate-500">– {row.hint}</span></legend>
          <div className="mt-1 grid gap-3 sm:grid-cols-3">
            {POINTS.map(([point, label]) => {
              const key = `${row.key}_${point}` as keyof Draft;
              return (
                <Field key={key} label={label} error={submit.fieldError(key)}>
                  {(c) => <input {...c} type="number" inputMode="decimal" min={0} step={row.step} required
                    value={draft[key]} onChange={(e) => set(key, e.target.value)} />}
                </Field>
              );
            })}
          </div>
        </fieldset>
      ))}
      <Field label="Źródło szacunków" error={submit.fieldError("rationale")}
        hint="Na czym opierasz liczby: historia incydentów, raporty branżowe, wycena ekspercka. Zobaczy to audytor.">
        {(c) => <textarea {...c} rows={2} required minLength={10} maxLength={4000} value={draft.rationale}
          onChange={(e) => set("rationale", e.target.value)} />}
      </Field>
      <FormActions busy={submit.busy} label="Uruchom symulację" onCancel={onCancel} />
    </form>
  );
}

/**
 * Analiza ilościowa FAIR ryzyka: ile może kosztować w roku (PLN). Uzupełnia ocenę jakościową P × S;
 * liczy Risk Manager, wynik i jego źródła widzą wszyscy, którzy widzą ryzyko.
 */
export function FairCard({ risk }: { risk: Risk }) {
  const fair = useRiskFair(risk.id);
  const [editing, setEditing] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const latest = fair.data[0];

  return (
    <Card title="Analiza ilościowa (FAIR)"
      action={risk.can?.run_fair && !editing && (
        <button type="button" className={latest ? smallButtonClass : buttonClass} onClick={() => setEditing(true)}>
          {latest ? "Przelicz z nowymi szacunkami" : "Oszacuj straty"}
        </button>
      )}>
      {fair.error && <p role="alert" className="text-sm text-red-700">Nie udało się pobrać analizy: {fair.error}</p>}
      {editing && (
        <div className="mb-5 rounded-lg border border-slate-200 bg-slate-50 p-4">
          <FairForm riskId={risk.id} latest={latest} onCancel={() => setEditing(false)}
            onDone={() => { setEditing(false); fair.reload(); }} />
        </div>
      )}
      {!latest && !fair.loading && !editing && (
        <p className="text-sm text-slate-600">
          Ryzyko nie ma jeszcze analizy FAIR.{!risk.can?.run_fair && " Straty w PLN szacuje Risk Manager."}
        </p>
      )}
      {latest && (
        <div className="space-y-5">
          <StatGrid>
            <StatCard label="Średnia roczna strata (ALE)" value={formatPln(latest.ale)} hint="Wartość oczekiwana w roku" />
            <StatCard label="Typowy rok (mediana)" value={formatPln(latest.p50)} />
            <StatCard label="Zły rok (1 na 10)" value={formatPln(latest.p90)} hint={`1 na 20: ${formatPln(latest.p95)}`} />
            <StatCard label="Szansa na stratę w roku" value={formatPercent(latest.probability_of_loss)} />
          </StatGrid>
          <LecChart fair={latest} />
          <p className="text-xs text-slate-600">
            Szacunki: {latest.frequency_min}–{latest.frequency_max} zdarzeń/rok (najczęściej {latest.frequency_most_likely}),
            strata {formatPln(latest.loss_min)}–{formatPln(latest.loss_max)} (najczęściej {formatPln(latest.loss_most_likely)}).
            Źródło: {latest.rationale}. {latest.created_by_name}, {formatDateTime(latest.created_at)};
            {" "}{latest.iterations.toLocaleString("pl-PL")} iteracji, ziarno {latest.seed} (wynik da się odtworzyć).
          </p>
          {fair.data.length > 1 && (
            <div>
              <ExpandButton expanded={showHistory} onToggle={() => setShowHistory(!showHistory)}>
                Poprzednie analizy ({fair.data.length - 1})
              </ExpandButton>
              {showHistory && (
                <Table head={["Data", "ALE", "Mediana", "1 na 10 lat", "Autor"]}>
                  {fair.data.slice(1).map((e) => (
                    <tr key={e.id}>
                      <td className={td}>{formatDateTime(e.created_at)}</td>
                      <td className={`${td} tabular-nums`}>{formatPln(e.ale)}</td>
                      <td className={`${td} tabular-nums`}>{formatPln(e.p50)}</td>
                      <td className={`${td} tabular-nums`}>{formatPln(e.p90)}</td>
                      <td className={td}>{e.created_by_name}</td>
                    </tr>
                  ))}
                </Table>
              )}
            </div>
          )}
        </div>
      )}
    </Card>
  );
}
