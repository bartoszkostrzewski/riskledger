import { useEffect } from "react";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useNavigate, type NavigateFunction } from "react-router";
import { describe, expect, it } from "vitest";

import type { Me } from "../api/types";
import { SessionProvider } from "../auth/session";
import { loginRoutes, makeMe, mockApi } from "../test/api";
import App from "./App";

// Nawigacja „z zewnątrz” po zalogowaniu (jak wpisanie adresu), bez przechodzenia przez logowanie od nowa.
const router: { navigate?: NavigateFunction } = {};
const navigate = (to: string) => router.navigate?.(to);
function NavigationProbe() {
  const nav = useNavigate();
  useEffect(() => {
    router.navigate = nav;
  });
  return null;
}

function renderApp(path = "/") {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <SessionProvider>
        <App />
        <NavigationProbe />
      </SessionProvider>
    </MemoryRouter>,
  );
}

async function logIn(me: Me, extraRoutes = {}) {
  mockApi({ ...loginRoutes(me), ...extraRoutes });
  renderApp("/login");
  const user = userEvent.setup();
  await user.type(await screen.findByLabelText("E-mail"), me.email);
  await user.type(screen.getByLabelText("Hasło"), "poprawne-haslo");
  await user.click(screen.getByRole("button", { name: "Zaloguj się" }));
  return user;
}

describe("logowanie", () => {
  it("bez sesji każda trasa prowadzi do logowania", async () => {
    mockApi({});
    renderApp("/risks");
    expect(await screen.findByRole("button", { name: "Zaloguj się" })).toBeInTheDocument();
  });

  it("po zalogowaniu trafiamy do panelu swojej roli", async () => {
    await logIn(makeMe({ role: "board", full_name: "Zofia Zarząd" }));
    expect(await screen.findByRole("link", { name: "Panel: Zarząd" })).toBeInTheDocument();
  });

  it("pierwszy przystanek klawiatury pomija menu i prowadzi do treści", async () => {
    const user = await logIn(makeMe());
    await screen.findByRole("link", { name: /^Panel:/ });
    await user.tab();
    const skip = screen.getByRole("link", { name: "Przejdź do treści" });
    expect(skip).toHaveFocus();
    expect(skip).toHaveAttribute("href", "#main");
    expect(screen.getByRole("main")).toHaveAttribute("id", "main");
    expect(screen.getByRole("navigation", { name: "Menu główne" })).toBeInTheDocument();
  });

  it("wysyła dane jako formularz OAuth2 (username, password)", async () => {
    await logIn(makeMe());
    await screen.findByRole("link", { name: /^Panel:/ });
    const calls = (fetch as unknown as { mock: { calls: [string, RequestInit][] } }).mock.calls;
    const [, init] = calls.find(([url]) => String(url).endsWith("/api/v1/auth/login"))!;
    const body = new URLSearchParams(String(init.body));
    expect(body.get("username")).toBe("rm@firma.pl");
    expect(body.get("password")).toBe("poprawne-haslo");
  });

  it("odrzucone logowanie pokazuje komunikat i czyści hasło", async () => {
    mockApi({ "POST /api/v1/auth/login": { status: 401, body: { detail: "Nieprawidłowy e-mail lub hasło" } } });
    renderApp("/login");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("E-mail"), "ktos@firma.pl");
    await user.type(screen.getByLabelText("Hasło"), "zle-haslo");
    await user.click(screen.getByRole("button", { name: "Zaloguj się" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Nieprawidłowy e-mail lub hasło");
    expect(screen.getByLabelText("Hasło")).toHaveValue("");
  });

  it("hasło od administratora: zamiast aplikacji formularz zmiany hasła", async () => {
    await logIn(makeMe({ must_change_password: true }));
    expect(await screen.findByRole("heading", { name: "Ustaw własne hasło" })).toBeInTheDocument();
  });
});

describe("strażnicy tras", () => {
  it("panel innej roli: 403 z wyjaśnieniem", async () => {
    await logIn(makeMe({ role: "employee" }));
    await screen.findByRole("link", { name: /^Panel:/ });
    act(() => navigate("/admin"));
    expect(screen.getByRole("heading", { name: "Brak dostępu (403)" })).toBeInTheDocument();
    expect(screen.getByText(/dostępny dla roli „Administrator”/)).toBeInTheDocument();
  });

  it("widok bez uprawnienia z `abilities`: 403 i brak linku w menu", async () => {
    await logIn(makeMe({ role: "admin", abilities: { list_assets: false } }));
    await screen.findByRole("link", { name: /^Panel:/ });
    expect(screen.queryByRole("link", { name: "Aktywa" })).not.toBeInTheDocument();
    act(() => navigate("/assets"));
    expect(screen.getByText(/nie ma dostępu do tego widoku/)).toBeInTheDocument();
  });

  it("z uprawnieniem widok się otwiera", async () => {
    await logIn(makeMe({ role: "employee", abilities: { list_assets: true } }), {
      "GET /api/v1/assets": { body: [], headers: { "X-Total-Count": "0" } },
      "GET /api/v1/users/directory": { body: [] },
    });
    await screen.findByRole("link", { name: /^Panel:/ });
    act(() => navigate("/assets"));
    expect(await screen.findByRole("heading", { name: "Aktywa" })).toBeInTheDocument();
    expect(screen.queryByText(/Brak dostępu/)).not.toBeInTheDocument();
  });
});
