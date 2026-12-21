import { Fragment, useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router";

import { apiPost } from "../../api/client";
import { useAnnexAControls, useAssets, useFindings, useRisks, useUserDirectory } from "../../api/hooks";
import type { Finding, FindingClassification, FindingCreate } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import {
  FINDING_CLASSIFICATION_LABEL, FINDING_CLASSIFICATION_STYLE, FINDING_STATUS_LABEL, formatDate, formatDateTime,
  personLabel,
} from "../../shared/lib/labels";
import { Field, FormActions, FormError } from "../../shared/form";
import { ListView, useListView } from "../../shared/ListView";
import { useSubmit } from "../../shared/lib/useSubmit";
import { Badge, buttonClass, Card, ExpandButton, inputClass, PageHeader, RelationBadge, Table, td } from "../../shared/ui";

/** Wspólna obsługa akcji: blokada podwójnego wysłania, błędy (także przy polach) i odświeżenie. */
function useAction(onDone: () => void) {
  const submit = useSubmit();
  const run = (path: string, body: unknown) => submit.run(async () => {
    await apiPost(path, body);
    onDone();
  });
  return { ...submit, run };
}

function ErrorNote({ error }: { error: string | null }) {
  return error ? <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p> : null;
}

/** Nowe ustalenie (audytor): klasyfikacja i opcjonalne powiązania z aktywem, ryzykiem, kontrolą Annex A. */
function FindingForm({ onSaved, onCancel }: { onSaved: () => void; onCancel: () => void }) {
  const assets = useAssets(true).data;
  const risks = useRisks().data;
  const controls = useAnnexAControls().data;
  const [form, setForm] = useState({ title: "", description: "", classification: "minor_nonconformity" as FindingClassification,
    asset_id: "", risk_id: "", annex_a_control: "" });
  const action = useAction(onSaved);
  const err = action.fieldError;
  const set = (key: keyof typeof form, value: string) => {
    setForm((f) => ({ ...f, [key]: value }));
    action.clearField(key);
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    const payload: FindingCreate = {
      title: form.title.trim(), description: form.description.trim(), classification: form.classification,
      asset_id: form.asset_id ? Number(form.asset_id) : null, risk_id: form.risk_id ? Number(form.risk_id) : null,
      annex_a_control: form.annex_a_control || null,
    };
    void action.run("/api/v1/findings", payload);
  };

  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <FormError error={action.error} fieldMessages={action.fieldMessages} />
      <div className="grid gap-3 md:grid-cols-2">
        <Field label="Tytuł" error={err("title")} className="md:col-span-2">
          {(c) => <input {...c} required minLength={3} maxLength={200} value={form.title} onChange={(e) => set("title", e.target.value)} />}
        </Field>
        <Field label="Opis (stan stwierdzony, wymaganie, dowód)" error={err("description")} className="md:col-span-2">
          {(c) => (
            <textarea {...c} rows={3} required minLength={10} maxLength={4000} value={form.description}
              onChange={(e) => set("description", e.target.value)} />
          )}
        </Field>
        <Field label="Klasyfikacja" error={err("classification")}>
          {(c) => (
            <select {...c} value={form.classification} onChange={(e) => set("classification", e.target.value)}>
              {Object.entries(FINDING_CLASSIFICATION_LABEL).map(([v, label]) => <option key={v} value={v}>{label}</option>)}
            </select>
          )}
        </Field>
        <Field label="Kontrola Annex A (opcjonalnie)" error={err("annex_a_control")}>
          {(c) => (
            <select {...c} value={form.annex_a_control} onChange={(e) => set("annex_a_control", e.target.value)}>
              <option value="">—</option>
              {controls.map((ctl) => <option key={ctl.code} value={ctl.code}>{ctl.code} – {ctl.title}</option>)}
            </select>
          )}
        </Field>
        <Field label="Aktywo (opcjonalnie)" error={err("asset_id")}>
          {(c) => (
            <select {...c} value={form.asset_id} onChange={(e) => set("asset_id", e.target.value)}>
              <option value="">—</option>
              {assets.map((a) => <option key={a.id} value={a.id}>{a.name}{a.archived_at ? " (archiwum)" : ""}</option>)}
            </select>
          )}
        </Field>
        <Field label="Ryzyko (opcjonalnie)" error={err("risk_id")}>
          {(c) => (
            <select {...c} value={form.risk_id} onChange={(e) => set("risk_id", e.target.value)}>
              <option value="">—</option>
              {risks.map((r) => <option key={r.id} value={r.id}>{r.asset_name} – {r.threat_name}</option>)}
            </select>
          )}
        </Field>
      </div>
      <FormActions busy={action.busy} label="Zgłoś ustalenie" onCancel={onCancel} />
    </form>
  );
}

/** Akcje według `can`: RM planuje działanie, odpowiedzialny zgłasza wykonanie, inny audytor zamyka albo odrzuca. */
function FindingActions({ f, onDone }: { f: Finding; onDone: () => void }) {
  const can = f.can ?? {};
  // Odpowiedzialny według `eligible_for` (wykonawca zadania); obecny zostaje na liście.
  const people = useUserDirectory().data.filter((p) => (p.is_active && p.eligible_for.includes("assignee")) || p.id === f.action_owner_id);
  const [action, setAction] = useState(f.corrective_action ?? "");
  const [ownerId, setOwnerId] = useState<number | "">(f.action_owner_id ?? "");
  const [due, setDue] = useState(f.action_due_date ?? "");
  const [text, setText] = useState("");
  const { busy, error, run } = useAction(onDone);
  const base = `/api/v1/findings/${f.id}`;

  if (!can.plan && !can.report && !can.close && !can.reject) return null;
  return (
    <div className="space-y-3">
      <ErrorNote error={error} />
      {can.plan && (
        <div className="space-y-2 rounded-md border border-slate-200 bg-white p-3">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Działanie korygujące</p>
          <textarea className={`${inputClass} text-sm`} rows={2} maxLength={4000} value={action} onChange={(e) => setAction(e.target.value)}
            placeholder="Co trzeba zrobić, żeby usunąć przyczynę" />
          <div className="flex flex-wrap gap-2">
            <select className={`${inputClass} w-auto min-w-56`} value={ownerId} onChange={(e) => setOwnerId(e.target.value ? Number(e.target.value) : "")}>
              <option value="">— odpowiedzialny —</option>
              {people.map((p) => <option key={p.id} value={p.id}>{personLabel(p)}</option>)}
            </select>
            <input type="date" className={`${inputClass} w-44`} value={due} onChange={(e) => setDue(e.target.value)} />
            <button type="button" disabled={busy || action.trim().length < 10 || ownerId === ""} className={buttonClass}
              onClick={() => run(`${base}/action`, { corrective_action: action, action_owner_id: ownerId, action_due_date: due || null })}>
              {f.corrective_action ? "Zmień działanie" : "Wyznacz działanie"}
            </button>
          </div>
        </div>
      )}
      {can.report && (
        <div className="space-y-2">
          <textarea className={`${inputClass} text-sm`} rows={2} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)}
            placeholder="Co zrobiono i gdzie jest dowód" />
          <button type="button" disabled={busy || text.trim().length < 5} className={buttonClass}
            onClick={() => run(`${base}/done`, { response: text })}>Zgłoś wykonanie</button>
        </div>
      )}
      {(can.close || can.reject) && (
        <div className="space-y-2">
          <textarea className={`${inputClass} text-sm`} rows={2} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)}
            placeholder="Komentarz (wymagany przy odrzuceniu)" />
          <div className="flex gap-2">
            {can.close && <button type="button" disabled={busy} className={buttonClass}
              onClick={() => run(`${base}/close`, { note: text.trim() || null })}>Zamknij ustalenie</button>}
            {can.reject && <button type="button" disabled={busy || text.trim().length < 5}
              className="rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              onClick={() => run(`${base}/reject`, { note: text })}>Odrzuć wykonanie</button>}
          </div>
        </div>
      )}
    </div>
  );
}

function FindingDetails({ f, onDone }: { f: Finding; onDone: () => void }) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <div className="space-y-2 text-sm">
        {f.conflict_of_interest && (
          <p role="alert" className="rounded-md bg-amber-100 px-3 py-2 text-xs text-amber-900">{f.conflict_of_interest} – rozważ przekazanie ustalenia innemu audytorowi.</p>
        )}
        {f.status === "action_done" && f.my_relation?.includes("reporter") && !f.can?.close && (
          <p className="rounded-md bg-sky-50 px-3 py-2 text-xs text-sky-900">
            Zgłosiłeś to ustalenie, więc wykonanie zweryfikuje i zamknie inny audytor.
          </p>
        )}
        <p className="whitespace-pre-line text-slate-700">{f.description}</p>
        <p className="text-xs text-slate-500">
          {f.asset_name && <>Aktywo: {f.asset_name} · </>}
          {f.risk_id && <>Ryzyko: <Link to={`/risks/${f.risk_id}`} className="underline">{f.risk_label}</Link> · </>}
          {f.annex_a_control && <>Kontrola: <span className="font-mono">{f.annex_a_control}</span> {f.annex_a_title} · </>}
          zgłoszone przez: {f.reported_by_name}, {formatDateTime(f.reported_at)}
        </p>
        {f.corrective_action && (
          <div className="rounded-md bg-white p-3">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Działanie korygujące</p>
            <p>{f.corrective_action}</p>
            <p className="text-xs text-slate-500">Odpowiada: {f.action_owner_name ?? "—"}{f.action_due_date && `, termin ${formatDate(f.action_due_date)}`}
              {f.overdue && <Badge className="ml-2 bg-red-100 text-red-800 ring-red-600/20">po terminie</Badge>}</p>
          </div>
        )}
        {f.response && (
          <p className="text-xs text-slate-600">
            Wykonanie: „{f.response}” – {f.response_by_name}{f.response_on_behalf_of_name && ` (w zastępstwie: ${f.response_on_behalf_of_name})`}
            {f.response_at && `, ${formatDateTime(f.response_at)}`}
          </p>
        )}
        {f.review_note && f.status !== "closed" && <p className="text-xs text-amber-800">Odrzucone przez audytora: „{f.review_note}”</p>}
        {f.closed_at && <p className="text-xs text-slate-600">Zamknięte: {f.closed_by_name}, {formatDateTime(f.closed_at)}{f.close_note && ` – „${f.close_note}”`}</p>}
      </div>
      <FindingActions f={f} onDone={onDone} />
    </div>
  );
}

/** Rejestr ustaleń audytowych (ISO 27001 9.2, 10.2). Zamyka audytor inny niż zgłaszający – bez wyjątku. */
export default function FindingsPage() {
  const user = useCurrentUser();
  const findings = useFindings();
  const [creating, setCreating] = useState(false);
  // `?open=<id>` z panelu pracownika: od razu rozwija wskazane ustalenie.
  const [params] = useSearchParams();
  const linked = Number(params.get("open")) || null;
  const [open, setOpen] = useState<number | null>(linked);
  const [onlyOpen, setOnlyOpen] = useState(true);
  const visible = findings.data.filter((f) => !onlyOpen || f.status !== "closed" || f.id === linked);
  // Ustalenie z linku (np. z panelu pracownika) na górze, żeby nie schowało się pod „Pokaż więcej”.
  const ordered = linked ? [...visible.filter((f) => f.id === linked), ...visible.filter((f) => f.id !== linked)] : visible;
  const view = useListView(ordered, (f) => [f.title, f.description, f.action_owner_name, f.reported_by_name, f.asset_name,
    f.annex_a_control, FINDING_CLASSIFICATION_LABEL[f.classification], FINDING_STATUS_LABEL[f.status]]);
  // Zamyka audytor inny niż zgłaszający, więc przy jednym aktywnym audytorze ustaleń nie da się zamknąć.
  const directory = useUserDirectory();
  const auditors = directory.data.filter((p) => p.role === "auditor" && p.is_active).length;
  const showAuditorNote = !directory.loading && !directory.error && auditors < 2
    && ["auditor", "risk_manager", "board"].includes(user.role);

  return (
    <>
      <PageHeader title="Ustalenia audytowe" subtitle="Niezgodności, obserwacje i działania korygujące; zamyka audytor inny niż zgłaszający" />
      {showAuditorNote && (
        <div role="status" className="mb-6 rounded-md border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <p className="font-medium">
            Do kontroli ustaleń potrzebni są co najmniej dwaj aktywni audytorzy, a w systemie {auditors === 1 ? "jest jeden" : "nie ma żadnego"}.
          </p>
          <p className="mt-1">
            Ustalenie zamyka audytor inny niż ten, który je zgłosił, bez wyjątku, więc teraz nie da się zamknąć żadnego
            ustalenia. Nadaj rolę Audytor drugiej osobie, np. audytorowi zewnętrznemu: wniosek o rolę składa administrator,
            a zatwierdza zarząd.
          </p>
        </div>
      )}
      {creating && (
        <div className="mb-6">
          <Card title="Nowe ustalenie">
            <FindingForm onCancel={() => setCreating(false)} onSaved={() => { setCreating(false); findings.reload(); }} />
          </Card>
        </div>
      )}
      <Card title={`Ustalenia (${visible.length})`}
        action={user.abilities?.create_finding && !creating && (
          <button type="button" className={buttonClass} onClick={() => setCreating(true)}>Nowe ustalenie</button>
        )}>
        <label className="mb-3 flex items-center gap-2 text-sm">
          <input type="checkbox" checked={onlyOpen} onChange={(e) => setOnlyOpen(e.target.checked)} /> Tylko niezamknięte
        </label>
        {findings.error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{findings.error}</p>}
        <ListView view={view} placeholder="Tytuł, opis, osoba, aktywo lub kontrola">
        <Table head={["Ustalenie", "Klasyfikacja", "Odpowiada", "Status"]} empty={view.visible.length === 0}>
          {view.visible.map((f) => (
            <Fragment key={f.id}>
              <tr className="hover:bg-slate-50">
                <td className={td}>
                  <ExpandButton expanded={open === f.id} onToggle={() => setOpen(open === f.id ? null : f.id)}>{f.title}</ExpandButton>
                  <RelationBadge relation={f.my_relation?.filter((r) => r !== "reporter")} />
                  {f.conflict_of_interest && <Badge className="ml-2 bg-amber-100 text-amber-900 ring-amber-600/30">konflikt interesów</Badge>}
                </td>
                <td className={td}><Badge className={FINDING_CLASSIFICATION_STYLE[f.classification]}>{FINDING_CLASSIFICATION_LABEL[f.classification]}</Badge></td>
                <td className={td}>{f.action_owner_name ?? <span className="text-slate-500">—</span>}</td>
                <td className={`${td} text-sm`}>
                  {FINDING_STATUS_LABEL[f.status]}
                  {f.overdue && <Badge className="ml-1 bg-red-100 text-red-800 ring-red-600/20">po terminie</Badge>}
                </td>
              </tr>
              {open === f.id && (
                <tr>
                  <td colSpan={4} className="bg-slate-50 px-5 py-4"><FindingDetails f={f} onDone={findings.reload} /></td>
                </tr>
              )}
            </Fragment>
          ))}
        </Table>
        </ListView>
      </Card>
    </>
  );
}
