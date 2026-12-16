import { useState, type FormEvent } from "react";

import { apiGet } from "../../api/client";
import { useAuditCheckpoints } from "../../api/hooks";
import type { AuditVerifyResult } from "../../api/types";
import { formatDateTime } from "../../shared/lib/labels";
import { buttonClass, inputClass, smallButtonClass } from "../../shared/ui";
import { CheckpointList } from "./CheckpointList";

/** Checkpoint w formacie zgodnym z `python -m app.cli audit-checkpoint`. */
interface SavedCheckpoint {
  last_entry_id: number;
  chain_hash: string;
  entries: number;
  algorithm: string;
  hash_version: number;
  verified_at: string;
}

// Checkpoint trzymamy u audytora (przeglądarka, plik), a nie w bazie aplikacji: ktoś, kto mógłby
// podmienić dziennik w bazie, podmieniłby też zapisany tam checkpoint.
const STORAGE_KEY = "riskledger.audit-checkpoint";

function loadCheckpoint(): SavedCheckpoint | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as SavedCheckpoint) : null;
  } catch {
    return null;
  }
}

function storeCheckpoint(checkpoint: SavedCheckpoint) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(checkpoint));
  } catch {
    // Brak dostępu do localStorage (np. tryb prywatny) – zostaje pobranie pliku.
  }
}

function toCheckpoint(result: AuditVerifyResult): SavedCheckpoint | null {
  if (!result.chain_valid || result.last_entry_id == null) return null;
  return {
    last_entry_id: result.last_entry_id,
    chain_hash: result.chain_hash,
    entries: result.entries_checked,
    algorithm: result.algorithm,
    // Wersja ostatniego wpisu: opisuje stan łańcucha w checkpoincie (nowe wpisy mogą być już w nowszej wersji).
    hash_version: result.last_hash_version ?? result.hash_version,
    verified_at: result.verified_at,
  };
}

function downloadCheckpoint(checkpoint: SavedCheckpoint) {
  const blob = new Blob([JSON.stringify(checkpoint, null, 2) + "\n"], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `audit-checkpoint-${checkpoint.last_entry_id}-${checkpoint.verified_at.slice(0, 10)}.json`;
  link.click();
  URL.revokeObjectURL(url);
}

/**
 * Weryfikacja integralności audit logu (łańcuch hashy). Serwer zawsze przelicza cały łańcuch; checkpoint
 * z poprzedniej kontroli wykrywa dodatkowo usunięcie końcówki dziennika albo przeliczenie go od nowa.
 */
export function IntegrityCheck() {
  const [saved, setSaved] = useState<SavedCheckpoint | null>(loadCheckpoint);
  const [entryId, setEntryId] = useState(saved ? String(saved.last_entry_id) : "");
  const [hash, setHash] = useState(saved?.chain_hash ?? "");
  const [result, setResult] = useState<AuditVerifyResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const checkpoints = useAuditCheckpoints();

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const params = new URLSearchParams();
    if (entryId && hash) {
      params.set("checkpoint_entry_id", entryId.trim());
      params.set("checkpoint_hash", hash.trim().toLowerCase());
    }
    try {
      const verified = await apiGet<AuditVerifyResult>(`/api/v1/audit-log/verify?${params}`);
      setResult(verified);
      checkpoints.reload();
      // Nowy checkpoint zapamiętujemy tylko wtedy, gdy łańcuch i stary checkpoint się zgadzają –
      // inaczej nadpisalibyśmy dowód naruszenia.
      const next = toCheckpoint(verified);
      if (next && verified.checkpoint_matches !== false) {
        storeCheckpoint(next);
        setSaved(next);
        setEntryId(String(next.last_entry_id));
        setHash(next.chain_hash);
      }
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const fresh = result ? toCheckpoint(result) : null;

  return (
    <div className="space-y-4">
      {saved && (
        <p className="text-xs text-slate-600">
          Ostatni zapamiętany checkpoint: wpis #{saved.last_entry_id} z {formatDateTime(saved.verified_at)}
          {" "}(w tej przeglądarce). Pola poniżej są nim wypełnione.
        </p>
      )}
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
        <div role="status" className={`rounded-md px-4 py-3 text-sm ${result.valid && result.checkpoint_matches !== false ? "bg-emerald-50 text-emerald-900" : "bg-red-50 text-red-900"}`}>
          <p className="font-semibold">
            {result.valid ? "Dziennik nienaruszony" : "Wykryto naruszenie audit logu"}
            {result.chain_valid ? " · łańcuch spójny" : " · łańcuch PRZERWANY"}
            {(result.checkpoints?.length ?? 0) > 0 && (result.checkpoints_valid
              ? ` · punkty kontrolne zgodne (${result.checkpoints?.length})` : " · punkt kontrolny NIEZGODNY")}
            {result.checkpoint_matches === true && " · checkpoint zgodny"}
            {result.checkpoint_matches === false && " · checkpoint NIEZGODNY"}
          </p>
          {!result.valid && (
            <p className="mt-1">{result.first_problem ?? result.reason}
              {!result.chain_valid && result.first_broken_id != null && ` (wpis #${result.first_broken_id})`}</p>
          )}
          <p className="mt-1 text-xs opacity-80">
            Sprawdzono {result.entries_checked} wpisów · ostatni wpis w wersji {result.last_hash_version ?? "—"}
            {" "}(nowe wpisy: {result.algorithm} v{result.hash_version}) · {formatDateTime(result.verified_at)}
            {" "}· weryfikacja zapisana w audit logu
          </p>
          {fresh && (
            <div className="mt-2 flex flex-wrap items-center gap-3">
              <p className="break-all font-mono text-xs">Checkpoint: wpis #{fresh.last_entry_id}, hash {fresh.chain_hash}</p>
              <button type="button" onClick={() => downloadCheckpoint(fresh)} className={smallButtonClass}>
                Pobierz checkpoint (JSON)
              </button>
            </div>
          )}
        </div>
      )}

      <section>
        <h3 className="mb-2 text-sm font-semibold text-slate-800">Punkty kontrolne ze znacznikiem czasu (RFC 3161)</h3>
        <p className="mb-2 text-xs text-slate-600">
          Codzienny stan łańcucha potwierdzony przez zewnętrzny urząd znacznika czasu. Weryfikacja powyżej sprawdza też każdy
          punkt i pliki zapisane poza bazą.
        </p>
        {checkpoints.error
          ? <p role="alert" className="text-sm text-red-700">Nie udało się pobrać punktów kontrolnych: {checkpoints.error}</p>
          : <CheckpointList checkpoints={checkpoints.data} checks={result?.checkpoints} loading={checkpoints.loading} />}
      </section>
    </div>
  );
}
