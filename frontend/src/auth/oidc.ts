// Logowanie przez Keycloak (OIDC, Authorization Code + PKCE) – jedyne miejsce, które zna oidc-client-ts.
//
// Tokeny trzymamy wyłącznie w pamięci (InMemoryWebStorage), a nie w localStorage: skrypt wstrzyknięty przez XSS
// nie wyciągnie ich z magazynu przeglądarki. Po odświeżeniu strony sesję przywraca ciche logowanie w ukrytej
// ramce (prompt=none) na podstawie ciasteczka sesji Keycloaka; tak samo odnawiany jest krótki token dostępowy.
import { InMemoryWebStorage, UserManager, WebStorageStateStore, type User as OidcUser } from "oidc-client-ts";

export const CALLBACK_PATH = "/auth/callback";
export const SILENT_PATH = "/auth/silent";

export interface OidcConfig {
  issuer: string;
  clientId: string;
}

export function createUserManager({ issuer, clientId }: OidcConfig): UserManager {
  const origin = window.location.origin;
  return new UserManager({
    authority: issuer,
    client_id: clientId,
    redirect_uri: `${origin}${CALLBACK_PATH}`,
    silent_redirect_uri: `${origin}${SILENT_PATH}`,
    post_logout_redirect_uri: `${origin}/login`,
    response_type: "code",
    scope: "openid email profile",
    userStore: new WebStorageStateStore({ store: new InMemoryWebStorage() }),
    automaticSilentRenew: true,
    // Sesję Keycloaka sprawdza ciche odnawianie; iframe monitorujący sesję byłby drugim, zbędnym mechanizmem.
    monitorSession: false,
  });
}

/**
 * Strona w ukrytej ramce (ciche logowanie/odnowienie): przekazuje odpowiedź Keycloaka oknu głównemu.
 * Nie potrzebuje konfiguracji realmu – adres powrotu niesie wszystko, czego potrzebuje okno nadrzędne.
 */
export async function completeSilentSignin(): Promise<void> {
  const manager = new UserManager({ authority: window.location.origin, client_id: "-", redirect_uri: window.location.href });
  await manager.signinSilentCallback();
}

export type { OidcUser, UserManager };
