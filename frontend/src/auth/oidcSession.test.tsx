import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "../app/App";
import { makeMe, mockApi } from "../test/api";
import { SessionProvider } from "./session";

// Podmieniony klient OIDC: zachowanie Keycloaka ustawia każdy test.
const keycloak = vi.hoisted(() => ({
  signinSilent: vi.fn(),
  signinRedirect: vi.fn(),
  signinRedirectCallback: vi.fn(),
  signoutRedirect: vi.fn(),
  removeUser: vi.fn(),
  events: { addUserLoaded: vi.fn(), addSilentRenewError: vi.fn() },
}));
vi.mock("./oidc", () => ({
  CALLBACK_PATH: "/auth/callback",
  SILENT_PATH: "/auth/silent",
  createUserManager: vi.fn(() => keycloak),
}));

const OIDC_CONFIG = { mode: "oidc", issuer: "http://localhost:8080/realms/riskledger", client_id: "riskledger-frontend" };
const oidcUser = (token = "kc-token", urlState?: string, sub = "kc-1") => ({ access_token: token, url_state: urlState, profile: { sub } });

function renderApp(path = "/") {
  return render(<MemoryRouter initialEntries={[path]}><SessionProvider><App /></SessionProvider></MemoryRouter>);
}

describe("logowanie przez Keycloak", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    keycloak.signinRedirect.mockResolvedValue(undefined);
    keycloak.removeUser.mockResolvedValue(undefined);
    keycloak.signoutRedirect.mockResolvedValue(undefined);
  });

  it("bez sesji w Keycloaku: przycisk przekierowuje do Keycloaka i zapamiętuje, dokąd wrócić", async () => {
    keycloak.signinSilent.mockRejectedValue(new Error("login_required"));
    mockApi({ "GET /api/v1/auth/config": { body: OIDC_CONFIG } });
    renderApp("/risks");
    await userEvent.click(await screen.findByRole("button", { name: "Zaloguj się przez Keycloak" }));
    expect(keycloak.signinRedirect).toHaveBeenCalledWith({ url_state: "/risks", prompt: undefined });
    expect(screen.queryByLabelText("Hasło")).not.toBeInTheDocument();   // brak formularza hasła
  });

  it("po odświeżeniu strony sesja wraca bez logowania (ciche logowanie), token idzie do API", async () => {
    keycloak.signinSilent.mockResolvedValue(oidcUser("kc-token-1"));
    const fetchMock = mockApi({
      "GET /api/v1/auth/config": { body: OIDC_CONFIG },
      "GET /api/v1/auth/me": { body: makeMe({ role: "board" }) },
    });
    renderApp("/board");
    expect(await screen.findByRole("link", { name: "Panel: Zarząd" })).toBeInTheDocument();
    const me = fetchMock.mock.calls.find(([url]) => String(url).endsWith("/api/v1/auth/me"))!;
    expect((me[1]?.headers as Record<string, string>).Authorization).toBe("Bearer kc-token-1");
  });

  it("odnowiony token innego konta (logowanie w innej karcie) wylogowuje kartę zamiast podmienić osobę", async () => {
    keycloak.signinSilent.mockResolvedValue(oidcUser("kc-token-1", undefined, "kc-pracownik"));
    mockApi({
      "GET /api/v1/auth/config": { body: OIDC_CONFIG },
      "GET /api/v1/auth/me": { body: makeMe({ role: "board" }) },
    });
    renderApp("/board");
    expect(await screen.findByRole("link", { name: "Panel: Zarząd" })).toBeInTheDocument();
    const onRenewed = keycloak.events.addUserLoaded.mock.calls[0][0];

    // Ta sama osoba: zwykłe odnowienie, sesja trwa.
    act(() => onRenewed(oidcUser("kc-token-2", undefined, "kc-pracownik")));
    expect(screen.getByRole("link", { name: "Panel: Zarząd" })).toBeInTheDocument();

    act(() => onRenewed(oidcUser("kc-token-3", undefined, "kc-risk-manager")));
    expect(await screen.findByText(/zalogowano się na inne konto/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Zaloguj się przez Keycloak" })).toBeInTheDocument();
    expect(keycloak.removeUser).toHaveBeenCalled();
  });

  it("administrator bez kodu TOTP: komunikat i ponowne logowanie z wymuszonym pytaniem", async () => {
    keycloak.signinSilent.mockResolvedValue(oidcUser());
    mockApi({
      "GET /api/v1/auth/config": { body: OIDC_CONFIG },
      "GET /api/v1/auth/me": { status: 403, body: { detail: "Konto administratora wymaga logowania z drugim składnikiem", code: "mfa_required" } },
    });
    renderApp("/admin");
    expect(await screen.findByRole("alert")).toHaveTextContent("wymaga logowania z drugim składnikiem");
    expect(keycloak.removeUser).toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Zaloguj się przez Keycloak" }));
    expect(keycloak.signinRedirect).toHaveBeenCalledWith(expect.objectContaining({ prompt: "login" }));
  });

  it("powrót z Keycloaka kończy logowanie i wraca na zapamiętaną stronę", async () => {
    keycloak.signinRedirectCallback.mockResolvedValue(oidcUser("kc-token-2", "/assets"));
    mockApi({
      "GET /api/v1/auth/config": { body: OIDC_CONFIG },
      "GET /api/v1/auth/me": { body: makeMe({ role: "employee", abilities: { list_assets: true } }) },
      "GET /api/v1/assets": { body: [], headers: { "X-Total-Count": "0" } },
      "GET /api/v1/users/directory": { body: [] },
    });
    // Sesja sprawdza prawdziwy adres przeglądarki (MemoryRouter go nie zmienia).
    window.history.pushState({}, "", "/auth/callback");
    try {
      renderApp("/auth/callback");
      expect(await screen.findByRole("heading", { name: "Aktywa" })).toBeInTheDocument();
      expect(keycloak.signinSilent).not.toHaveBeenCalled();   // na stronie powrotu nie próbujemy cichego logowania
    } finally {
      window.history.pushState({}, "", "/");
    }
  });

  it("wylogowanie kończy też sesję w Keycloaku", async () => {
    keycloak.signinSilent.mockResolvedValue(oidcUser());
    mockApi({ "GET /api/v1/auth/config": { body: OIDC_CONFIG }, "GET /api/v1/auth/me": { body: makeMe({ role: "board" }) } });
    renderApp("/board");
    await userEvent.click(await screen.findByRole("button", { name: "Wyloguj" }));
    expect(keycloak.signoutRedirect).toHaveBeenCalledOnce();
  });
});
