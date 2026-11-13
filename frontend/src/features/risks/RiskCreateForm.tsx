import { useState, type FormEvent } from "react";

import { apiPost } from "../../api/client";
import { useAssets, useThreats, useUserDirectory } from "../../api/hooks";
import type { Risk, RiskCreate } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { personLabel } from "../../shared/lib/labels";
import { buttonClass, inputClass } from "../../shared/ui";
import { AssessmentFields, emptyAssessment, isAssessmentComplete, toAssessmentPayload, type AssessmentForm } from "./AssessmentFields";

/**
 * Zgłoszenie ryzyka (właściciel aktywa) albo rejestracja (Risk Manager). Aktywa na liście według `can.report_risk`,
 * a ocena i właściciel ryzyka tylko, gdy pozwalają na to `abilities`.
 */
export function RiskCreateForm({ onCreated, onCancel }: { onCreated: (risk: Risk) => void; onCancel: () => void }) {
  const user = useCurrentUser();
  const canAssess = !!user.abilities?.assess_risks;
  const canAssignOwner = !!user.abilities?.assign_risk_owner;
  const assets = useAssets().data.filter((a) => a.can?.report_risk);
  const threats = useThreats().data;
  const owners = useUserDirectory().data.filter((p) => p.is_active && p.eligible_for.includes("risk_owner"));

  const [assetId, setAssetId] = useState<number | "">("");
  const [threatId, setThreatId] = useState<number | "">("");
  const [description, setDescription] = useState("");
  const [vulnerability, setVulnerability] = useState("");
  const [ownerId, setOwnerId] = useState<number | "">("");
  const [withAssessment, setWithAssessment] = useState(canAssess);
  const [assessment, setAssessment] = useState<AssessmentForm>(emptyAssessment());
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const asset = assets.find((a) => a.id === assetId);

  const pickAsset = (id: number | "") => {
    setAssetId(id);
    const picked = assets.find((a) => a.id === id);
    // Podpowiedź skutku z krytyczności, dopóki RM nie zmienił oceny sam.
    if (picked) setAssessment((a) => ({ ...a, impact: picked.suggested_impact }));
  };

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (assetId === "" || threatId === "") return;
    setError(null);
    setSaving(true);
    const payload: RiskCreate = {
      asset_id: assetId,
      threat_id: threatId,
      description: description.trim() || null,
      vulnerability: vulnerability.trim() || null,
      risk_owner_id: canAssignOwner && ownerId !== "" ? ownerId : null,
      assessment: canAssess && withAssessment ? toAssessmentPayload(assessment) : null,
    };
    try {
      onCreated(await apiPost<Risk>("/api/v1/risks", payload));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
      {!canAssess && (
        <p className="text-sm text-slate-600">
          Zgłoszenie trafi do Risk Managera, który oceni prawdopodobieństwo i skutek oraz wyznaczy właściciela ryzyka.
        </p>
      )}

      <div className="grid gap-4 md:grid-cols-2">
        <label className="block text-sm">
          <span className="font-medium text-slate-700">Aktywo</span>
          <select className={`mt-1 ${inputClass}`} required value={assetId}
            onChange={(e) => pickAsset(e.target.value ? Number(e.target.value) : "")}>
            <option value="">— wybierz —</option>
            {assets.map((a) => <option key={a.id} value={a.id}>{a.name} (krytyczność {a.criticality})</option>)}
          </select>
          {assets.length === 0 && <span className="mt-1 block text-xs text-slate-500">Brak aktywów, dla których możesz zgłosić ryzyko.</span>}
        </label>
        <label className="block text-sm">
          <span className="font-medium text-slate-700">Zagrożenie</span>
          <select className={`mt-1 ${inputClass}`} required value={threatId}
            onChange={(e) => setThreatId(e.target.value ? Number(e.target.value) : "")}>
            <option value="">— wybierz —</option>
            {threats.map((t) => <option key={t.id} value={t.id}>{t.code ? `${t.code} – ` : ""}{t.name}</option>)}
          </select>
        </label>
        <label className="block text-sm md:col-span-2">
          <span className="font-medium text-slate-700">Co może się stać</span>
          <textarea className={`mt-1 ${inputClass}`} rows={2} maxLength={4000}
            value={description} onChange={(e) => setDescription(e.target.value)} />
        </label>
        <label className="block text-sm md:col-span-2">
          <span className="font-medium text-slate-700">Podatność (opcjonalnie)</span>
          <input className={`mt-1 ${inputClass}`} maxLength={4000} placeholder="np. brak kopii offline"
            value={vulnerability} onChange={(e) => setVulnerability(e.target.value)} />
        </label>
        {canAssignOwner && (
          <label className="block text-sm">
            <span className="font-medium text-slate-700">Właściciel ryzyka</span>
            <select className={`mt-1 ${inputClass}`} value={ownerId}
              onChange={(e) => setOwnerId(e.target.value ? Number(e.target.value) : "")}>
              <option value="">— wyznaczę później —</option>
              {owners.map((p) => <option key={p.id} value={p.id}>{personLabel(p)}</option>)}
            </select>
          </label>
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

      <div className="flex gap-2">
        <button type="submit" disabled={saving || (withAssessment && canAssess && !isAssessmentComplete(assessment))}
          className={buttonClass}>
          {saving ? "Zapisywanie…" : canAssess ? "Dodaj ryzyko" : "Zgłoś ryzyko"}
        </button>
        <button type="button" onClick={onCancel}
          className="rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50">
          Anuluj
        </button>
      </div>
    </form>
  );
}
