import { useCallback, useRef, useState } from "react";

import { ApiError } from "../../api/client";

/**
 * Wysłanie formularza: stan zapisu, błąd ogólny i błędy przypięte do pól (z odpowiedzi 422).
 *
 * Blokada w `useRef`, a nie tylko `disabled` na przycisku: Enter i klik w tej samej chwili
 * zdążyłyby wysłać dwa żądania, zanim React wyrenderuje wyłączony przycisk.
 */
export function useSubmit() {
  const pending = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fields, setFields] = useState<Record<string, string>>({});

  const run = useCallback(async (action: () => Promise<void>) => {
    if (pending.current) return;
    pending.current = true;
    setBusy(true);
    setError(null);
    setFields({});
    try {
      await action();
    } catch (err) {
      // Błąd spoza API to w praktyce brak połączenia („Failed to fetch”), więc mówimy to wprost.
      setError(err instanceof ApiError ? err.message : "Brak połączenia z serwerem. Spróbuj ponownie.");
      if (err instanceof ApiError) setFields(err.fields);
    } finally {
      pending.current = false;
      setBusy(false);
    }
  }, []);

  /** Po poprawieniu pola jego błąd znika, zanim użytkownik wyśle formularz ponownie. */
  const clearField = useCallback((name: string) => {
    setFields((current) => {
      if (!(name in current)) return current;
      const { [name]: _removed, ...rest } = current;
      return rest;
    });
  }, []);

  return {
    busy,
    error,
    /** Komunikat błędu pola (nazwa jak w API, np. "owner_id"). */
    fieldError: (name: string): string | undefined => fields[name],
    hasFieldErrors: Object.keys(fields).length > 0,
    fieldMessages: Object.values(fields),
    clearField,
    run,
  };
}
