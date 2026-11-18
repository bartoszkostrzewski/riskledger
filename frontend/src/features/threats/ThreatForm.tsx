import { useState, type FormEvent } from "react";

import { apiPatch, apiPost } from "../../api/client";
import type { Threat, ThreatCreate, ThreatSource, ThreatUpdate } from "../../api/types";
import { Field, FormActions, FormError } from "../../shared/form";
import { THREAT_SOURCE_LABEL } from "../../shared/lib/labels";
import { useSubmit } from "../../shared/lib/useSubmit";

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

/** Dodanie lub edycja zagrożenia w katalogu (Risk Manager). Unikalność kodu i nazwy sprawdza API (409 przy polu). */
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
  const submit = useSubmit();
  const err = submit.fieldError;

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => {
    setForm((f) => ({ ...f, [key]: value }));
    submit.clearField(key);
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const payload = toPayload(form, threat);
    if (threat && Object.keys(payload).length === 0) {
      onCancel();
      return;
    }
    void submit.run(async () => {
      onSaved(threat
        ? await apiPatch<Threat>(`/api/v1/threats/${threat.id}`, payload)
        : await apiPost<Threat>("/api/v1/threats", payload));
    });
  };

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      <FormError error={submit.error} fieldMessages={submit.fieldMessages} />

      <div className="grid gap-4 md:grid-cols-4">
        <Field label="Kod (opcjonalnie)" error={err("code")}>
          {(c) => (
            <input {...c} className={`${c.className} font-mono`} maxLength={30} placeholder="np. TH-21"
              value={form.code} onChange={(e) => set("code", e.target.value)} />
          )}
        </Field>
        <Field label="Nazwa" error={err("name")} className="md:col-span-2">
          {(c) => <input {...c} required minLength={2} maxLength={200} value={form.name} onChange={(e) => set("name", e.target.value)} />}
        </Field>
        <Field label="Źródło" error={err("source")}>
          {(c) => (
            <select {...c} value={form.source} onChange={(e) => set("source", e.target.value as ThreatSource)}>
              {Object.entries(THREAT_SOURCE_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          )}
        </Field>
        <Field label="Opis" error={err("description")} className="md:col-span-4">
          {(c) => <textarea {...c} rows={2} value={form.description} onChange={(e) => set("description", e.target.value)} />}
        </Field>
      </div>

      <FormActions busy={submit.busy} label={threat ? "Zapisz zmiany" : "Dodaj zagrożenie"} onCancel={onCancel} />
    </form>
  );
}
