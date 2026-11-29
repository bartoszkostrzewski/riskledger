import { useState, type FormEvent, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router";

import { ApiError } from "../../api/client";
import { HOME_BY_ROLE } from "../../auth/roles";
import { useSession } from "../../auth/session";

/** Wspólny wygląd ekranu logowania (ciemne tło, nazwa aplikacji). */
function LoginShell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-900 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 text-center text-white">
          <h1 className="text-2xl font-semibold">RiskLedger</h1>
          <p className="text-sm text-slate-400">Rejestr aktywów i ryzyk · ISO/IEC 27001</p>
        </div>
        <div className="space-y-4 rounded-xl bg-white p-6 shadow-lg">{children}</div>
      </div>
    </div>
  );
}

/** Logowanie: przez Keycloak (oidc) albo hasłem w aplikacji (local) – według konfiguracji z API. */
export default function LoginPage() {
  const { user, mode } = useSession();
  // Każda rola ma jeden panel, więc po zalogowaniu zawsze trafiamy do panelu swojej roli.
  if (user) return <Navigate to={HOME_BY_ROLE[user.role]} replace />;
  if (mode === null) return <LoginShell><p className="text-center text-sm text-slate-600">Ładowanie…</p></LoginShell>;
  return mode === "oidc" ? <KeycloakLogin /> : <PasswordLogin />;
}

function KeycloakLogin() {
  const { notice, loginWithKeycloak } = useSession();
  const location = useLocation();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const returnTo = (location.state as { from?: string } | null)?.from ?? "/";

  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      await loginWithKeycloak(returnTo);
    } catch {
      setError("Usługa logowania (Keycloak) jest niedostępna. Spróbuj za chwilę.");
      setBusy(false);
    }
  };

  return (
    <LoginShell>
      {notice && <p role="alert" className="rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-900">{notice}</p>}
      {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
      <p className="text-sm text-slate-600">
        Logowanie odbywa się w Keycloaku – firmowej usłudze tożsamości. Administrator loguje się dodatkowo kodem
        z aplikacji uwierzytelniającej (TOTP).
      </p>
      <button type="button" onClick={start} disabled={busy}
        className="w-full rounded-md bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-60">
        {busy ? "Przekierowanie…" : "Zaloguj się przez Keycloak"}
      </button>
    </LoginShell>
  );
}

function PasswordLogin() {
  const { notice, login } = useSession();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Brak połączenia z serwerem. Sprawdź, czy backend działa.");
      setPassword("");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-900 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6 text-center text-white">
          <h1 className="text-2xl font-semibold">RiskLedger</h1>
          <p className="text-sm text-slate-400">Rejestr aktywów i ryzyk · ISO/IEC 27001</p>
        </div>

        <form onSubmit={onSubmit} className="space-y-4 rounded-xl bg-white p-6 shadow-lg">
          {notice && !error && (
            <p className="rounded-md bg-amber-50 px-3 py-2 text-sm text-amber-800">{notice}</p>
          )}
          {error && (
            <div role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">
              <p>{error}</p>
              {/* Ta sama podpowiedź przy każdym błędzie: nie zdradza, czy konto istnieje ani czy jest zablokowane. */}
              <p className="mt-1 text-xs text-red-700">
                Po serii nieudanych prób konto jest czasowo blokowane – wtedy nie zadziała nawet poprawne hasło.
                Odczekaj kilkanaście minut albo poproś administratora o reset hasła.
              </p>
            </div>
          )}

          <label className="block">
            <span className="text-sm font-medium text-slate-700">E-mail</span>
            <input
              type="email"
              autoComplete="username"
              required
              // eslint-disable-next-line jsx-a11y/no-autofocus -- jedyny formularz na stronie logowania
              autoFocus
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 block w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-200"
            />
          </label>

          <label className="block">
            <span className="text-sm font-medium text-slate-700">Hasło</span>
            <input
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 block w-full rounded-md border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-200"
            />
          </label>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-md bg-slate-900 px-3 py-2 text-sm font-medium text-white hover:bg-slate-700 disabled:opacity-60"
          >
            {submitting ? "Logowanie…" : "Zaloguj się"}
          </button>
        </form>
      </div>
    </div>
  );
}
