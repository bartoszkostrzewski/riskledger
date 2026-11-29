// Podmienione API dla testów: `fetch` odpowiada według tabeli tras, bez sieci i bez backendu.
import { vi } from "vitest";

import type { Me } from "../api/types";

export interface MockResponse {
  status?: number;
  body?: unknown;
  headers?: Record<string, string>;
}

type Handler = MockResponse | ((request: { url: URL; init: RequestInit }) => MockResponse);

/**
 * `routes`: klucz "METODA /ścieżka" (bez query) → odpowiedź. Nieznana trasa → 404, żeby test nie przeszedł
 * przypadkiem na danych, których nikt nie zadeklarował. Zwraca mock `fetch` do sprawdzania wywołań.
 */
const DEFAULT_ROUTES: Record<string, Handler> = {
  "GET /api/v1/auth/config": { body: { mode: "local", issuer: null, client_id: null } },
};

export function mockApi(routes: Record<string, Handler>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input));
    // Sposób logowania: domyślnie hasło w aplikacji, chyba że test poda własną odpowiedź.
    const handler = routes[`${init.method ?? "GET"} ${url.pathname}`] ?? DEFAULT_ROUTES[`${init.method ?? "GET"} ${url.pathname}`];
    const response = typeof handler === "function" ? handler({ url, init }) : handler;
    const { status = 200, body = null, headers = {} } = response ?? { status: 404, body: { detail: "Nie ma takiej trasy w teście" } };
    return new Response(status === 204 ? null : JSON.stringify(body), {
      status, headers: { "Content-Type": "application/json", ...headers },
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** Zalogowana osoba w kształcie odpowiedzi GET /auth/me. */
export function makeMe(overrides: Partial<Me> = {}): Me {
  return {
    id: 1, email: "rm@firma.pl", full_name: "Rita Manager", role: "risk_manager", is_active: true,
    must_change_password: false, locked_until: null, created_at: "2026-11-01T10:00:00Z", my_relation: ["self"], can: {}, abilities: {},
    ...overrides,
  } as Me;
}

/** Trasy logowania: token i /auth/me dla podanej osoby. */
export const loginRoutes = (me: Me): Record<string, Handler> => ({
  "POST /api/v1/auth/login": { body: { access_token: "test-token", token_type: "bearer", expires_in: 3600 } },
  "GET /api/v1/auth/me": { body: me },
});
