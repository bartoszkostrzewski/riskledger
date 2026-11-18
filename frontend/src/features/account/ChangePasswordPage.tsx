import { useState, type FormEvent } from "react";

import { useSession } from "../../auth/session";
import { Field, FormActions, FormError } from "../../shared/form";
import { useSubmit } from "../../shared/lib/useSubmit";

const PASSWORD_MIN = 12; // zgodnie z backendem (identity/schemas.PASSWORD_MIN_LENGTH)
const MISMATCH = "Nowe hasła nie są identyczne";

/**
 * Wymuszona zmiana hasła nadanego przez administratora (nowe konto albo reset).
 * Do czasu zmiany API odrzuca pozostałe operacje, więc ten ekran zastępuje całą aplikację.
 */
export default function ChangePasswordPage() {
  const { user, changePassword, logout } = useSession();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [mismatch, setMismatch] = useState(false);
  const submit = useSubmit();
  const err = submit.fieldError;

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    // Sprawdzenie po stronie przeglądarki: powtórzenia hasła API nie dostaje.
    setMismatch(next !== repeat);
    if (next !== repeat) return;
    void submit.run(async () => {
      try {
        await changePassword(current, next);
      } catch (error) {
        setCurrent("");
        throw error;
      }
    });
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
          <FormError error={submit.error} fieldMessages={submit.fieldMessages} />

          <Field label="Obecne hasło (od administratora)" error={err("current_password")}>
            {(c) => (
              <input {...c} type="password" autoComplete="current-password" required
                // eslint-disable-next-line jsx-a11y/no-autofocus -- ekran zastępuje aplikację, formularz jest jedynym celem
                autoFocus
                value={current} onChange={(e) => { setCurrent(e.target.value); submit.clearField("current_password"); }} />
            )}
          </Field>

          <Field label="Nowe hasło" error={err("new_password")}
            hint={`Co najmniej ${PASSWORD_MIN} znaków. Najlepiej kilka słów, które łatwo zapamiętać.`}>
            {(c) => (
              <input {...c} type="password" autoComplete="new-password" required minLength={PASSWORD_MIN} maxLength={128}
                value={next} onChange={(e) => { setNext(e.target.value); submit.clearField("new_password"); }} />
            )}
          </Field>

          <Field label="Powtórz nowe hasło" error={mismatch ? MISMATCH : undefined}>
            {(c) => (
              <input {...c} type="password" autoComplete="new-password" required minLength={PASSWORD_MIN} maxLength={128}
                value={repeat} onChange={(e) => { setRepeat(e.target.value); setMismatch(false); }} />
            )}
          </Field>

          <FormActions busy={submit.busy} label="Zmień hasło" className="[&>button]:w-full" />
          <button type="button" onClick={() => logout()}
            className="w-full rounded-md px-3 py-2 text-sm text-slate-600 hover:bg-slate-50">
            Wyloguj
          </button>
        </form>
      </div>
    </div>
  );
}
