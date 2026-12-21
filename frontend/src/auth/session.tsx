// Sesja: logowanie hasłem w aplikacji (AUTH_MODE=local) albo przez Keycloak (oidc) – wybiera API (/auth/config).
// Tylko ten plik (i auth/oidc.ts) wie, skąd pochodzi token; strony korzystają z useSession()/useCurrentUser().
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";

import {
  ApiError, apiGet, apiPost, apiPostForm, setAccessToken, setPasswordChangeHandler, setUnauthorizedHandler,
} from "../api/client";
import { useLiveRefresh } from "../api/liveRefresh";
import type { Me } from "../api/types";
import { CALLBACK_PATH, createUserManager, type OidcUser, type UserManager } from "./oidc";

interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
}

interface AuthConfig {
  mode: "local" | "oidc";
  issuer: string | null;
  client_id: string | null;
}

export type AuthMode = AuthConfig["mode"];

interface Session {
  /** Sposób logowania; null, dopóki aplikacja nie zapyta API (i przy OIDC – nie spróbuje przywrócić sesji). */
  mode: AuthMode | null;
  user: Me | null;
  /** Komunikat dla ekranu logowania, np. o wygaśnięciu sesji. */
  notice: string | null;
  /** Chwila wygaśnięcia tokenu (ms od epoki); null bez sesji i przy Keycloaku (token odnawia się sam). */
  expiresAt: number | null;
  /** Logowanie hasłem (tryb local). */
  login: (email: string, password: string) => Promise<void>;
  /** Przejście do strony logowania Keycloaka (tryb oidc); `returnTo` – dokąd wrócić po zalogowaniu. */
  loginWithKeycloak: (returnTo?: string) => Promise<void>;
  /** Dokończenie logowania po powrocie z Keycloaka; zwraca adres, do którego wrócić. */
  completeKeycloakLogin: () => Promise<string>;
  logout: (reason?: string) => void;
  /** Zmiana własnego hasła; po sukcesie odświeża dane użytkownika (zdjęta flaga must_change_password). */
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>;
}

const SessionContext = createContext<Session | null>(null);

// Odmowy z API przy logowaniu przez Keycloak, po których trzeba zalogować się od nowa (np. z kodem TOTP
// albo na inne konto) – zwykłe ciche logowanie wpuściłoby z powrotem tę samą sesję Keycloaka.
const RELOGIN_CODES = new Set(["mfa_required", "account_not_provisioned", "email_not_verified", "account_linked_elsewhere"]);

// Powrót z Keycloaka obsługujemy raz, także gdy StrictMode uruchomi efekt dwukrotnie.
let callbackInFlight: Promise<string> | null = null;

export function SessionProvider({ children }: { children: ReactNode }) {
  const [mode, setMode] = useState<AuthMode | null>(null);
  const [user, setUser] = useState<Me | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [expiresAt, setExpiresAt] = useState<number | null>(null);
  const expiryTimer = useRef<number | undefined>(undefined);
  const manager = useRef<UserManager | null>(null);
  const forceLogin = useRef(false);
  // Konto Keycloaka (sub), na które zalogowana jest ta karta – odnowiony token musi dotyczyć tej samej osoby.
  const signedInSub = useRef<string | null>(null);

  const clear = useCallback((reason?: string) => {
    window.clearTimeout(expiryTimer.current);
    signedInSub.current = null;
    setAccessToken(null);
    setUser(null);
    setExpiresAt(null);
    setNotice(reason ?? null);
  }, []);

  const logout = useCallback((reason?: string) => {
    clear(reason);
    const oidc = manager.current;
    if (oidc) {
      void oidc.removeUser();
      // Wylogowanie z własnej woli kończy też sesję w Keycloaku – inaczej ciche logowanie wpuściłoby z powrotem.
      if (!reason) void oidc.signoutRedirect();
    }
  }, [clear]);

  /** Token z Keycloaka → konto w aplikacji (/auth/me). Odmowę API pokazujemy na ekranie logowania. */
  const acceptOidcUser = useCallback(async (oidcUser: OidcUser) => {
    setAccessToken(oidcUser.access_token);
    try {
      setUser(await apiGet<Me>("/api/v1/auth/me"));
      setNotice(null);
      forceLogin.current = false;
      signedInSub.current = oidcUser.profile?.sub ?? null;
    } catch (err) {
      setAccessToken(null);
      void manager.current?.removeUser();
      if (err instanceof ApiError && err.code && RELOGIN_CODES.has(err.code)) forceLogin.current = true;
      throw err;
    }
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

  // Rola i uprawnienia mogą się zmienić w trakcie sesji (np. administrator odebrał rolę), więc /auth/me
  // odświeżamy tak jak dane widoków. Bez zmian zostawiamy ten sam obiekt, żeby nie przerysowywać całej aplikacji.
  useLiveRefresh(useCallback(() => {
    apiGet<Me>("/api/v1/auth/me")
      .then((me) => setUser((u) => (u && JSON.stringify(u) !== JSON.stringify(me) ? me : u)))
      .catch(() => {});   // 401 (np. konto zablokowane) wylogowuje przez setUnauthorizedHandler; resztę pokażą widoki
  }, []), user !== null);

  // Start: jak się logujemy? Przy Keycloaku próbujemy od razu przywrócić sesję (F5 nie wylogowuje).
  useEffect(() => {
    let cancelled = false;
    (async () => {
      let config: AuthConfig;
      try {
        config = await apiGet<AuthConfig>("/api/v1/auth/config");
      } catch {
        if (!cancelled) {
          setNotice("Nie udało się połączyć z serwerem. Odśwież stronę za chwilę.");
          setMode("local");
        }
        return;
      }
      if (config.mode !== "oidc" || !config.issuer || !config.client_id) {
        if (!cancelled) setMode("local");
        return;
      }
      const oidc = createUserManager({ issuer: config.issuer, clientId: config.client_id });
      manager.current = oidc;
      // Odnowiony token (co kilka minut, w tle) od razu trafia do klienta API – ale tylko token tej samej osoby.
      // Sesja Keycloaka jest wspólna dla całej przeglądarki: po zalogowaniu na inne konto w innej karcie ciche
      // odnowienie przyniosłoby jego token, a ta karta dalej pokazywałaby poprzednie konto i zapisywała jako nowe.
      oidc.events.addUserLoaded((renewed) => {
        const current = signedInSub.current;
        if (current === null) return;   // pierwsze logowanie: token przekazuje acceptOidcUser po sprawdzeniu konta
        if (renewed.profile?.sub !== current) {
          void oidc.removeUser();
          clear("W tej przeglądarce zalogowano się na inne konto. Zaloguj się ponownie.");
          return;
        }
        setAccessToken(renewed.access_token);
      });
      oidc.events.addSilentRenewError(() => clear("Sesja w Keycloaku wygasła. Zaloguj się ponownie."));
      if (window.location.pathname !== CALLBACK_PATH) {
        try {
          const restored = await oidc.signinSilent();
          if (restored && !cancelled) await acceptOidcUser(restored);
        } catch (err) {
          // Brak sesji w Keycloaku to zwykła sytuacja (ekran logowania); odmowę API pokazujemy.
          if (err instanceof ApiError && !cancelled) setNotice(err.message);
        }
      }
      if (!cancelled) setMode("oidc");
    })();
    return () => {
      cancelled = true;
    };
  }, [acceptOidcUser, clear]);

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

  const loginWithKeycloak = useCallback(async (returnTo = "/") => {
    if (!manager.current) throw new Error("Logowanie przez Keycloak nie jest skonfigurowane");
    // Po odmowie (np. brak kodu TOTP) Keycloak ma zapytać od nowa, zamiast wpuścić tę samą sesję.
    await manager.current.signinRedirect({ url_state: returnTo, prompt: forceLogin.current ? "login" : undefined });
  }, []);

  const completeKeycloakLogin = useCallback(() => {
    callbackInFlight ??= (async () => {
      if (!manager.current) throw new Error("Logowanie przez Keycloak nie jest skonfigurowane");
      const signedIn = await manager.current.signinRedirectCallback();
      await acceptOidcUser(signedIn);
      return signedIn.url_state ?? "/";
    })().finally(() => {
      callbackInFlight = null;
    });
    return callbackInFlight;
  }, [acceptOidcUser]);

  const changePassword = useCallback(async (currentPassword: string, newPassword: string) => {
    await apiPost<void>("/api/v1/auth/change-password", {
      current_password: currentPassword,
      new_password: newPassword,
    });
    setUser(await apiGet<Me>("/api/v1/auth/me"));
  }, []);

  const value = useMemo<Session>(
    () => ({ mode, user, notice, expiresAt, login, loginWithKeycloak, completeKeycloakLogin, logout, changePassword }),
    [mode, user, notice, expiresAt, login, loginWithKeycloak, completeKeycloakLogin, logout, changePassword],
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
