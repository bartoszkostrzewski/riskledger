import { useEffect, useRef } from "react";

/** Co ile odświeżać dane w widocznej karcie. Ukryta karta nie pyta serwera wcale. */
export const POLL_INTERVAL_MS = 60_000;
/** Powrót do okna odświeża dane, ale nie częściej niż co tyle – przełączanie okien nie zalewa API. */
export const MIN_REFRESH_GAP_MS = 10_000;

/**
 * Odświeżenie w tle bez przeładowania strony: po powrocie do karty lub okna i co minutę, gdy karta jest widoczna.
 * Zmiany innych osób pojawiają się więc same; `refresh` powinno zachować poprzednie dane do czasu odpowiedzi.
 */
export function useLiveRefresh(refresh: () => void, enabled = true) {
  const refreshRef = useRef(refresh);
  useEffect(() => {
    refreshRef.current = refresh;
  });
  const last = useRef(0);

  useEffect(() => {
    if (!enabled) return;
    // Pierwsze pobranie robi sam widok przy wejściu – liczymy od niego.
    last.current = Date.now();
    const run = (minGap: number) => {
      if (document.visibilityState !== "visible" || Date.now() - last.current < minGap) return;
      last.current = Date.now();
      refreshRef.current();
    };
    const onReturn = () => run(MIN_REFRESH_GAP_MS);
    const timer = window.setInterval(() => run(POLL_INTERVAL_MS - 1_000), POLL_INTERVAL_MS);
    window.addEventListener("focus", onReturn);
    document.addEventListener("visibilitychange", onReturn);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", onReturn);
      document.removeEventListener("visibilitychange", onReturn);
    };
  }, [enabled]);
}
