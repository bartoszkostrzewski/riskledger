import { useState } from "react";
import { Link } from "react-router";

import { apiPost } from "../../api/client";
import type { Acceptance } from "../../api/types";
import { ACCEPTANCE_STATUS_LABEL, ACCEPTANCE_STATUS_STYLE, formatDate, formatDateTime } from "../../shared/lib/labels";
import { ListView, useListView } from "../../shared/ListView";
import { Badge, buttonClass, inputClass, smallButtonClass } from "../../shared/ui";

/** Decyzja zarządu albo cofnięcie – wyłącznie według `can` z API (także wyjątek governance). */
function Actions({ item, onChanged }: { item: Acceptance; onChanged: () => void }) {
  const can = item.can ?? {};
  const decide = can.approve || can.reject || can.approve_governance;
  // Jedyny członek zarządu przy własnym ryzyku: decyzja tylko z jawnym potwierdzeniem wyjątku.
  const needsGovernance = !can.approve && !!can.approve_governance;
  const [text, setText] = useState("");
  const [governance, setGovernance] = useState(false);
  const [revoking, setRevoking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (path: string, body: unknown) => {
    setBusy(true);
    setError(null);
    try {
      await apiPost(`/api/v1/acceptances/${item.id}/${path}`, body);
      onChanged();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  if (!decide && !can.revoke) return null;
  const blocked = busy || (needsGovernance && !governance);
  const revokeLabel = item.status === "pending" ? "Wycofaj wniosek" : "Cofnij akceptację";
  return (
    <div className="mt-3 space-y-2">
      {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
      {decide && (
        <>
          <textarea className={`${inputClass} text-sm`} rows={2} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)}
            placeholder="Uzasadnienie decyzji (wymagane przy odrzuceniu)" />
          {needsGovernance && (
            <label className="flex items-start gap-2 text-xs text-amber-800">
              <input type="checkbox" checked={governance} onChange={(e) => setGovernance(e.target.checked)} className="mt-0.5" />
              <span>To moje ryzyko, a jestem jedynym członkiem zarządu. Potwierdzam <strong>wyjątek governance</strong>;
                decyzja zostanie oznaczona i trafi do kolejki audytora.</span>
            </label>
          )}
          <div className="flex gap-2">
            <button type="button" disabled={blocked} className={buttonClass}
              onClick={() => run("approve", { note: text.trim() || null, governance_exception: governance })}>Zaakceptuj ryzyko</button>
            <button type="button" disabled={blocked || text.trim().length < 5}
              className="rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              onClick={() => run("reject", { note: text, governance_exception: governance })}>Odrzuć</button>
          </div>
        </>
      )}
      {can.revoke && !revoking && (
        <button type="button" className={smallButtonClass} onClick={() => setRevoking(true)}>{revokeLabel}</button>
      )}
      {can.revoke && revoking && (
        <>
          <textarea className={`${inputClass} text-sm`} rows={2} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)}
            placeholder="Dlaczego (wymagane, min. 10 znaków)" />
          <div className="flex gap-2">
            <button type="button" disabled={busy || text.trim().length < 10} className={buttonClass}
              onClick={() => run("revoke", { reason: text })}>{revokeLabel}</button>
            <button type="button" className={smallButtonClass} onClick={() => setRevoking(false)}>Wróć</button>
          </div>
        </>
      )}
    </div>
  );
}

/** Akceptacje ryzyka (historia albo kolejka). `showRisk` dodaje nazwę ryzyka z linkiem. */
export function AcceptanceList({ items, onChanged, showRisk = false, empty = "Brak akceptacji" }: {
  items: Acceptance[];
  onChanged: () => void;
  showRisk?: boolean;
  empty?: string;
}) {
  // Karty są wysokie – na start pięć.
  const view = useListView(items, (a) => [a.asset_name, a.threat_name, a.justification, ACCEPTANCE_STATUS_LABEL[a.status]], 5);
  if (items.length === 0) return <p className="py-3 text-center text-sm text-slate-500">{empty}</p>;
  return (
    <ListView view={view} placeholder="Aktywo, zagrożenie lub uzasadnienie">
    <ul className="space-y-3">
      {view.visible.length === 0 && <li className="py-3 text-center text-sm text-slate-500">Brak pozycji</li>}
      {view.visible.map((a) => (
        <li key={a.id} className="rounded-lg border border-slate-200 bg-white p-4 text-sm">
          <div className="flex flex-wrap items-center gap-2">
            <Badge className={ACCEPTANCE_STATUS_STYLE[a.status]}>{ACCEPTANCE_STATUS_LABEL[a.status]}</Badge>
            {a.exception && <Badge className="bg-amber-100 text-amber-900 ring-amber-600/30">wyjątek governance</Badge>}
            {showRisk && (
              <Link to={`/risks/${a.risk_id}`} className="font-medium hover:underline">{a.asset_name} – {a.threat_name}</Link>
            )}
          </div>
          <p className="mt-2 tabular-nums">
            Wynik <b>{a.accepted_score}</b> przy apetycie {a.appetite} (wersja {a.settings_version ?? "—"}) –{" "}
            {a.within_appetite ? "w granicach apetytu, decyduje właściciel" : "ponad apetytem, decyduje zarząd"}
          </p>
          <p className="mt-1 text-slate-700">„{a.justification}”</p>
          {a.controls && <p className="mt-1 text-xs text-slate-600">Zabezpieczenia: {a.controls}</p>}
          <p className="mt-2 text-xs text-slate-500">
            Ważna do {formatDate(a.valid_until)} · wniosek: {a.requested_by_name}
            {a.on_behalf_of_name && ` (w zastępstwie: ${a.on_behalf_of_name})`}, {formatDateTime(a.requested_at)}
            {a.decided_by_name && ` · decyzja: ${a.decided_by_name}${a.decided_at ? `, ${formatDateTime(a.decided_at)}` : ""}`}
          </p>
          {a.decision_note && <p className="text-xs text-slate-600">Decyzja: „{a.decision_note}”</p>}
          {a.review_reason && <p className="mt-1 text-xs text-amber-800">Do przeglądu: {a.review_reason}</p>}
          {a.revoke_reason && (
            <p className="mt-1 text-xs text-slate-600">
              Cofnięta przez: {a.revoked_by_name}{a.revoked_at && `, ${formatDateTime(a.revoked_at)}`} – „{a.revoke_reason}”
            </p>
          )}
          <Actions item={a} onChanged={onChanged} />
        </li>
      ))}
    </ul>
    </ListView>
  );
}
