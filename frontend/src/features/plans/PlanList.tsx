import { Fragment, useState } from "react";
import { Link } from "react-router";

import { apiPost } from "../../api/client";
import { usePlanSubmissions } from "../../api/hooks";
import type { MitigationPlan, PlanSort } from "../../api/types";
import { formatDate, formatDateTime, PLAN_STATUS_LABEL, PLAN_STATUS_STYLE } from "../../shared/lib/labels";
import {
  Badge, buttonClass, type Column, ExpandButton, inputClass, RelationBadge, smallButtonClass, Table, td,
} from "../../shared/ui";
import { LIST_PAGE, ListView, useListView } from "../../shared/ListView";
import { PlanForm } from "./PlanForm";

/** Zadanie niezakończone: ani zweryfikowane, ani anulowane. */
export const isOpenPlan = (p: MitigationPlan) => p.status !== "verified" && p.status !== "cancelled";

const DECISION_LABEL = { verified: "Zweryfikowane", rejected: "Odrzucone" } as const;

/** Zgłoszenia wykonania z decyzjami (najnowsze pierwsze). */
function SubmissionHistory({ planId }: { planId: number }) {
  const history = usePlanSubmissions(planId);
  if (!history.loading && history.data.length === 0) return <p className="text-xs text-slate-500">Brak zgłoszeń wykonania.</p>;
  return (
    <ol className="space-y-2">
      {history.data.map((s) => (
        <li key={s.id} className="rounded-md border border-slate-200 bg-white p-3 text-sm">
          <p className="text-xs text-slate-500">
            {s.submitted_by_name}{s.on_behalf_of_name && ` (w zastępstwie: ${s.on_behalf_of_name})`}, {formatDateTime(s.submitted_at)}
          </p>
          <p className="mt-1 whitespace-pre-line">{s.evidence}</p>
          {s.decision ? (
            <p className="mt-2 text-xs">
              <Badge className={PLAN_STATUS_STYLE[s.decision]}>{DECISION_LABEL[s.decision]}</Badge>{" "}
              {s.decided_by_name}{s.decided_at && `, ${formatDateTime(s.decided_at)}`}
              {s.decision_note && <span className="block text-slate-600">„{s.decision_note}”</span>}
              {s.exception && <Badge className="mt-1 bg-amber-100 text-amber-900 ring-amber-600/30">wyjątek: bez niezależnej weryfikacji</Badge>}
            </p>
          ) : <p className="mt-2 text-xs text-violet-700">Czeka na weryfikację</p>}
        </li>
      ))}
    </ol>
  );
}

/** Anulowanie niezakończonego zadania przez Risk Managera (`can.cancel`), z wymaganym uzasadnieniem. */
function CancelAction({ plan, onChanged }: { plan: MitigationPlan; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (!plan.can?.cancel) return null;
  if (!open) return <button type="button" className={smallButtonClass} onClick={() => setOpen(true)}>Anuluj zadanie</button>;

  const cancel = async () => {
    setBusy(true);
    setError(null);
    try {
      await apiPost(`/api/v1/plans/${plan.id}/cancel`, { reason });
      onChanged();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-2 rounded-md border border-slate-200 bg-white p-3">
      {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
      <textarea className={`${inputClass} text-sm`} rows={2} maxLength={4000} value={reason} onChange={(e) => setReason(e.target.value)}
        placeholder="Dlaczego zadanie nie będzie realizowane (wymagane)" />
      <p className="text-xs text-slate-500">Anulowane zadanie zostaje w historii i nie liczy się do postępu ani do zamknięcia ryzyka.</p>
      <div className="flex gap-2">
        <button type="button" disabled={busy || reason.trim().length < 10} className={buttonClass} onClick={cancel}>Anuluj zadanie</button>
        <button type="button" className={smallButtonClass} onClick={() => setOpen(false)}>Wróć</button>
      </div>
    </div>
  );
}

/** Akcje według `can` z API: wykonawca rozpoczyna i zgłasza, Risk Manager weryfikuje albo odrzuca. */
function PlanActions({ plan, onChanged }: { plan: MitigationPlan; onChanged: () => void }) {
  const can = plan.can ?? {};
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (path: string, body?: unknown) => {
    setBusy(true);
    setError(null);
    try {
      await apiPost(`/api/v1/plans/${plan.id}/${path}`, body ?? {});
      setText("");
      onChanged();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  if (!can.start && !can.submit && !can.verify && !can.reject) return null;
  return (
    <div className="space-y-2">
      {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
      {can.start && plan.status !== "in_progress" && (
        <button type="button" disabled={busy} className={smallButtonClass} onClick={() => run("start")}>Rozpocznij</button>
      )}
      {can.submit && (
        <div className="space-y-2">
          <textarea className={`${inputClass} text-sm`} rows={2} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)}
            placeholder="Co zostało zrobione i gdzie jest dowód (np. link do raportu, numer zgłoszenia)" />
          <button type="button" disabled={busy || text.trim().length < 5} className={buttonClass}
            onClick={() => run("submissions", { evidence: text })}>Zgłoś wykonanie</button>
        </div>
      )}
      {(can.verify || can.reject) && (
        <div className="space-y-2">
          <textarea className={`${inputClass} text-sm`} rows={2} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)}
            placeholder="Komentarz (wymagany przy odrzuceniu)" />
          <div className="flex gap-2">
            {can.verify && <button type="button" disabled={busy} className={buttonClass}
              onClick={() => run("verify", { note: text.trim() || null })}>Potwierdź wykonanie</button>}
            {can.reject && <button type="button" disabled={busy || text.trim().length < 5}
              className="rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              onClick={() => run("reject", { note: text })}>Odrzuć</button>}
          </div>
        </div>
      )}
    </div>
  );
}

/**
 * Tabela zadań z rozwijanymi szczegółami: akcje, edycja (RM) i historia zgłoszeń.
 * `showRisk` dodaje kolumnę ryzyka (lista wszystkich planów); w szczegółach ryzyka jest zbędna.
 */
export function PlanList({ plans, onChanged, showRisk = false, empty = "Brak zadań", sort, onSort }: {
  plans: MitigationPlan[];
  onChanged: () => void;
  showRisk?: boolean;
  empty?: string;
  /** Sortowanie w API (lista wszystkich planów); bez `onSort` nagłówki są zwykłym tekstem. */
  sort?: PlanSort;
  onSort?: (sort: PlanSort) => void;
}) {
  const [open, setOpen] = useState<number | null>(null);
  const [editing, setEditing] = useState<number | null>(null);
  const head: Column[] = [{ label: "Zadanie", sort: "title" }, ...(showRisk ? [{ label: "Ryzyko", sort: "asset" }] : []),
    "Kontrola", { label: "Wykonawca", sort: "responsible" }, { label: "Termin", sort: "due_date" },
    { label: "Status", sort: "status" }];
  const changed = () => {
    setEditing(null);
    onChanged();
  };
  // Lista wszystkich planów (z `onSort`) ma stronicowanie w API – tu zwijamy tylko krótsze listy w panelach.
  const view = useListView(plans, (p) => [p.title, p.asset_name, p.threat_name, p.annex_a_control, p.responsible_name,
    PLAN_STATUS_LABEL[p.status]], onSort ? Number.MAX_SAFE_INTEGER : LIST_PAGE);

  if (plans.length === 0) return <p className="py-4 text-center text-sm text-slate-500">{empty}</p>;
  return (
    <ListView view={view} placeholder="Zadanie, aktywo, kontrola lub wykonawca" onCollapse={() => setOpen(null)}>
    <Table head={head} sort={sort} onSort={onSort && ((s) => onSort(s as PlanSort))} empty={view.visible.length === 0}>
      {view.visible.map((p) => (
        <Fragment key={p.id}>
          <tr className="hover:bg-slate-50">
            <td className={td}>
              <ExpandButton expanded={open === p.id} onToggle={() => setOpen(open === p.id ? null : p.id)}>{p.title}</ExpandButton>
              <RelationBadge relation={p.my_relation?.filter((r) => r === "assignee")} />
            </td>
            {showRisk && (
              <td className={`${td} text-slate-600`} onClick={(e) => e.stopPropagation()}>
                <Link to={`/risks/${p.risk_id}`} className="hover:underline">{p.asset_name}</Link>
                <span className="block text-xs text-slate-500">{p.threat_name}</span>
              </td>
            )}
            <td className={`${td} font-mono text-xs`} title={p.annex_a_title ?? undefined}>{p.annex_a_control ?? "—"}</td>
            <td className={td}>{p.responsible_name ?? <span className="text-amber-700">brak</span>}</td>
            <td className={`${td} whitespace-nowrap ${p.overdue ? "font-medium text-red-700" : ""}`}>
              {formatDate(p.due_date)}{p.overdue && " ⚠"}
            </td>
            <td className={td}>
              <Badge className={PLAN_STATUS_STYLE[p.status]}>{PLAN_STATUS_LABEL[p.status]}</Badge>
              {p.overdue && <Badge className="ml-1 bg-red-100 text-red-800 ring-red-600/20">po terminie</Badge>}
              {p.verification_exception && <Badge className="ml-1 bg-amber-100 text-amber-900 ring-amber-600/30">wyjątek</Badge>}
            </td>
          </tr>
          {open === p.id && (
            <tr>
              <td colSpan={head.length} className="bg-slate-50 px-5 py-4">
                {editing === p.id ? (
                  <PlanForm riskId={p.risk_id} plan={p} onSaved={changed} onCancel={() => setEditing(null)} />
                ) : (
                  <div className="grid gap-4 lg:grid-cols-2">
                    <div className="space-y-3 text-sm">
                      {p.annex_a_control && <p><span className="font-mono">{p.annex_a_control}</span> – {p.annex_a_title}</p>}
                      {p.description && <p className="whitespace-pre-line text-slate-700">{p.description}</p>}
                      <p className="text-xs text-slate-500">
                        Utworzył: {p.created_by_name ?? "—"}, {formatDateTime(p.created_at)}
                        {p.completed_at && ` · zweryfikowane ${formatDate(p.completed_at)}`}
                      </p>
                      {p.status === "cancelled" && (
                        <p className="rounded-md bg-slate-100 px-3 py-2 text-xs text-slate-700">
                          Anulowane przez: {p.cancelled_by_name ?? "—"}{p.cancelled_at && `, ${formatDateTime(p.cancelled_at)}`}
                          {p.cancel_reason && <span className="block">„{p.cancel_reason}”</span>}
                        </p>
                      )}
                      {p.can?.edit && <button type="button" className={smallButtonClass} onClick={() => setEditing(p.id)}>Edytuj zadanie</button>}
                      <PlanActions plan={p} onChanged={changed} />
                      <CancelAction plan={p} onChanged={changed} />
                    </div>
                    <div>
                      <p className="mb-2 text-xs font-medium uppercase tracking-wide text-slate-500">Zgłoszenia wykonania</p>
                      {/* Klucz ze statusem przeładowuje historię po każdej zmianie. */}
                      <SubmissionHistory key={p.status} planId={p.id} />
                    </div>
                  </div>
                )}
              </td>
            </tr>
          )}
        </Fragment>
      ))}
    </Table>
    </ListView>
  );
}
