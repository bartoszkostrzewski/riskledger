// Sesja oparta o JWT z backendu (POST /api/v1/auth/login + GET /api/v1/auth/me).
// Przy przejściu na Keycloak zmieni się tylko ten plik; strony korzystają z useSession()/useCurrentUser().
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import {
  apiGet, apiPost, apiPostForm, setAccessToken, setPasswordChangeHandler, setUnauthorizedHandler,
} from "../api/client";
import type { Me } from "../api/types";

interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

interface Session {
  user: Me | null;
  /** Komunikat dla ekranu logowania, np. o wygaśnięciu sesji. */
  notice: string | null;
  /** Chwila wygaśnięcia tokenu (ms od epoki); null bez sesji. */
  expiresAt: number | null;
  login: (email: string, password: string) => Promise<void>;
  logout: (reason?: string) => void;
  /** Zmiana własnego hasła; po sukcesie odświeża dane użytkownika (zdjęta flaga must_change_password). */
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>;
}

const SessionContext = createContext<Session | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [expiresAt, setExpiresAt] = useState<number | null>(null);
  const expiryTimer = useRef<number | undefined>(undefined);

  const logout = useCallback((reason?: string) => {
    window.clearTimeout(expiryTimer.current);
    setAccessToken(null);
    setUser(null);
    setExpiresAt(null);
    setNotice(reason ?? null);
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => logout("Sesja wygasła lub konto zostało zablokowane. Zaloguj się ponownie."));
    // Reset hasła w trakcie sesji: zamiast błędów na każdym ekranie pokazujemy formularz zmiany hasła.
    setPasswordChangeHandler(() => setUser((u) => (u ? { ...u, must_change_password: true } : u)));
    return () => {
      setUnauthorizedHandler(null);
      setPasswordChangeHandler(null);
    };
  }, [logout]);

  const login = useCallback(
    async (email: string, password: string) => {
      // Ważność liczymy od wysłania żądania: lepiej wylogować sekundę za wcześnie niż wysłać wygasły token.
      const requestedAt = Date.now();
      const token = await apiPostForm<TokenResponse>("/api/v1/auth/login", { username: email, password });
      setAccessToken(token.access_token);
      try {
        setUser(await apiGet<Me>("/api/v1/auth/me"));
      } catch (e) {
        setAccessToken(null);
        throw e;
      }
      setNotice(null);
      const expiry = requestedAt + token.expires_in * 1000;
      setExpiresAt(expiry);
      // Wylogowanie w chwili wygaśnięcia tokenu, zamiast czekać na pierwszy odrzucony request.
      window.clearTimeout(expiryTimer.current);
      expiryTimer.current = window.setTimeout(
        () => logout("Sesja wygasła. Zaloguj się ponownie."),
        expiry - Date.now(),
      );
    },
    [logout],
  );

  const changePassword = useCallback(async (currentPassword: string, newPassword: string) => {
    await apiPost<void>("/api/v1/auth/change-password", {
      current_password: currentPassword,
      new_password: newPassword,
    });
    setUser(await apiGet<Me>("/api/v1/auth/me"));
  }, []);

  const value = useMemo<Session>(
    () => ({ user, notice, expiresAt, login, logout, changePassword }),
    [user, notice, expiresAt, login, logout, changePassword],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession musi być użyte wewnątrz <SessionProvider>");
  return ctx;
}

/** Zalogowany użytkownik – tylko w komponentach za <RequireAuth>. */
export function useCurrentUser(): Me {
  const { user } = useSession();
  if (!user) throw new Error("useCurrentUser wymaga zalogowanego użytkownika");
  return user;
}
