import { useState, type FormEvent } from "react";

import { apiPatch } from "../../api/client";
import type { Implementation, SoaEntry, SoaEntryUpdate, SoaVersionDetail } from "../../api/types";
import { Field, FormActions, FormError } from "../../shared/form";
import { IMPLEMENTATION_LABEL } from "../../shared/lib/labels";
import { useSubmit } from "../../shared/lib/useSubmit";

/** Edycja pozycji w wersji roboczej (Risk Manager): zastosowanie, stan wdrożenia i uzasadnienie. */
export function SoaEntryEditor({ versionId, entry, onSaved, onCancel }: {
  versionId: number;
  entry: SoaEntry;
  onSaved: (version: SoaVersionDetail) => void;
  onCancel: () => void;
}) {
  const [applicable, setApplicable] = useState(entry.applicable);
  const [implementation, setImplementation] = useState<Implementation | "">(entry.implementation ?? "");
  const [justification, setJustification] = useState(entry.justification ?? "");
  const submit = useSubmit();
  const err = submit.fieldError;
  // Zapis tylko kompletnej pozycji – tak samo liczy kompletność API przy wysyłce do zarządu.
  const missing = [
    ...(applicable && !implementation ? ["stan wdrożenia"] : []),
    ...(!justification.trim() ? [applicable ? "uzasadnienie włączenia" : "uzasadnienie wyłączenia"] : []),
  ];

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const payload: SoaEntryUpdate = {
      applicable,
      // Wyłączona kontrola nie ma stanu wdrożenia (API i tak go wyzeruje).
      implementation: applicable && implementation ? implementation : null,
      justification: justification.trim() || null,
    };
    void submit.run(async () => {
      onSaved(await apiPatch<SoaVersionDetail>(`/api/v1/soa/versions/${versionId}/entries/${entry.control_code}`, payload));
    });
  };

  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <FormError error={submit.error} fieldMessages={submit.fieldMessages} />
      <div className="grid gap-3 md:grid-cols-3">
        <fieldset className="text-sm">
          <legend className="font-medium text-slate-700">Zastosowanie</legend>
          <label className="mt-2 flex items-center gap-2">
            <input type="radio" name="applicable" checked={applicable} onChange={() => setApplicable(true)} />
            Ma zastosowanie
          </label>
          <label className="mt-1 flex items-center gap-2">
            <input type="radio" name="applicable" checked={!applicable} onChange={() => setApplicable(false)} />
            Wyłączona
          </label>
        </fieldset>
        <Field label="Stan wdrożenia" error={err("implementation")}
          hint={applicable ? undefined : "Kontrola wyłączona nie ma stanu wdrożenia."}>
          {(c) => (
            <select {...c} required={applicable} value={applicable ? implementation : ""} disabled={!applicable}
              onChange={(e) => setImplementation(e.target.value as Implementation | "")}>
              <option value="">— wybierz —</option>
              {Object.entries(IMPLEMENTATION_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          )}
        </Field>
        <Field label={applicable ? "Uzasadnienie włączenia" : "Uzasadnienie wyłączenia"} error={err("justification")}
          className="md:col-span-3"
          hint="Norma wymaga uzasadnienia dla każdej kontroli – także włączonej (np. wynik oceny ryzyka, wymaganie prawne, umowa).">
          {(c) => (
            <textarea {...c} required rows={3} maxLength={4000} value={justification}
              onChange={(e) => { setJustification(e.target.value); submit.clearField("justification"); }} />
          )}
        </Field>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <FormActions busy={submit.busy} label="Zapisz pozycję" onCancel={onCancel} disabled={missing.length > 0} />
        {missing.length > 0 && (
          <p role="status" className="rounded-md border border-red-300 bg-red-50 px-3 py-1.5 text-sm font-medium text-red-800">
            Aby zapisać, uzupełnij: {missing.join(", ")}.
          </p>
        )}
      </div>
    </form>
  );
}
