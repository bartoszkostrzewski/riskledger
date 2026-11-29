import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../app/App";
import { loginRoutes, makeMe, mockApi } from "../test/api";
import { SessionProvider } from "./session";

const MINUTE = 60_000;

async function logInWithTokenFor(minutes: number) {
  mockApi({
    ...loginRoutes(makeMe({ role: "employee" })),
    "POST /api/v1/auth/login": { body: { access_token: "t", token_type: "bearer", expires_in: minutes * 60 } },
  });
  render(<MemoryRouter initialEntries={["/login"]}><SessionProvider><App /></SessionProvider></MemoryRouter>);
  const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
  await user.type(await screen.findByLabelText("E-mail"), "jan@firma.pl");
  await user.type(screen.getByLabelText("Hasło"), "poprawne-haslo");
  await user.click(screen.getByRole("button", { name: "Zaloguj się" }));
  await screen.findByRole("link", { name: /^Panel:/ });
  // Efekty po zalogowaniu czekają w harmonogramie Reacta na (fałszywy) zegar – uruchamiamy je przed odliczaniem.
  await wait(0);
  return user;
}

function wait(ms: number) {
  return act(async () => {
    vi.advanceTimersByTime(ms);
  });
}
const warning = () => screen.queryByText(/Sesja wygaśnie o/);

describe("ostrzeżenie przed wygaśnięciem sesji", () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("pojawia się 5 minut przed końcem i odlicza czas", async () => {
    await logInWithTokenFor(10);
    expect(warning()).toBeNull();

    await wait(5 * MINUTE + 2_000);
    expect(screen.getByText(/Sesja wygaśnie o \d{2}:\d{2}/)).toBeInTheDocument();
    expect(screen.getByText(/\(4:5\d\)/)).toBeInTheDocument();
    expect(screen.getByText(/niezapisane dane przepadną/)).toBeInTheDocument();

    await wait(60_000);
    expect(screen.getByText(/\(3:5\d\)/)).toBeInTheDocument();
  });

  it("„Rozumiem” chowa ostrzeżenie do ostatniej minuty", async () => {
    const user = await logInWithTokenFor(10);
    await wait(5 * MINUTE + 1_000);
    await user.click(screen.getByRole("button", { name: "Rozumiem" }));
    expect(warning()).toBeNull();

    await wait(3 * MINUTE);
    expect(warning()).toBeNull();
    await wait(MINUTE);
    expect(screen.getByText(/Sesja wygaśnie o/)).toBeInTheDocument();
  });

  it("po wygaśnięciu wylogowuje z komunikatem na ekranie logowania", async () => {
    await logInWithTokenFor(10);
    await wait(10 * MINUTE);
    expect(screen.getByRole("button", { name: "Zaloguj się" })).toBeInTheDocument();
    expect(screen.getByText("Sesja wygasła. Zaloguj się ponownie.")).toBeInTheDocument();
    expect(warning()).toBeNull();
  });

  it("„Wyloguj teraz” kończy sesję od razu", async () => {
    const user = await logInWithTokenFor(10);
    await wait(6 * MINUTE);
    await user.click(screen.getByRole("button", { name: "Wyloguj teraz" }));
    expect(screen.getByRole("button", { name: "Zaloguj się" })).toBeInTheDocument();
  });

  it("krótki token: ostrzeżenie od razu po zalogowaniu", async () => {
    await logInWithTokenFor(3);
    await wait(1_000);
    expect(screen.getByText(/Sesja wygaśnie o/)).toBeInTheDocument();
  });
});
