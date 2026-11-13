import { LEVEL_LABEL } from "../../shared/lib/labels";
import { riskLevel } from "../../shared/lib/risk";
import { useRiskSettings } from "../../shared/RiskSettingsContext";
import { inputClass } from "../../shared/ui";

/** Wartości formularza oceny; puste szczątkowe = brak oceny szczątkowej. */
export interface AssessmentForm {
  likelihood: number;
  impact: number;
  residual_likelihood: number | "";
  residual_impact: number | "";
  rationale: string;
}

export const emptyAssessment = (suggestedImpact = 3): AssessmentForm => ({
  likelihood: 3, impact: suggestedImpact, residual_likelihood: "", residual_impact: "", rationale: "",
});

export function toAssessmentPayload(form: AssessmentForm) {
  const residual = form.residual_likelihood !== "" && form.residual_impact !== "";
  return {
    likelihood: form.likelihood,
    impact: form.impact,
    residual_likelihood: residual ? Number(form.residual_likelihood) : null,
    residual_impact: residual ? Number(form.residual_impact) : null,
    rationale: form.rationale.trim() || null,
  };
}

const SCALE = [1, 2, 3, 4, 5];
const LIKELIHOOD_HINT: Record<number, string> = {
  1: "rzadkie", 2: "mało prawdopodobne", 3: "możliwe", 4: "prawdopodobne", 5: "niemal pewne",
};
const IMPACT_HINT: Record<number, string> = {
  1: "znikomy", 2: "mały", 3: "średni", 4: "duży", 5: "krytyczny",
};

/** Pola oceny P×S (nieodłącznej i szczątkowej). Wynik i poziom to podgląd; właściwe liczy backend. */
export function AssessmentFields({ value, onChange, suggestedImpact, allowResidual = true }: {
  value: AssessmentForm;
  onChange: (next: AssessmentForm) => void;
  suggestedImpact?: number;
  /** Ocena szczątkowa dopiero po wyborze strategii (backend odrzuca ją wcześniej – 409). */
  allowResidual?: boolean;
}) {
  const set = <K extends keyof AssessmentForm>(key: K, v: AssessmentForm[K]) => onChange({ ...value, [key]: v });
  // Poziom w podglądzie według obowiązujących progów; właściwy poziom i tak liczy backend.
  const { settings } = useRiskSettings();
  const levelLabel = (score: number) => (settings ? ` (${LEVEL_LABEL[riskLevel(score, settings)]})` : "");
  const score = value.likelihood * value.impact;
  const residualSet = value.residual_likelihood !== "" && value.residual_impact !== "";
  const residualScore = residualSet ? Number(value.residual_likelihood) * Number(value.residual_impact) : null;
  const partialResidual = (value.residual_likelihood === "") !== (value.residual_impact === "");
  const residualTooHigh = residualSet && !residualWithinInherent(value);

  const select = (key: "likelihood" | "impact", hints: Record<number, string>) => (
    <select className={`mt-1 ${inputClass}`} value={value[key]} onChange={(e) => set(key, Number(e.target.value))}>
      {SCALE.map((v) => <option key={v} value={v}>{v} – {hints[v]}</option>)}
    </select>
  );
  const residualSelect = (key: "residual_likelihood" | "residual_impact", hints: Record<number, string>) => (
    <select className={`mt-1 ${inputClass}`} value={value[key]}
      onChange={(e) => set(key, e.target.value === "" ? "" : Number(e.target.value))}>
      <option value="">—</option>
      {SCALE.map((v) => <option key={v} value={v}>{v} – {hints[v]}</option>)}
    </select>
  );

  return (
    <div className="space-y-3">
      <div className="grid gap-4 md:grid-cols-3">
        <label className="block text-sm">
          <span className="font-medium text-slate-700">Prawdopodobieństwo (P)</span>
          {select("likelihood", LIKELIHOOD_HINT)}
        </label>
        <label className="block text-sm">
          <span className="font-medium text-slate-700">Skutek (S)</span>
          {select("impact", IMPACT_HINT)}
          {suggestedImpact != null && (
            <span className="mt-1 block text-xs text-slate-500">
              Podpowiedź z krytyczności aktywa: <strong>{suggestedImpact}</strong>
              {value.impact !== suggestedImpact && (
                <button type="button" className="ml-2 underline" onClick={() => set("impact", suggestedImpact)}>użyj</button>
              )}
            </span>
          )}
        </label>
        <div className="text-sm">
          <span className="font-medium text-slate-700">Wynik</span>
          <p className="mt-1 py-2 tabular-nums">{value.likelihood} × {value.impact} = <strong>{score}</strong>{levelLabel(score)}</p>
        </div>
      </div>

      {!allowResidual ? (
        <p className="text-xs text-slate-500">Ocenę szczątkową (po zabezpieczeniach) podasz po wyborze strategii przez właściciela ryzyka.</p>
      ) : (<>
      <div className="grid gap-4 md:grid-cols-3">
        <label className="block text-sm">
          <span className="text-slate-600">Szczątkowe P (opcjonalnie)</span>
          {residualSelect("residual_likelihood", LIKELIHOOD_HINT)}
        </label>
        <label className="block text-sm">
          <span className="text-slate-600">Szczątkowy S (opcjonalnie)</span>
          {residualSelect("residual_impact", IMPACT_HINT)}
        </label>
        <div className="text-sm">
          <span className="text-slate-600">Wynik szczątkowy</span>
          <p className="mt-1 py-2 tabular-nums">
            {residualScore != null ? <>{residualScore}{levelLabel(residualScore)}</> : "—"}
          </p>
        </div>
      </div>
      {partialResidual && <p className="text-xs text-amber-700">Ocenę szczątkową podaj w całości (P i S) albo zostaw pustą.</p>}
      {residualTooHigh && (
        <p className="text-xs text-amber-700">Szczątkowe P i S nie mogą być wyższe od nieodłącznych – zabezpieczenia obniżają ryzyko.</p>
      )}
      </>)}

      <label className="block text-sm">
        <span className="text-slate-600">Uzasadnienie oceny</span>
        <textarea className={`mt-1 ${inputClass}`} rows={2} maxLength={4000} placeholder="np. brak kopii offline, incydent w branży"
          value={value.rationale} onChange={(e) => set("rationale", e.target.value)} />
      </label>
    </div>
  );
}

/** Szczątkowe nie wyższe od nieodłącznych w żadnej składowej (tę samą regułę sprawdza API – 422). */
const residualWithinInherent = (form: AssessmentForm) =>
  form.residual_likelihood === "" || form.residual_impact === ""
  || (Number(form.residual_likelihood) <= form.likelihood && Number(form.residual_impact) <= form.impact);

export const isAssessmentComplete = (form: AssessmentForm) =>
  (form.residual_likelihood === "") === (form.residual_impact === "") && residualWithinInherent(form);
