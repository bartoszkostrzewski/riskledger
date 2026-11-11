import { useState, type FormEvent } from "react";

import { ApiError } from "../../api/client";
import { useSession } from "../../auth/session";

const PASSWORD_MIN = 12; // zgodnie z backendem (identity/schemas.PASSWORD_MIN_LENGTH)
const inputClass =
  "mt-1 block w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-200";

/**
 * Wymuszona zmiana hasła nadanego przez administratora (nowe konto albo reset).
 * Do czasu zmiany API odrzuca pozostałe operacje, więc ten ekran zastępuje całą aplikację.
 */
export default function ChangePasswordPage() {
  const { user, changePassword, logout } = useSession();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (next !== repeat) {
      setError("Nowe hasła nie są identyczne");
      return;
    }
    setSaving(true);
    try {
      await changePassword(current, next);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Brak połączenia z serwerem. Spróbuj ponownie.");
      setCurrent("");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-900 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 text-center text-white">
          <h1 className="text-2xl font-semibold">Ustaw własne hasło</h1>
          <p className="mt-1 text-sm text-slate-400">
            Hasło do konta {user?.email} nadał administrator. Zanim zaczniesz pracę, zmień je na własne.
          </p>
        </div>

        <form onSubmit={onSubmit} className="space-y-4 rounded-xl bg-white p-6 shadow-lg">
          {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}

          <label className="block">
            <span className="text-sm font-medium text-slate-700">Obecne hasło (od administratora)</span>
            <input type="password" autoComplete="current-password" required autoFocus
              value={current} onChange={(e) => setCurrent(e.target.value)} className={inputClass} />
          </label>

          <label className="block">
            <span className="text-sm font-medium text-slate-700">Nowe hasło</span>
            <input type="password" autoComplete="new-password" required minLength={PASSWORD_MIN} maxLength={128}
              value={next} onChange={(e) => setNext(e.target.value)} className={inputClass} />
            <span className="mt-1 block text-xs text-slate-500">
              Co najmniej {PASSWORD_MIN} znaków. Najlepiej kilka słów, które łatwo zapamiętać.
            </span>
          </label>

          <label className="block">
            <span className="text-sm font-medium text-slate-700">Powtórz nowe hasło</span>
            <input type="password" autoComplete="new-password" required minLength={PASSWORD_MIN} maxLength={128}
              value={repeat} onChange={(e) => setRepeat(e.target.value)} className={inputClass} />
          </label>

          <button type="submit" disabled={saving}
            className="w-full rounded-md bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-60">
            {saving ? "Zapisywanie…" : "Zmień hasło"}
          </button>
          <button type="button" onClick={() => logout()}
            className="w-full rounded-md px-3 py-2 text-sm text-slate-600 hover:bg-slate-50">
            Wyloguj
          </button>
        </form>
      </div>
    </div>
  );
}
