import { useState, type FormEvent } from "react";

import { apiPost } from "../../api/client";
import type { SoaVersionDetail } from "../../api/types";
import { Field, FormActions, FormError, useConfirm } from "../../shared/form";
import { useSubmit } from "../../shared/lib/useSubmit";
import { buttonClass } from "../../shared/ui";

/** Wysłanie wersji roboczej do zatwierdzenia (RM). API odrzuca wersję z niekompletnymi pozycjami (409). */
export function SubmitPanel({ version, onDone }: { version: SoaVersionDetail; onDone: (v: SoaVersionDetail) => void }) {
  const [summary, setSummary] = useState("");
  const submit = useSubmit();

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submit.run(async () => {
      onDone(await apiPost<SoaVersionDetail>(`/api/v1/soa/versions/${version.id}/submit`, { change_summary: summary.trim() }));
    });
  };

  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <FormError error={submit.error} fieldMessages={submit.fieldMessages} />
      {version.counts.incomplete > 0 && (
        <p className="text-sm text-amber-800">
          Do uzupełnienia: {version.counts.incomplete} pozycji (uzasadnienie, a dla stosowanych kontroli także stan wdrożenia).
          Pomoże filtr „Tylko niekompletne”.
        </p>
      )}
      <Field label="Co zmieniono (dla zarządu)" error={submit.fieldError("change_summary")}>
        {(c) => (
          <textarea {...c} rows={2} required minLength={5} maxLength={4000} value={summary}
            placeholder="np. Wyłączono kontrole fizyczne po przejściu na pracę zdalną"
            onChange={(e) => { setSummary(e.target.value); submit.clearField("change_summary"); }} />
        )}
      </Field>
      <FormActions busy={submit.busy} label="Wyślij do zatwierdzenia" disabled={version.counts.incomplete > 0} />
    </form>
  );
}

/** Decyzja zarządu: zatwierdzenie (uwagi opcjonalne) albo odrzucenie (uzasadnienie wymagane). */
export function DecisionPanel({ version, onDone }: { version: SoaVersionDetail; onDone: (v: SoaVersionDetail) => void }) {
  const [note, setNote] = useState("");
  const submit = useSubmit();
  const { confirm, dialog } = useConfirm();

  const decide = async (approve: boolean) => {
    if (approve && !await confirm({
      title: "Zatwierdzić deklarację stosowania?",
      message: "Wersja dostanie numer i zacznie obowiązywać. Zatwierdzonej wersji nie da się zmienić – zmiany wymagają nowej wersji.",
      confirmLabel: "Zatwierdź",
    })) return;
    await submit.run(async () => {
      onDone(await apiPost<SoaVersionDetail>(`/api/v1/soa/versions/${version.id}/${approve ? "approve" : "reject"}`,
        { note: note.trim() || null }));
    });
  };

  return (
    <div className="space-y-3">
      {dialog}
      <FormError error={submit.error} fieldMessages={submit.fieldMessages} />
      {version.change_summary && (
        <p className="text-sm"><span className="text-slate-600">Zmiany według Risk Managera:</span> {version.change_summary}</p>
      )}
      <Field label="Uwagi zarządu" error={submit.fieldError("note")} hint="Przy odrzuceniu wymagane: co trzeba poprawić.">
        {(c) => <textarea {...c} rows={2} maxLength={4000} value={note} onChange={(e) => { setNote(e.target.value); submit.clearField("note"); }} />}
      </Field>
      <div className="flex gap-2">
        {version.can?.approve && (
          <button type="button" className={buttonClass} disabled={submit.busy} onClick={() => decide(true)}>Zatwierdź</button>
        )}
        {version.can?.reject && (
          <button type="button" disabled={submit.busy} onClick={() => decide(false)}
            className="rounded-md border border-red-300 px-3 py-2 text-sm text-red-800 hover:bg-red-50 disabled:opacity-60">
            Odrzuć
          </button>
        )}
      </div>
    </div>
  );
}
