// Token dostępowy tylko w pamięci: po zalogowaniu nie ma go w localStorage ani sessionStorage.
// Klient OIDC jest tu prawdziwy (inaczej niż w oidcSession.test.tsx) – podmieniony jest tylko Keycloak (fetch),
// bo to biblioteka decyduje, co i gdzie zapisuje.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { InMemoryWebStorage, OidcClient, WebStorageStateStore } from "oidc-client-ts";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import App from "../app/App";
import { loginRoutes, makeMe, mockApi } from "../test/api";
import { CALLBACK_PATH, createUserManager } from "./oidc";
import { SessionProvider } from "./session";

const ISSUER = "http://localhost:8080/realms/riskledger";
const CLIENT_ID = "riskledger-frontend";

/** Wszystkie klucze i wartości obu magazynów przeglądarki jako lista tekstów. */
function storedTexts(): string[] {
  return [localStorage, sessionStorage].flatMap((storage) =>
    Array.from({ length: storage.length }, (_, i) => storage.key(i)!).flatMap((key) => [key, storage.getItem(key)!]));
}

function expectNotStored(...secrets: string[]) {
  for (const secret of secrets) {
    expect(storedTexts().filter((text) => text.includes(secret))).toEqual([]);
  }
}

/** Czy aplikacja naprawdę używa tego tokenu – bez tego szukanie go w magazynach niczego by nie dowodziło. */
function expectSentToApi(fetchMock: ReturnType<typeof mockApi>, token: string) {
  const me = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/api/v1/auth/me"))!;
  expect((me[1]?.headers as Record<string, string>).Authorization).toBe(`Bearer ${token}`);
}

/** Token JWT z atrapą podpisu: przeglądarka tylko go odczytuje, podpis sprawdza API. */
function fakeJwt(claims: Record<string, unknown>): string {
  const encode = (value: unknown) => btoa(JSON.stringify(value)).replace(/=+$/, "").replace(/\+/g, "-").replace(/\//g, "_");
  return `${encode({ alg: "RS256", typ: "JWT" })}.${encode(claims)}.podpis`;
}

function renderApp(path: string) {
  return render(<MemoryRouter initialEntries={[path]}><SessionProvider><App /></SessionProvider></MemoryRouter>);
}

describe("token dostępowy poza magazynami przeglądarki", () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });
  afterEach(() => {
    localStorage.clear();
    sessionStorage.clear();
    window.history.replaceState({}, "", "/");
  });

  it("wyszukiwanie znajduje token zapisany w dowolnym z magazynów", () => {
    localStorage.setItem("sesja", JSON.stringify({ access_token: "tajny-token" }));
    expect(() => expectNotStored("tajny-token")).toThrow();
    localStorage.clear();
    sessionStorage.setItem("klucz-tajny-token", "x");
    expect(() => expectNotStored("tajny-token")).toThrow();
  });

  it("logowanie hasłem nie zapisuje tokenu", async () => {
    const fetchMock = mockApi(loginRoutes(makeMe({ role: "board" })));
    renderApp("/login");
    await userEvent.type(await screen.findByLabelText("E-mail"), "zarzad@firma.pl");
    await userEvent.type(screen.getByLabelText("Hasło"), "poprawne-haslo");
    await userEvent.click(screen.getByRole("button", { name: "Zaloguj się" }));
    await screen.findByRole("link", { name: "Panel: Zarząd" });

    expectSentToApi(fetchMock, "test-token");
    expectNotStored("test-token", "poprawne-haslo");
  });

  it("logowanie przez Keycloak zapisuje tylko stan PKCE na czas przekierowania, nigdy tokenów", async () => {
    const now = Math.floor(Date.now() / 1000);
    const accessToken = fakeJwt({ sub: "kc-1", typ: "Bearer", exp: now + 300 });
    const idToken = fakeJwt({ iss: ISSUER, aud: CLIENT_ID, sub: "kc-1", iat: now, exp: now + 300 });
    const fetchMock = mockApi({
      "GET /api/v1/auth/config": { body: { mode: "oidc", issuer: ISSUER, client_id: CLIENT_ID } },
      "GET /api/v1/auth/me": { body: makeMe({ role: "board" }) },
      "GET /realms/riskledger/.well-known/openid-configuration": {
        body: {
          issuer: ISSUER,
          authorization_endpoint: `${ISSUER}/protocol/openid-connect/auth`,
          token_endpoint: `${ISSUER}/protocol/openid-connect/token`,
        },
      },
      "POST /realms/riskledger/protocol/openid-connect/token": {
        body: { access_token: accessToken, id_token: idToken, refresh_token: "token-odswiezania", token_type: "Bearer", expires_in: 300 },
      },
    });

    // Wyjście do Keycloaka: to samo żądanie, które wysyła signinRedirect, bez opuszczania strony (jsdom tego nie umie).
    const { settings } = createUserManager({ issuer: ISSUER, clientId: CLIENT_ID });
    const request = await new OidcClient(settings).createSigninRequest({ url_state: "/board" });
    const state = new URL(request.url).searchParams.get("state")!;   // „id;adres powrotu”, w magazynie pod samym id

    // W localStorage (domyślny stateStore biblioteki) czeka teraz stan logowania: `state` i `code_verifier`.
    // To nie jest token dostępowy: jednorazowy sekret PKCE musi przetrwać przekierowanie, bez kodu z Keycloaka
    // nic nie daje i znika po powrocie.
    expect(storedTexts().some((text) => text.includes(state.split(";")[0]))).toBe(true);
    expect(storedTexts().some((text) => text.includes("code_verifier"))).toBe(true);
    expect(storedTexts().some((text) => text.includes("access_token"))).toBe(false);

    // Powrót z Keycloaka z kodem autoryzacyjnym.
    const callback = `${CALLBACK_PATH}?code=kod-autoryzacyjny&state=${encodeURIComponent(state)}`;
    window.history.replaceState({}, "", callback);
    renderApp(callback);
    await screen.findByRole("link", { name: "Panel: Zarząd" });

    expectSentToApi(fetchMock, accessToken);
    expectNotStored(accessToken, idToken, "token-odswiezania", "access_token", "code_verifier");
  });

  it("UserManager trzyma użytkownika z tokenami w InMemoryWebStorage", () => {
    const { userStore } = createUserManager({ issuer: ISSUER, clientId: CLIENT_ID }).settings;
    expect(userStore).toBeInstanceOf(WebStorageStateStore);
    // Pole prywatne biblioteki – publicznego odczytu magazynu nie ma.
    expect((userStore as unknown as { _store: unknown })._store).toBeInstanceOf(InMemoryWebStorage);
  });
});
