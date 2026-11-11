import { useState, type FormEvent } from "react";

import { apiGet } from "../../api/client";
import type { AuditVerifyResult } from "../../api/types";
import { formatDateTime } from "../../shared/lib/labels";
import { buttonClass, inputClass } from "../../shared/ui";

/**
 * Weryfikacja integralności audit logu (łańcuch hashy). Opcjonalny checkpoint – zapisany wcześniej poza
 * systemem hash ostatniego wpisu – wykrywa też usunięcie końcówki dziennika albo przeliczenie go od nowa.
 */
export function IntegrityCheck() {
  const [entryId, setEntryId] = useState("");
  const [hash, setHash] = useState("");
  const [result, setResult] = useState<AuditVerifyResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const params = new URLSearchParams();
    if (entryId && hash) {
      params.set("checkpoint_entry_id", entryId);
      params.set("checkpoint_hash", hash.trim().toLowerCase());
    }
    try {
      setResult(await apiGet<AuditVerifyResult>(`/api/v1/audit-log/verify?${params}`));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-4">
      <form onSubmit={onSubmit} className="flex flex-wrap items-end gap-3">
        <label className="text-sm">
          <span className="block text-slate-600">Checkpoint: id wpisu (opcjonalnie)</span>
          <input className={`${inputClass} w-32`} inputMode="numeric" value={entryId} onChange={(e) => setEntryId(e.target.value)} />
        </label>
        <label className="min-w-64 flex-1 text-sm">
          <span className="block text-slate-600">Checkpoint: hash (64 znaki)</span>
          <input className={`${inputClass} font-mono text-xs`} value={hash} onChange={(e) => setHash(e.target.value)} />
        </label>
        <button type="submit" disabled={busy} className={buttonClass}>{busy ? "Sprawdzanie…" : "Sprawdź integralność"}</button>
      </form>

      {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}

      {result && (
        <div role="status" className={`rounded-md px-4 py-3 text-sm ${result.valid ? "bg-emerald-50 text-emerald-900" : "bg-red-50 text-red-900"}`}>
          <p className="font-semibold">
            {result.valid ? "Łańcuch nienaruszony" : "Wykryto naruszenie audit logu"}
            {result.checkpoint_matches === true && " · checkpoint zgodny"}
          </p>
          {!result.valid && (
            <p className="mt-1">{result.reason}{result.first_broken_id != null && ` (wpis #${result.first_broken_id})`}</p>
          )}
          <p className="mt-1 text-xs opacity-80">
            Sprawdzono {result.entries_checked} wpisów · {result.algorithm} v{result.hash_version} · {formatDateTime(result.verified_at)}
          </p>
          {result.valid && result.last_entry_id != null && (
            <p className="mt-2 break-all font-mono text-xs">
              Checkpoint do zapisania: wpis #{result.last_entry_id}, hash {result.chain_hash}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
