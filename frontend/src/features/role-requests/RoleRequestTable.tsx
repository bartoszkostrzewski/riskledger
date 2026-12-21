import { useState } from "react";

import { apiPost } from "../../api/client";
import type { RoleRequest } from "../../api/types";
import { formatDateTime, ROLE_LABEL, ROLE_REQUEST_STATUS_LABEL } from "../../shared/lib/labels";
import { Badge, buttonClass, inputClass, RelationBadge, Table, td } from "../../shared/ui";
import { ListView, useListView } from "../../shared/ListView";

const STATUS_STYLE = {
  pending: "bg-amber-50 text-amber-800 ring-amber-600/20",
  approved: "bg-emerald-50 text-emerald-800 ring-emerald-600/20",
  rejected: "bg-slate-100 text-slate-600 ring-slate-500/20",
} as const;

/** Formularz decyzji członka zarządu. Uprawnienie i tak sprawdza API (np. wniosek dotyczący samego siebie). */
function DecisionForm({ request, isOwn, onDone }: { request: RoleRequest; isOwn: boolean; onDone: () => void }) {
  const [note, setNote] = useState("");
  const [governance, setGovernance] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const decide = async (kind: "approve" | "reject") => {
    setBusy(true);
    setError(null);
    try {
      const body = kind === "approve"
        ? { note: note || null, governance_exception: governance }
        : { note, governance_exception: governance };
      await apiPost(`/api/v1/role-requests/${request.id}/${kind}`, body);
      onDone();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-2">
      {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-xs text-red-800">{error}</p>}
      <textarea className={`${inputClass} text-xs`} rows={2} maxLength={2000} value={note}
        onChange={(e) => setNote(e.target.value)} placeholder="Uzasadnienie decyzji (wymagane przy odrzuceniu)" />
      {isOwn && (
        <label className="flex items-start gap-2 text-xs text-amber-800">
          <input type="checkbox" checked={governance} onChange={(e) => setGovernance(e.target.checked)} className="mt-0.5" />
          <span>
            Wniosek dotyczy mnie. Potwierdzam <strong>wyjątek governance</strong> (jestem jedynym członkiem zarządu);
            decyzja zostanie oznaczona i trafi do kolejki audytora.
          </span>
        </label>
      )}
      <div className="flex gap-2">
        <button type="button" disabled={busy} onClick={() => decide("approve")} className={buttonClass}>Zatwierdź</button>
        <button type="button" disabled={busy || note.trim().length < 5} onClick={() => decide("reject")}
          className="rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-50">
          Odrzuć
        </button>
      </div>
    </div>
  );
}

export function RoleRequestTable({ requests, decide, onChanged }: {
  requests: RoleRequest[];
  /** Kolumna decyzji (panel zarządu). Formularz pojawia się tylko tam, gdzie API daje `can.decide`. */
  decide?: boolean;
  onChanged?: () => void;
}) {
  const view = useListView(requests, (r) => [r.user_name, r.user_email, ROLE_LABEL[r.requested_role], r.justification]);
  return (
    <ListView view={view} placeholder="Osoba, e-mail, rola lub uzasadnienie">
    <Table head={["Osoba", "Zmiana roli", "Uzasadnienie", "Status", decide ? "Decyzja" : "Rozpatrzył"]} empty={view.visible.length === 0}>
      {view.visible.map((r) => (
        <tr key={r.id} className="align-top">
          <td className={td}>
            {r.user_name}
            <RelationBadge relation={r.my_relation} />
            <span className="block font-mono text-xs text-slate-600">{r.user_email}</span>
            <span className="block text-xs text-slate-500">wniosek #{r.id}, {r.requested_by_name}, {formatDateTime(r.created_at)}</span>
          </td>
          <td className={`${td} whitespace-nowrap`}>{ROLE_LABEL[r.previous_role]} → <strong>{ROLE_LABEL[r.requested_role]}</strong></td>
          <td className={`${td} max-w-xs text-slate-600`}>
            {r.justification}
            {r.warnings?.map((w) => (
              <span key={w} role="note" className="mt-2 block rounded-md bg-amber-50 px-2 py-1 text-xs text-amber-800">{w}</span>
            ))}
          </td>
          <td className={td}>
            <Badge className={STATUS_STYLE[r.status]}>{ROLE_REQUEST_STATUS_LABEL[r.status]}</Badge>
            {r.governance_exception && (
              <Badge className="mt-1 bg-amber-100 text-amber-900 ring-amber-600/30">wyjątek governance</Badge>
            )}
          </td>
          <td className={`${td} min-w-56`}>
            {decide && r.can?.decide ? (
              <DecisionForm request={r} isOwn={r.my_relation?.includes("subject") ?? false} onDone={() => onChanged?.()} />
            ) : decide && r.status === "pending" ? (
              // Oczekuje, ale nie na tę osobę – np. wniosek o nią samą, gdy w zarządzie są inni.
              <span className="text-xs text-slate-500">
                {r.my_relation?.includes("subject")
                  ? "Wniosek dotyczy Ciebie – rozpatruje go inny członek zarządu."
                  : "Nie możesz rozpatrzyć tego wniosku."}
              </span>
            ) : r.decided_by_name ? (
              <span className="text-sm">
                {r.decided_by_name}
                {r.decided_at && <span className="block text-xs text-slate-500">{formatDateTime(r.decided_at)}</span>}
                {r.decision_note && <span className="block text-xs text-slate-600">„{r.decision_note}”</span>}
              </span>
            ) : (
              <span className="text-slate-500">—</span>
            )}
          </td>
        </tr>
      ))}
    </Table>
    </ListView>
  );
}
