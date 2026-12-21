import { useState, type FormEvent, type ReactNode } from "react";
import { Link, useParams } from "react-router";

import { apiPatch, apiPost } from "../../api/client";
import { usePlans, useRisk, useRiskAcceptances, useRiskAssessments, useUserDirectory } from "../../api/hooks";
import type { CloseReason, Risk, RiskUpdate, TreatmentStrategy } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { AcceptanceList } from "../acceptances/AcceptanceList";
import { PlanForm } from "../plans/PlanForm";
import { PlanList } from "../plans/PlanList";
import {
  ACCEPTANCE_STATUS_LABEL, ACCEPTANCE_STATUS_STYLE, CLOSE_REASON_LABEL, formatDate, formatDateTime, personLabel,
  RISK_STATUS_LABEL, TREATMENT_LABEL,
} from "../../shared/lib/labels";
import { useSubmit } from "../../shared/lib/useSubmit";
import { useRiskSettings } from "../../shared/RiskSettingsContext";
import { ListTable } from "../../shared/ListView";
import { Badge, buttonClass, Card, inputClass, LevelBadge, PageHeader, RelationBadge, smallButtonClass, td } from "../../shared/ui";
import { FairCard } from "../fair/FairCard";
import { ReviewDate } from "./ReviewDate";
import { RiskTrendChart } from "./RiskTrendChart";
import { AssessmentFields, emptyAssessment, isAssessmentComplete, toAssessmentPayload, type AssessmentForm } from "./AssessmentFields";

const TREATMENT_HINT: Record<TreatmentStrategy, string> = {
  mitigate: "wdrożyć zabezpieczenia (plan mitygacji)",
  accept: "świadomie zaakceptować – wymaga osobnej decyzji akceptacji",
  transfer: "przenieść, np. ubezpieczenie, outsourcing",
  avoid: "zrezygnować z działania, które je powoduje",
};

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-slate-500">{label}</dt>
      <dd className="mt-0.5 text-sm text-slate-900">{children}</dd>
    </div>
  );
}

function ErrorNote({ error }: { error: string | null }) {
  return error ? <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p> : null;
}

/** Wspólna obsługa zapisu: blokada podwójnego wysłania, błąd i odświeżenie po sukcesie. */
function useSave(onSaved: () => void) {
  const submit = useSubmit();
  const run = (fn: () => Promise<unknown>) => submit.run(async () => {
    await fn();
    onSaved();
  });
  return { ...submit, run };
}

/** Edycja opisu, podatności i propozycji strategii (Risk Manager). */
function DetailsForm({ risk, onSaved }: { risk: Risk; onSaved: () => void }) {
  const [description, setDescription] = useState(risk.description ?? "");
  const [vulnerability, setVulnerability] = useState(risk.vulnerability ?? "");
  const [proposed, setProposed] = useState<TreatmentStrategy | "">(risk.proposed_treatment ?? "");
  const { busy, error, run } = useSave(onSaved);

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const payload: RiskUpdate = {
      description: description.trim() || null,
      vulnerability: vulnerability.trim() || null,
      proposed_treatment: proposed || null,
    };
    run(() => apiPatch(`/api/v1/risks/${risk.id}`, payload));
  };

  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <ErrorNote error={error} />
      <label className="block text-sm">
        <span className="text-slate-600">Co może się stać</span>
        <textarea className={`mt-1 ${inputClass}`} rows={2} maxLength={4000} value={description} onChange={(e) => setDescription(e.target.value)} />
      </label>
      <label className="block text-sm">
        <span className="text-slate-600">Podatność</span>
        <input className={`mt-1 ${inputClass}`} maxLength={4000} value={vulnerability} onChange={(e) => setVulnerability(e.target.value)} />
      </label>
      <label className="block text-sm">
        <span className="text-slate-600">Proponowana strategia (decyduje właściciel ryzyka)</span>
        <select className={`mt-1 ${inputClass}`} value={proposed} onChange={(e) => setProposed(e.target.value as TreatmentStrategy | "")}>
          <option value="">— brak propozycji —</option>
          {Object.entries(TREATMENT_LABEL).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
        </select>
      </label>
      <button type="submit" disabled={busy} className={buttonClass}>{busy ? "Zapisywanie…" : "Zapisz"}</button>
    </form>
  );
}

function OwnerForm({ risk, onSaved }: { risk: Risk; onSaved: () => void }) {
  // Kandydaci według `eligible_for` z API (Risk Manager i audytor nie mogą być właścicielami ryzyka).
  const owners = useUserDirectory().data.filter((p) => p.is_active && p.eligible_for.includes("risk_owner"));
  const [ownerId, setOwnerId] = useState<number | "">(risk.risk_owner_id ?? "");
  const { busy, error, run } = useSave(onSaved);
  const changed = (ownerId === "" ? null : ownerId) !== (risk.risk_owner_id ?? null);

  return (
    <div className="space-y-2">
      <ErrorNote error={error} />
      <div className="flex flex-wrap gap-2">
        <select className={`${inputClass} w-auto min-w-56`} value={ownerId} onChange={(e) => setOwnerId(e.target.value ? Number(e.target.value) : "")}>
          <option value="">— brak właściciela —</option>
          {owners.map((p) => <option key={p.id} value={p.id}>{personLabel(p)}</option>)}
        </select>
        <button type="button" disabled={busy || !changed} className={buttonClass}
          onClick={() => run(() => apiPatch(`/api/v1/risks/${risk.id}`, { risk_owner_id: ownerId === "" ? null : ownerId }))}>
          Wyznacz
        </button>
      </div>
    </div>
  );
}

function AssessForm({ risk, onSaved }: { risk: Risk; onSaved: () => void }) {
  const [form, setForm] = useState<AssessmentForm>(() => risk.likelihood != null && risk.impact != null ? {
    likelihood: risk.likelihood, impact: risk.impact,
    residual_likelihood: risk.residual_likelihood ?? "", residual_impact: risk.residual_impact ?? "", rationale: "",
    next_review_on: "",
  } : emptyAssessment(risk.suggested_impact));
  const { busy, error, run } = useSave(onSaved);

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    run(() => apiPost(`/api/v1/risks/${risk.id}/assessments`, toAssessmentPayload(form)));
  };

  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <ErrorNote error={error} />
      <AssessmentFields value={form} onChange={setForm} suggestedImpact={risk.suggested_impact}
        allowResidual={risk.treatment != null} />
      <button type="submit" disabled={busy || !isAssessmentComplete(form)} className={buttonClass}>
        {busy ? "Zapisywanie…" : "Zapisz ocenę"}
      </button>
      <p className="text-xs text-slate-500">Każda ocena trafia do historii; poprzednie nie są nadpisywane.</p>
    </form>
  );
}

function TreatmentForm({ risk, onSaved }: { risk: Risk; onSaved: () => void }) {
  const [choice, setChoice] = useState<TreatmentStrategy>(risk.treatment ?? risk.proposed_treatment ?? "mitigate");
  const { busy, error, run } = useSave(onSaved);

  return (
    <div className="space-y-3">
      <ErrorNote error={error} />
      <fieldset className="space-y-2">
        {(Object.keys(TREATMENT_LABEL) as TreatmentStrategy[]).map((t) => (
          <label key={t} className="flex items-start gap-2 text-sm">
            <input type="radio" name="treatment" checked={choice === t} onChange={() => setChoice(t)} className="mt-1" />
            <span>
              <strong>{TREATMENT_LABEL[t]}</strong>
              {risk.proposed_treatment === t && <Badge className="ml-2">propozycja RM</Badge>}
              <span className="block text-xs text-slate-500">{TREATMENT_HINT[t]}</span>
            </span>
          </label>
        ))}
      </fieldset>
      <button type="button" disabled={busy || choice === risk.treatment} className={buttonClass}
        onClick={() => run(() => apiPost(`/api/v1/risks/${risk.id}/treatment`, { treatment: choice }))}>
        Zatwierdź strategię
      </button>
    </div>
  );
}

function AssessmentHistory({ riskId }: { riskId: number }) {
  const history = useRiskAssessments(riskId);
  return (
    <>
    <RiskTrendChart history={history.data} />
    <ListTable items={history.data} text={(a) => [a.assessed_by_name, a.rationale]} placeholder="Oceniający lub uzasadnienie" loading={history.loading}
        head={["Data", "Oceniający", "P × S", "Poziom", "Szczątkowe", "Przegląd do", "Uzasadnienie"]}
        row={(a) => (
        <tr key={a.id} className="align-top">
          <td className={`${td} whitespace-nowrap`}>{formatDateTime(a.assessed_at)}</td>
          <td className={td}>{a.assessed_by_name}</td>
          <td className={`${td} tabular-nums`}>{a.likelihood}×{a.impact} = <b>{a.score}</b></td>
          <td className={td}><LevelBadge level={a.level} /></td>
          <td className={`${td} tabular-nums`}>{a.residual_score != null ? `${a.residual_likelihood}×${a.residual_impact} = ${a.residual_score}` : "—"}</td>
          <td className={`${td} whitespace-nowrap tabular-nums`}>{formatDate(a.next_review_on)}</td>
          <td className={`${td} max-w-sm text-slate-600`}>{a.rationale ?? "—"}</td>
        </tr>
      )} />
    </>
  );
}

const CLOSE_HINT: Record<CloseReason, string> = {
  no_longer_exists: "Aktywo lub zagrożenie przestało istnieć (np. system wycofany). Zamyka Risk Manager z uzasadnieniem.",
  reduced: "Zabezpieczenia wdrożone, zadania zweryfikowane, ryzyko szczątkowe w granicach apetytu. Potwierdza właściciel ryzyka.",
  accepted: "Ryzyko ma ważną akceptację i nie wymaga dalszego postępowania. Potwierdza właściciel ryzyka.",
};

function CloseForm({ risk, reason, onSaved }: { risk: Risk; reason: CloseReason; onSaved: () => void }) {
  const [justification, setJustification] = useState("");
  const [evidence, setEvidence] = useState("");
  const { busy, error, run } = useSave(onSaved);
  const allowed = !!risk.can?.[`close_${reason}`];
  const blockers = risk.close_blockers?.[reason] ?? [];

  return (
    <div className="space-y-2 rounded-lg border border-slate-200 p-4">
      <p className="text-sm font-medium">{CLOSE_REASON_LABEL[reason]}</p>
      <p className="text-xs text-slate-500">{CLOSE_HINT[reason]}</p>
      {blockers.length > 0 ? (
        <ul className="list-disc space-y-1 pl-5 text-sm text-amber-800">
          {blockers.map((b) => <li key={b}>{b}</li>)}
        </ul>
      ) : allowed && (
        <>
          <ErrorNote error={error} />
          <textarea className={`${inputClass} text-sm`} rows={2} maxLength={4000} value={justification}
            onChange={(e) => setJustification(e.target.value)} placeholder="Uzasadnienie (wymagane)" />
          <input className={`${inputClass} text-sm`} maxLength={4000} value={evidence} onChange={(e) => setEvidence(e.target.value)}
            placeholder="Dowód (opcjonalnie), np. link do decyzji albo raportu" />
          <button type="button" disabled={busy || justification.trim().length < 10} className={buttonClass}
            onClick={() => run(() => apiPost(`/api/v1/risks/${risk.id}/close`, {
              reason, justification, evidence: evidence.trim() || null,
            }))}>
            Zamknij ryzyko
          </button>
        </>
      )}
    </div>
  );
}

/**
 * Zamknięcie ryzyka. Sekcję „zredukowane” widzi właściciel ryzyka, „przestało istnieć” – Risk Manager
 * (`abilities.assess_risks`); przycisk działa według `can`, a powody blokady podaje API (`close_blockers`).
 */
function RiskClosure({ risk, onSaved }: { risk: Risk; onSaved: () => void }) {
  const user = useCurrentUser();
  const reasons: CloseReason[] = [];
  if (risk.can?.close_no_longer_exists || user.abilities?.assess_risks) reasons.push("no_longer_exists");
  if (risk.can?.close_reduced || risk.my_relation?.includes("risk_owner")) reasons.push("reduced");
  if (risk.status === "closed" || reasons.length === 0) return null;
  return (
    <Card title="Zamknięcie ryzyka" className="lg:col-span-3">
      <div className="grid gap-4 md:grid-cols-2">
        {reasons.map((reason) => <CloseForm key={reason} risk={risk} reason={reason} onSaved={onSaved} />)}
      </div>
    </Card>
  );
}

/** Akceptacja ryzyka: formularz właściciela (`can.request_acceptance`) i historia decyzji z akcjami. */
function RiskAcceptance({ risk, onSaved }: { risk: Risk; onSaved: () => void }) {
  const history = useRiskAcceptances(risk.id);
  const { settings } = useRiskSettings();
  // Data liczona raz przy otwarciu formularza (inicjalizator stanu), a nie przy każdym renderze.
  const [yearAhead] = useState(() => new Date(Date.now() + 365 * 86_400_000).toISOString().slice(0, 10));
  const [justification, setJustification] = useState("");
  const [controls, setControls] = useState("");
  const [validUntil, setValidUntil] = useState(yearAhead);
  const { busy, error, run } = useSave(() => { setJustification(""); history.reload(); onSaved(); });
  if (risk.treatment !== "accept" && history.data.length === 0) return null;

  // Akceptuje się ryzyko, które zostaje: szczątkowe, a bez oceny szczątkowej – nieodłączne (jak w API).
  const score = risk.residual_score ?? risk.score;
  const within = settings && score != null ? score <= settings.appetite : null;
  const changed = () => { history.reload(); onSaved(); };

  return (
    <Card title="Akceptacja ryzyka" className="lg:col-span-3">
      {risk.can?.request_acceptance && (
        <div className="mb-4 space-y-2 rounded-lg border border-slate-200 p-4">
          <ErrorNote error={error} />
          {within != null && (
            <p className={`text-sm ${within ? "text-emerald-800" : "text-violet-800"}`}>
              Wynik {score} {within ? "≤" : ">"} apetyt {settings?.appetite}:{" "}
              {within ? "akceptacja będzie ważna od razu (decyzja właściciela ryzyka)." : "wniosek trafi do decyzji członka zarządu."}
            </p>
          )}
          <textarea className={`${inputClass} text-sm`} rows={2} maxLength={4000} value={justification}
            onChange={(e) => setJustification(e.target.value)} placeholder="Dlaczego akceptujesz ryzyko (wymagane)" />
          <input className={`${inputClass} text-sm`} maxLength={4000} value={controls} onChange={(e) => setControls(e.target.value)}
            placeholder="Istniejące zabezpieczenia (opcjonalnie)" />
          <label className="block text-sm">
            <span className="text-slate-600">Ważna do</span>
            <input type="date" className={`mt-1 ${inputClass} w-48`} value={validUntil} onChange={(e) => setValidUntil(e.target.value)} />
          </label>
          <button type="button" disabled={busy || justification.trim().length < 10 || !validUntil} className={buttonClass}
            onClick={() => run(() => apiPost(`/api/v1/risks/${risk.id}/acceptances`, {
              justification, controls: controls.trim() || null, valid_until: validUntil,
            }))}>
            {within === false ? "Złóż wniosek do zarządu" : "Zaakceptuj ryzyko"}
          </button>
        </div>
      )}
      <AcceptanceList items={history.data} onChanged={changed} empty="Ryzyko nie było jeszcze akceptowane" />
    </Card>
  );
}

/** Plany mitygacji ryzyka; nowe zadanie dodaje Risk Manager (`can.add_plan`). */
function RiskPlans({ risk }: { risk: Risk }) {
  const plans = usePlans(`risk_id=${risk.id}`);
  const [adding, setAdding] = useState(false);
  const done = plans.data.filter((p) => p.status === "verified").length;
  const counted = plans.data.filter((p) => p.status !== "cancelled").length;
  return (
    <Card title={`Plany mitygacji (${done}/${counted} zweryfikowanych)`} className="lg:col-span-3"
      action={risk.can?.add_plan && !adding && (
        <button type="button" className={buttonClass} onClick={() => setAdding(true)}>Dodaj zadanie</button>
      )}>
      {adding && (
        <div className="mb-4 rounded-lg border border-slate-200 p-4">
          <PlanForm riskId={risk.id} onCancel={() => setAdding(false)} onSaved={() => { setAdding(false); plans.reload(); }} />
        </div>
      )}
      <PlanList plans={plans.data} onChanged={plans.reload}
        empty={risk.treatment === "mitigate" ? "Brak zadań – strategia redukcji wymaga planu" : "Brak zadań"} />
    </Card>
  );
}

/** Szczegóły ryzyka. Sekcje do edycji pokazują się według pola `can` z API. */
export default function RiskDetailPage() {
  const id = Number(useParams().id);
  const risk = useRisk(id);
  const [version, setVersion] = useState(0);
  const [editing, setEditing] = useState(false);

  const refresh = () => {
    setEditing(false);
    setVersion((v) => v + 1);
    risk.reload();
  };

  if (risk.error) {
    return (
      <Card title="Nie można wyświetlić ryzyka">
        <p className="text-sm text-slate-600">{risk.error}</p>
        <Link to="/risks" className="mt-3 inline-block text-sm underline">Wróć do rejestru</Link>
      </Card>
    );
  }
  const r = risk.data;
  if (!r) return <p className="text-sm text-slate-500">Ładowanie…</p>;
  const can = r.can ?? {};

  return (
    <>
      <Link to="/risks" className="text-sm text-slate-600 hover:underline">← Rejestr ryzyk</Link>
      <PageHeader title={`${r.asset_name} – ${r.threat_name}`} subtitle={`Ryzyko #${r.id} · ${RISK_STATUS_LABEL[r.status]}`} />
      {r.status === "closed" && (
        <div role="status" className="mb-6 rounded-lg border border-slate-300 bg-slate-100 px-4 py-3 text-sm text-slate-800">
          <p className="font-medium">
            Ryzyko zamknięte: {r.close_reason ? CLOSE_REASON_LABEL[r.close_reason] : "—"}
            {r.closed_at && `, ${formatDateTime(r.closed_at)}`}{r.closed_by_name && `, ${r.closed_by_name}`}
            {r.closed_on_behalf_of_name && ` (w zastępstwie: ${r.closed_on_behalf_of_name})`}
          </p>
          {r.close_justification && <p className="mt-1">„{r.close_justification}”</p>}
          {r.close_evidence && <p className="mt-1 break-all text-xs">Dowód: {r.close_evidence}</p>}
          <p className="mt-1 text-xs text-slate-500">Zamknięte ryzyko jest tylko do odczytu.</p>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Opis" className="lg:col-span-2"
          action={can.edit && !editing && <button type="button" className={smallButtonClass} onClick={() => setEditing(true)}>Edytuj</button>}>
          {editing ? <DetailsForm risk={r} onSaved={refresh} /> : (
            <dl className="grid gap-4 sm:grid-cols-2">
              <Field label="Aktywo">{r.asset_name} <span className="text-slate-500">(krytyczność {r.asset_criticality})</span><RelationBadge relation={r.my_relation?.filter((x) => x === "asset_owner")} /></Field>
              <Field label="Zagrożenie">{r.threat_code ? `${r.threat_code} – ` : ""}{r.threat_name}</Field>
              <Field label="Co może się stać">{r.description ?? "—"}</Field>
              <Field label="Podatność">{r.vulnerability ?? "—"}</Field>
              <Field label="Zgłosił">{r.reported_by_name ?? "—"}, {formatDateTime(r.created_at)}</Field>
              <Field label="Proponowana strategia (RM)">{r.proposed_treatment ? TREATMENT_LABEL[r.proposed_treatment] : "—"}</Field>
            </dl>
          )}
        </Card>

        <Card title="Bieżąca ocena">
          {r.score != null && r.level ? (
            <dl className="space-y-3">
              <Field label="Nieodłączne">{r.likelihood} × {r.impact} = <b>{r.score}</b> <LevelBadge level={r.level} /></Field>
              <Field label="Szczątkowe">
                {r.residual_score != null && r.residual_level
                  ? <>{r.residual_likelihood} × {r.residual_impact} = <b>{r.residual_score}</b> <LevelBadge level={r.residual_level} /></>
                  : "—"}
              </Field>
              <Field label="Ostatnia ocena">{r.assessed_at ? formatDateTime(r.assessed_at) : "—"}</Field>
              <Field label="Następny przegląd"><ReviewDate risk={r} /></Field>
            </dl>
          ) : (
            <p className="text-sm text-slate-600">Ryzyko czeka na ocenę Risk Managera. Podpowiedź skutku z krytyczności aktywa: <b>{r.suggested_impact}</b>.</p>
          )}
        </Card>

        <Card title="Właściciel ryzyka">
          <p className="mb-3 text-sm">
            {r.risk_owner_name ?? <span className="text-amber-700">nie wyznaczono</span>}
            <RelationBadge relation={r.my_relation?.filter((x) => x === "risk_owner")} />
          </p>
          {can.assign_owner && <OwnerForm key={r.risk_owner_id ?? 0} risk={r} onSaved={refresh} />}
        </Card>

        <Card title="Strategia postępowania" className="lg:col-span-2">
          <p className="mb-3 text-sm">
            Wybrana: <b>{r.treatment ? TREATMENT_LABEL[r.treatment] : "nie wybrano"}</b>
            {r.acceptance_status && (
              <Badge className={`ml-2 ${ACCEPTANCE_STATUS_STYLE[r.acceptance_status]}`}>
                akceptacja: {ACCEPTANCE_STATUS_LABEL[r.acceptance_status]}
                {r.acceptance_valid_until && r.acceptance_status === "valid" && ` do ${formatDate(r.acceptance_valid_until)}`}
              </Badge>
            )}
          </p>
          {r.treatment === "accept" && r.acceptance_status !== "pending" && r.acceptance_status !== "valid" && (
            <p role="status" className="mb-3 rounded-md border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900">
              <strong>Ryzyko nie jest jeszcze zaakceptowane.</strong>{" "}
              {can.request_acceptance
                ? "Wypełnij wniosek w karcie „Akceptacja ryzyka” poniżej"
                : "Wniosek o akceptację składa właściciel ryzyka"}
              {" "}(w granicach apetytu decyduje właściciel, ponad apetytem – zarząd).
            </p>
          )}
          {can.choose_treatment ? <TreatmentForm key={`${r.treatment}-${r.proposed_treatment}`} risk={r} onSaved={refresh} />
            : r.my_relation?.includes("risk_owner") && !r.score
              ? <p className="text-sm text-slate-500">Strategię wybierzesz po ocenie ryzyka przez Risk Managera.</p>
              : <p className="text-sm text-slate-500">Strategię wybiera właściciel ryzyka.</p>}
        </Card>

        {/* Zaraz pod strategią: wybór „Akceptacja” to dopiero połowa – wniosek składa się tutaj. */}
        <RiskAcceptance risk={r} onSaved={refresh} />

        {can.assess && (
          <Card title={r.score != null ? "Nowa ocena" : "Oceń ryzyko"} className="lg:col-span-3">
            <AssessForm key={version} risk={r} onSaved={refresh} />
          </Card>
        )}

        <RiskPlans risk={r} />

        <div className="lg:col-span-3"><FairCard risk={r} /></div>

        <RiskClosure risk={r} onSaved={refresh} />

        <Card title="Historia i trend ocen" className="lg:col-span-3">
          {/* Nowy klucz po zapisie przeładowuje historię. */}
          <AssessmentHistory key={version} riskId={r.id} />
        </Card>
      </div>
    </>
  );
}
