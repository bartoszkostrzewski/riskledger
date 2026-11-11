import { useState, type FormEvent } from "react";

import { apiPatch, apiPost } from "../../api/client";
import type { Threat, ThreatCreate, ThreatSource, ThreatUpdate } from "../../api/types";
import { THREAT_SOURCE_LABEL } from "../../shared/lib/labels";
import { buttonClass, inputClass } from "../../shared/ui";

interface FormState {
  code: string;
  name: string;
  description: string;
  source: ThreatSource;
}

/** Puste pola tekstowe wysyłamy jako null, a przy edycji tylko to, co się zmieniło (PATCH). */
function toPayload(form: FormState, threat: Threat | null): ThreatCreate | ThreatUpdate {
  const full: ThreatCreate = {
    code: form.code.trim() || null,
    name: form.name.trim(),
    description: form.description.trim() || null,
    source: form.source,
  };
  if (!threat) return full;
  return Object.fromEntries(
    Object.entries(full).filter(([key, value]) => threat[key as keyof Threat] !== value),
  ) as ThreatUpdate;
}

/** Dodanie lub edycja zagrożenia w katalogu (Risk Manager). Unikalność kodu i nazwy sprawdza API (409). */
export function ThreatForm({ threat, onSaved, onCancel }: {
  threat: Threat | null;
  onSaved: (threat: Threat) => void;
  onCancel: () => void;
}) {
  const [form, setForm] = useState<FormState>({
    code: threat?.code ?? "",
    name: threat?.name ?? "",
    description: threat?.description ?? "",
    source: threat?.source ?? "human_deliberate",
  });
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setForm((f) => ({ ...f, [key]: value }));

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const payload = toPayload(form, threat);
    if (threat && Object.keys(payload).length === 0) {
      onCancel();
      return;
    }
    setSaving(true);
    try {
      onSaved(threat
        ? await apiPatch<Threat>(`/api/v1/threats/${threat.id}`, payload)
        : await apiPost<Threat>("/api/v1/threats", payload));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}

      <div className="grid gap-4 md:grid-cols-4">
        <label className="block text-sm">
          <span className="font-medium text-slate-700">Kod (opcjonalnie)</span>
          <input className={`mt-1 ${inputClass} font-mono`} maxLength={30} placeholder="np. TH-21"
            value={form.code} onChange={(e) => set("code", e.target.value)} />
        </label>
        <label className="block text-sm md:col-span-2">
          <span className="font-medium text-slate-700">Nazwa</span>
          <input className={`mt-1 ${inputClass}`} required minLength={2} maxLength={200}
            value={form.name} onChange={(e) => set("name", e.target.value)} />
        </label>
        <label className="block text-sm">
          <span className="font-medium text-slate-700">Źródło</span>
          <select className={`mt-1 ${inputClass}`} value={form.source} onChange={(e) => set("source", e.target.value as ThreatSource)}>
            {Object.entries(THREAT_SOURCE_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="block text-sm md:col-span-4">
          <span className="font-medium text-slate-700">Opis</span>
          <textarea className={`mt-1 ${inputClass}`} rows={2}
            value={form.description} onChange={(e) => set("description", e.target.value)} />
        </label>
      </div>

      <div className="flex gap-2">
        <button type="submit" disabled={saving} className={buttonClass}>
          {saving ? "Zapisywanie…" : threat ? "Zapisz zmiany" : "Dodaj zagrożenie"}
        </button>
        <button type="button" onClick={onCancel}
          className="rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50">
          Anuluj
        </button>
      </div>
    </form>
  );
}
