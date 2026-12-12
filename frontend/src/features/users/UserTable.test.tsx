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
