import { useState, type FormEvent } from "react";

import { apiPost } from "../../api/client";
import { useAssets, useThreats, useUserDirectory } from "../../api/hooks";
import type { Risk, RiskCreate } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { personLabel } from "../../shared/lib/labels";
import { Field, FormActions, FormError } from "../../shared/form";
import { useSubmit } from "../../shared/lib/useSubmit";
import { AssessmentFields, emptyAssessment, isAssessmentComplete, toAssessmentPayload, type AssessmentForm } from "./AssessmentFields";

/**
 * Zgłoszenie ryzyka (właściciel aktywa) albo rejestracja (Risk Manager). Aktywa na liście według `can.report_risk`,
 * a ocena i właściciel ryzyka tylko, gdy pozwalają na to `abilities`.
 */
/** Podpowiedzi dla formularza, np. ryzyko z podatności pakietu: aktywo, zagrożenie (kod z katalogu) i opisy. */
export interface RiskDraft {
  assetId?: number;
  threatCode?: string;
  description?: string;
  vulnerability?: string;
}

export function RiskCreateForm({ onCreated, onCancel, initial = {} }: {
  onCreated: (risk: Risk) => void;
  onCancel: () => void;
  initial?: RiskDraft;
}) {
  const user = useCurrentUser();
  const canAssess = !!user.abilities?.assess_risks;
  const canAssignOwner = !!user.abilities?.assign_risk_owner;
  const assets = useAssets().data.filter((a) => a.can?.report_risk);
  const threats = useThreats().data;
  const owners = useUserDirectory().data.filter((p) => p.is_active && p.eligible_for.includes("risk_owner"));

  // Wybór użytkownika (null = jeszcze nie wybrał) albo podpowiedź – listy ładują się asynchronicznie.
  const [assetChoice, setAssetId] = useState<number | "" | null>(null);
  const [threatChoice, setThreatId] = useState<number | "" | null>(null);
  const assetId = assetChoice ?? initial.assetId ?? "";
  const threatId = threatChoice ?? threats.find((t) => initial.threatCode && t.code === initial.threatCode)?.id ?? "";
  const [description, setDescription] = useState(initial.description ?? "");
  const [vulnerability, setVulnerability] = useState(initial.vulnerability ?? "");
  const [ownerId, setOwnerId] = useState<number | "">("");
  const [withAssessment, setWithAssessment] = useState(canAssess);
  const [assessment, setAssessment] = useState<AssessmentForm>(emptyAssessment());
  const submit = useSubmit();
  const err = submit.fieldError;

  const asset = assets.find((a) => a.id === assetId);

  const pickAsset = (id: number | "") => {
    setAssetId(id);
    submit.clearField("asset_id");
    const picked = assets.find((a) => a.id === id);
    // Podpowiedź skutku z krytyczności, dopóki RM nie zmienił oceny sam.
    if (picked) setAssessment((a) => ({ ...a, impact: picked.suggested_impact }));
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (assetId === "" || threatId === "") return;
    const payload: RiskCreate = {
      asset_id: assetId,
      threat_id: threatId,
      description: description.trim() || null,
      vulnerability: vulnerability.trim() || null,
      risk_owner_id: canAssignOwner && ownerId !== "" ? ownerId : null,
      assessment: canAssess && withAssessment ? toAssessmentPayload(assessment) : null,
    };
    void submit.run(async () => {
      onCreated(await apiPost<Risk>("/api/v1/risks", payload));
    });
  };

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <FormError error={submit.error} fieldMessages={submit.fieldMessages} />
      {!canAssess && (
        <p className="text-sm text-slate-600">
          Zgłoszenie trafi do Risk Managera, który oceni prawdopodobieństwo i skutek oraz wyznaczy właściciela ryzyka.
        </p>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <Field label="Aktywo" error={err("asset_id")}
          hint={assets.length === 0 ? "Brak aktywów, dla których możesz zgłosić ryzyko." : undefined}>
          {(c) => (
            <select {...c} required value={assetId} onChange={(e) => pickAsset(e.target.value ? Number(e.target.value) : "")}>
              <option value="">— wybierz —</option>
              {assets.map((a) => <option key={a.id} value={a.id}>{a.name} (krytyczność {a.criticality})</option>)}
            </select>
          )}
        </Field>
        <Field label="Zagrożenie" error={err("threat_id")}>
          {(c) => (
            <select {...c} required value={threatId}
              onChange={(e) => { setThreatId(e.target.value ? Number(e.target.value) : ""); submit.clearField("threat_id"); }}>
              <option value="">— wybierz —</option>
              {threats.map((t) => <option key={t.id} value={t.id}>{t.code ? `${t.code} – ` : ""}{t.name}</option>)}
            </select>
          )}
        </Field>
        <Field label="Co może się stać" error={err("description")} className="md:col-span-2">
          {(c) => <textarea {...c} rows={2} maxLength={4000} value={description} onChange={(e) => setDescription(e.target.value)} />}
        </Field>
        <Field label="Podatność (opcjonalnie)" error={err("vulnerability")} className="md:col-span-2">
          {(c) => (
            <input {...c} maxLength={4000} placeholder="np. brak kopii offline"
              value={vulnerability} onChange={(e) => setVulnerability(e.target.value)} />
          )}
        </Field>
        {canAssignOwner && (
          <Field label="Właściciel ryzyka" error={err("risk_owner_id")}>
            {(c) => (
              <select {...c} value={ownerId}
                onChange={(e) => { setOwnerId(e.target.value ? Number(e.target.value) : ""); submit.clearField("risk_owner_id"); }}>
                <option value="">— wyznaczę później —</option>
                {owners.map((p) => <option key={p.id} value={p.id}>{personLabel(p)}</option>)}
              </select>
            )}
          </Field>
        )}
      </div>

      {canAssess && (
        <fieldset className="rounded-lg border border-slate-200 p-4">
          <legend className="px-1 text-sm">
            <label className="flex items-center gap-2 font-medium text-slate-700">
              <input type="checkbox" checked={withAssessment} onChange={(e) => setWithAssessment(e.target.checked)} />
              Oceń od razu
            </label>
          </legend>
          {withAssessment && (
            <AssessmentFields value={assessment} onChange={setAssessment} suggestedImpact={asset?.suggested_impact}
              allowResidual={false} />
          )}
        </fieldset>
      )}

      <FormActions busy={submit.busy} label={canAssess ? "Dodaj ryzyko" : "Zgłoś ryzyko"} onCancel={onCancel}
        disabled={withAssessment && canAssess && !isAssessmentComplete(assessment)} />
    </form>
  );
}
