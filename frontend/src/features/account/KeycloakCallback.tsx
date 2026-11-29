import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";

import { ApiError } from "../../api/client";
import { useSession } from "../../auth/session";

/** Powrót z Keycloaka (redirect_uri): wymiana kodu na token (PKCE) i wejście do aplikacji. */
export default function KeycloakCallback() {
  const { mode, completeKeycloakLogin } = useSession();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (mode !== "oidc") return;
    completeKeycloakLogin()
      .then((returnTo) => navigate(returnTo, { replace: true }))
      .catch((err: unknown) => {
        setError(err instanceof ApiError ? err.message : "Logowanie nie powiodło się. Spróbuj ponownie.");
      });
  }, [mode, completeKeycloakLogin, navigate]);

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-900 px-4">
      <div className="w-full max-w-sm rounded-xl bg-white p-6 text-sm shadow-lg">
        {error ? (
          <>
            <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-red-800">{error}</p>
            <Link to="/login" replace className="mt-4 inline-block font-medium underline">Wróć do logowania</Link>
          </>
        ) : (
          <p className="text-center text-slate-600">Logowanie…</p>
        )}
      </div>
    </div>
  );
}
