import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import type { User } from "../../api/types";
import { mockApi } from "../../test/api";
import { UserTable } from "./UserTable";

const user = (overrides: Partial<User> = {}) => ({
  id: 3, email: "jan@firma.pl", full_name: "Jan Kowalsky", role: "employee", is_active: true, locked_until: null,
  must_change_password: false, created_at: "2026-11-01T10:00:00Z", my_relation: [],
  can: { edit: true, change_role: true, change_active: true, reset_password: false }, ...overrides,
}) as unknown as User;

describe("edycja imienia i nazwiska", () => {
  it("administrator poprawia literówkę, a tabela się odświeża", async () => {
    const fetchMock = mockApi({ "PATCH /api/v1/users/3": { body: user({ full_name: "Jan Kowalski" }) } });
    const onChanged = vi.fn();
    render(<UserTable users={[user()]} onChanged={onChanged} />);
    const ui = userEvent.setup();

    await ui.click(screen.getByRole("button", { name: "Zmień imię i nazwisko: Jan Kowalsky" }));
    const field = screen.getByRole("textbox", { name: /Imię i nazwisko/ });
    expect(screen.getByRole("button", { name: "Zapisz" })).toBeDisabled();     // bez zmian nie ma czego zapisać
    await ui.clear(field);
    await ui.type(field, "  Jan Kowalski ");
    await ui.click(screen.getByRole("button", { name: "Zapisz" }));

    const patch = fetchMock.mock.calls.find(([, init]) => init?.method === "PATCH");
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ full_name: "Jan Kowalski" });
    expect(onChanged).toHaveBeenCalled();
    expect(screen.queryByRole("textbox", { name: /Imię i nazwisko/ })).not.toBeInTheDocument();
  });

  it("pokazuje błąd z API i zostawia formularz", async () => {
    mockApi({ "PATCH /api/v1/users/3": { status: 422, body: { detail: "Imię i nazwisko: za krótkie" } } });
    render(<UserTable users={[user()]} onChanged={() => {}} />);
    const ui = userEvent.setup();
    await ui.click(screen.getByRole("button", { name: "Zmień imię i nazwisko: Jan Kowalsky" }));
    await ui.type(screen.getByRole("textbox", { name: /Imię i nazwisko/ }), "x");
    await ui.click(screen.getByRole("button", { name: "Zapisz" }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: /Imię i nazwisko/ })).toBeInTheDocument();
  });

  it("bez uprawnienia przycisk jest nieaktywny", () => {
    render(<UserTable users={[user({ can: { edit: false } })]} onChanged={() => {}} />);
    expect(screen.getByRole("button", { name: "Zmień imię i nazwisko: Jan Kowalsky" })).toBeDisabled();
  });
});

describe("odebranie roli", () => {
  const auditor = user({ role: "auditor", email: "jan@mail.pl" });

  it("pyta z e-mailem konta; po anulowaniu nic nie wysyła", async () => {
    const fetchMock = mockApi({});
    render(<UserTable users={[auditor]} onChanged={() => {}} />);
    const ui = userEvent.setup();
    await ui.selectOptions(screen.getByRole("combobox", { name: "Rola: Jan Kowalsky" }), "employee");

    const dialog = screen.getByRole("dialog", { name: "Na pewno odebrać rolę Audytor?" });
    expect(dialog).toHaveTextContent("jan@mail.pl");
    await ui.click(screen.getByRole("button", { name: "Anuluj" }));
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === "PATCH")).toBe(false);
    expect(screen.getByRole("combobox", { name: "Rola: Jan Kowalsky" })).toHaveValue("auditor");
  });

  it("po potwierdzeniu zmienia rolę na Pracownik", async () => {
    const fetchMock = mockApi({ "PATCH /api/v1/users/3": { body: user() } });
    const onChanged = vi.fn();
    render(<UserTable users={[auditor]} onChanged={onChanged} />);
    const ui = userEvent.setup();
    await ui.selectOptions(screen.getByRole("combobox", { name: "Rola: Jan Kowalsky" }), "employee");
    await ui.click(screen.getByRole("button", { name: "Odbierz rolę" }));

    const patch = fetchMock.mock.calls.find(([, init]) => init?.method === "PATCH");
    expect(JSON.parse(String(patch?.[1]?.body))).toEqual({ role: "employee" });
    expect(onChanged).toHaveBeenCalled();
  });
});

describe("hasło tymczasowe (Keycloak)", () => {
  it("nie pyta o hasło, wysyła opcję nowego TOTP i pokazuje wylosowane hasło raz", async () => {
    let sent: unknown = null;
    mockApi({
      "POST /api/v1/users/3/password-reset": ({ init }) => {
        sent = JSON.parse(String(init.body));
        return { body: { email: "jan@firma.pl", temporary_password: "Tmp-haslo-123-Aa1", otp_reset: true } };
      },
    });
    render(<UserTable users={[user({ can: { edit: true, change_active: true, reset_keycloak_password: true } })]}
      onChanged={() => {}} keycloak />);
    const ui = userEvent.setup();

    await ui.click(screen.getByRole("button", { name: "Resetuj hasło" }));
    expect(screen.queryByRole("textbox", { name: /Nowe hasło/ })).not.toBeInTheDocument();
    await ui.click(screen.getByRole("checkbox", { name: /Zgubiony telefon/ }));
    await ui.click(screen.getByRole("button", { name: "Ustaw hasło tymczasowe" }));

    expect(sent).toEqual({ reset_otp: true });
    expect(await screen.findByText(/Hasło tymczasowe dla jan@firma.pl: Tmp-haslo-123-Aa1/)).toBeInTheDocument();
    expect(screen.getByText(/skonfiguruje nowe urządzenie TOTP/)).toBeInTheDocument();
  });
});
