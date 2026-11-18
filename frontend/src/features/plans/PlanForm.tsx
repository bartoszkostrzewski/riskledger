import { useState, type FormEvent } from "react";

import { apiPatch, apiPost } from "../../api/client";
import { useAnnexAControls, useUserDirectory } from "../../api/hooks";
import type { AnnexAControl, MitigationPlan, PlanCreate, PlanUpdate } from "../../api/types";
import { personLabel } from "../../shared/lib/labels";
import { Field, FormActions, FormError, type FieldControl } from "../../shared/form";
import { useSubmit } from "../../shared/lib/useSubmit";

interface FormState {
  title: string;
  description: string;
  annex_a_control: string;
  responsible_id: number | "";
  due_date: string;
}

const THEME_LABEL: Record<string, string> = {
  Organizational: "A.5 Organizacyjne",
  People: "A.6 Ludzie",
  Physical: "A.7 Fizyczne",
  Technological: "A.8 Technologiczne",
};

function toPayload(form: FormState): PlanCreate {
  return {
    title: form.title.trim(),
    description: form.description.trim() || null,
    annex_a_control: form.annex_a_control || null,
    responsible_id: form.responsible_id === "" ? null : form.responsible_id,
    due_date: form.due_date || null,
  };
}

/** Lista kontroli w grupach według tematów normy (A.5–A.8). */
function ControlSelect({ control, value, onChange, controls }: {
  control: FieldControl; value: string; onChange: (v: string) => void; controls: AnnexAControl[];
}) {
  const themes = [...new Set(controls.map((c) => c.theme))];
  return (
    <select {...control} value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">— bez kontroli —</option>
      {themes.map((theme) => (
        <optgroup key={theme} label={THEME_LABEL[theme] ?? theme}>
          {controls.filter((c) => c.theme === theme).map((c) => (
            <option key={c.code} value={c.code}>{c.code} – {c.title}</option>
          ))}
        </optgroup>
      ))}
    </select>
  );
}

/** Nowe zadanie dla ryzyka albo edycja istniejącego (Risk Manager). Przy edycji PATCH wysyła tylko zmiany. */
export function PlanForm({ riskId, plan, onSaved, onCancel }: {
  riskId: number;
  plan?: MitigationPlan;
  onSaved: () => void;
  onCancel: () => void;
}) {
  const controls = useAnnexAControls().data;
  // Wykonawcy według `eligible_for` z API; obecny zostaje na liście, nawet jeśli konto jest nieaktywne.
  const people = useUserDirectory().data.filter(
    (p) => (p.is_active && p.eligible_for.includes("assignee")) || p.id === plan?.responsible_id,
  );
  const [form, setForm] = useState<FormState>({
    title: plan?.title ?? "",
    description: plan?.description ?? "",
    annex_a_control: plan?.annex_a_control ?? "",
    responsible_id: plan?.responsible_id ?? "",
    due_date: plan?.due_date ?? "",
  });
  const submit = useSubmit();
  const err = submit.fieldError;
  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => {
    setForm((f) => ({ ...f, [key]: value }));
    submit.clearField(key);
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const payload = toPayload(form);
    const body: PlanCreate | PlanUpdate = plan
      ? Object.fromEntries(Object.entries(payload).filter(([k, v]) => plan[k as keyof MitigationPlan] !== v))
      : payload;
    if (plan && Object.keys(body).length === 0) {
      onCancel();
      return;
    }
    void submit.run(async () => {
      if (plan) await apiPatch(`/api/v1/plans/${plan.id}`, body);
      else await apiPost(`/api/v1/risks/${riskId}/plans`, body);
      onSaved();
    });
  };

  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <FormError error={submit.error} fieldMessages={submit.fieldMessages} />
      <div className="grid gap-3 md:grid-cols-2">
        <Field label="Zadanie" error={err("title")} className="md:col-span-2">
          {(c) => (
            <input {...c} required minLength={3} maxLength={200} placeholder="np. Kopie zapasowe offline 3-2-1"
              value={form.title} onChange={(e) => set("title", e.target.value)} />
          )}
        </Field>
        <Field label="Kontrola ISO/IEC 27001:2022 (Annex A)" error={err("annex_a_control")} className="md:col-span-2">
          {(c) => <ControlSelect control={c} value={form.annex_a_control} onChange={(v) => set("annex_a_control", v)} controls={controls} />}
        </Field>
        <Field label="Wykonawca" error={err("responsible_id")}>
          {(c) => (
            <select {...c} value={form.responsible_id} onChange={(e) => set("responsible_id", e.target.value ? Number(e.target.value) : "")}>
              <option value="">— wyznaczę później —</option>
              {people.map((p) => <option key={p.id} value={p.id}>{personLabel(p)}{p.is_active ? "" : " (nieaktywne)"}</option>)}
            </select>
          )}
        </Field>
        <Field label="Termin" error={err("due_date")}>
          {(c) => <input {...c} type="date" value={form.due_date} onChange={(e) => set("due_date", e.target.value)} />}
        </Field>
        <Field label="Opis (opcjonalnie)" error={err("description")} className="md:col-span-2">
          {(c) => <textarea {...c} rows={2} maxLength={4000} value={form.description} onChange={(e) => set("description", e.target.value)} />}
        </Field>
      </div>
      <FormActions busy={submit.busy} label={plan ? "Zapisz" : "Dodaj zadanie"} onCancel={onCancel} />
    </form>
  );
}
