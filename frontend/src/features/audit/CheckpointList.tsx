import { useState } from "react";

import { apiDownload, ApiError } from "../../api/client";
import type { AuditCheckpoint, CheckpointCheck } from "../../api/types";
import { formatDateTime } from "../../shared/lib/labels";
import { ListTable } from "../../shared/ListView";
import { ActionButton, Badge, td } from "../../shared/ui";

const STATUS: Record<AuditCheckpoint["status"], { label: string; className: string }> = {
  timestamped: { label: "znacznik czasu TSA", className: "bg-emerald-50 text-emerald-800 ring-emerald-600/20" },
  tsa_failed: { label: "bez znacznika (TSA niedostępny)", className: "bg-amber-50 text-amber-800 ring-amber-600/20" },
};

/** Wynik weryfikacji punktu: tekst zawsze obok koloru (nie samym kolorem). */
function CheckResult({ check }: { check?: CheckpointCheck }) {
  if (!check) return <span className="text-slate-500">nie sprawdzono</span>;
  if (!check.ok) return <span className="font-medium text-red-800">NIEZGODNY: {check.problem}</span>;
  return (
    <span className="text-emerald-800">
      zgodny{check.token_valid === true && " · token TSA poprawny"}
      {check.note && <span className="block text-xs text-slate-500">{check.note}</span>}
    </span>
  );
}

/**
 * Codzienne punkty kontrolne łańcucha ze znacznikiem czasu RFC 3161. Pliki .json i .tsr pozwalają sprawdzić
 * punkt niezależnie od aplikacji: `openssl ts -verify -data checkpoint.json -in checkpoint.tsr -CAfile tsa-ca.pem`.
 */
export function CheckpointList({ checkpoints, checks, loading }: {
  checkpoints: AuditCheckpoint[];
  /** Wynik ostatniej weryfikacji (z /audit-log/verify), jeśli była. */
  checks?: CheckpointCheck[];
  loading?: boolean;
}) {
  const [error, setError] = useState<string | null>(null);
  const byId = new Map((checks ?? []).filter((c) => c.source === "database").map((c) => [c.id, c]));
  const orphans = (checks ?? []).filter((c) => c.source === "file");

  const download = async (c: AuditCheckpoint, kind: "json" | "tsr") => {
    setError(null);
    try {
      await apiDownload(`/api/v1/audit-log/checkpoints/${c.id}/${kind}`, `checkpoint-${c.id}.${kind}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Brak połączenia z serwerem. Spróbuj ponownie.");
    }
  };

  return (
    <div className="space-y-3">
      {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
      {orphans.length > 0 && (
        <div role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-900">
          <p className="font-semibold">Punkty kontrolne z plików, których nie ma w bazie ({orphans.length})</p>
          <ul className="mt-1 list-disc pl-5">{orphans.map((o) => <li key={o.problem}>{o.problem}</li>)}</ul>
        </div>
      )}
      <ListTable items={checkpoints} text={(c) => [c.id, formatDateTime(c.created_at), c.tsa_name]} placeholder="Numer, data lub urząd znacznika czasu" loading={loading}
          head={["Utworzony", "Stan łańcucha", "Znacznik czasu", "Wynik weryfikacji", ""]}
          row={(c) => (
          <tr key={c.id} className="align-top">
            <td className={`${td} whitespace-nowrap`}>#{c.id}<span className="block text-xs text-slate-500">{formatDateTime(c.created_at)}</span></td>
            <td className={td}>
              wpis #{c.last_entry_id ?? "—"} · {c.entries} wpisów
              <span className="block break-all font-mono text-xs text-slate-500">{c.chain_hash}</span>
            </td>
            <td className={td}>
              <Badge className={STATUS[c.status].className}>{STATUS[c.status].label}</Badge>
              {c.gen_time && <span className="block text-xs text-slate-600">{formatDateTime(c.gen_time)} · {c.tsa_name ?? c.tsa_url}</span>}
              {c.error && <span className="block text-xs text-amber-800">{c.error}</span>}
            </td>
            <td className={`${td} text-sm`}><CheckResult check={byId.get(c.id)} /></td>
            <td className={`${td} whitespace-nowrap text-right`}>
              <ActionButton allowed={c.can?.download_statement} deniedReason="Tylko audytor" className="mr-2 text-xs underline"
                onClick={() => download(c, "json")} aria-label={`Pobierz treść punktu #${c.id} (JSON)`}>
                .json
              </ActionButton>
              <ActionButton allowed={c.can?.download_token} deniedReason="Punkt nie ma znacznika czasu TSA" className="text-xs underline"
                onClick={() => download(c, "tsr")} aria-label={`Pobierz token TSA punktu #${c.id}`}>
                .tsr
              </ActionButton>
            </td>
          </tr>
        )} />
    </div>
  );
}
