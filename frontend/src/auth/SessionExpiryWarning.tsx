import { useEffect, useState } from "react";

import { useSession } from "./session";

/** Od kiedy ostrzegamy i od kiedy ostrzeżenie wraca mimo „Rozumiem”. */
export const WARN_BEFORE_MS = 5 * 60_000;
const LAST_CALL_MS = 60_000;

const clock = (ms: number) => new Date(ms).toLocaleTimeString("pl-PL", { hour: "2-digit", minute: "2-digit" });

function countdown(ms: number) {
  const seconds = Math.max(0, Math.ceil(ms / 1000));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

/**
 * Ostrzeżenie przed wygaśnięciem sesji. Tokenu nie da się przedłużyć bez ponownego logowania,
 * więc uprzedzamy, żeby zapisać otwarte formularze, zanim niezapisane dane przepadną.
 *
 * Zegar tyka co sekundę dopiero w ostatnich minutach; wcześniej czeka jeden timer.
 * Czytnik ekranu ogłasza raz godzinę wygaśnięcia, a odliczanie jest tylko wizualne.
 */
export function SessionExpiryWarning() {
  const { expiresAt, logout } = useSession();
  const [now, setNow] = useState(() => Date.now());
  const [dismissedFor, setDismissedFor] = useState<number | null>(null);

  useEffect(() => {
    if (expiresAt == null) return;
    const tick = () => setNow(Date.now());
    let interval: number | undefined;
    const start = window.setTimeout(() => {
      tick();
      interval = window.setInterval(tick, 1000);
    }, Math.max(0, expiresAt - WARN_BEFORE_MS - Date.now()));
    return () => {
      window.clearTimeout(start);
      window.clearInterval(interval);
    };
  }, [expiresAt]);

  if (expiresAt == null) return null;
  const left = expiresAt - now;
  const dismissed = dismissedFor === expiresAt && left > LAST_CALL_MS;
  if (left > WARN_BEFORE_MS || left <= 0 || dismissed) return null;

  return (
    <div role="alert"
      className="fixed bottom-4 right-4 z-40 w-[calc(100%-2rem)] max-w-sm rounded-lg border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950 shadow-lg">
      <p className="font-semibold">
        Sesja wygaśnie o {clock(expiresAt)}
        <span aria-hidden className="ml-2 font-mono tabular-nums">({countdown(left)})</span>
      </p>
      <p className="mt-1">
        Zapisz zmiany w otwartych formularzach. Po wygaśnięciu trzeba zalogować się ponownie, a niezapisane dane przepadną.
      </p>
      <div className="mt-3 flex gap-2">
        <button type="button" onClick={() => setDismissedFor(expiresAt)}
          className="rounded-md bg-amber-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-amber-800">
          Rozumiem
        </button>
        <button type="button" onClick={() => logout()}
          className="rounded-md border border-amber-400 px-3 py-1.5 text-sm text-amber-950 hover:bg-amber-100">
          Wyloguj teraz
        </button>
      </div>
    </div>
  );
}
