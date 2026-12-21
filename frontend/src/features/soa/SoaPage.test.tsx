import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";

import type { Me, SoaVersion, SoaVersionDetail } from "../../api/types";
import { makeMe, mockApi } from "../../test/api";
import SoaPage from "./SoaPage";

let currentUser: Me = makeMe();
vi.mock("../../auth/session", () => ({ useCurrentUser: () => currentUser }));

const COUNTS = { applicable: 2, excluded: 0, implemented: 0, partially_implemented: 0, planned: 0, not_implemented: 0, incomplete: 2 };

function version(overrides: Partial<SoaVersionDetail> = {}): SoaVersionDetail {
  return {
    id: 5, version: null, status: "draft", current: false, change_summary: null, created_by_name: "Rita Manager",
    created_at: "2026-11-29T10:00:00Z", submitted_by_name: null, submitted_at: null, decided_by_name: null,
    decided_at: null, decision_note: null, counts: COUNTS, can: { edit: true, submit: true, approve: false, reject: false },
    entries: [
      { control_code: "A.5.1", title: "Policies for information security", theme: "Organizational", applicable: true,
        implementation: null, justification: null, complete: false, linked_risks: [] },
      { control_code: "A.8.13", title: "Information backup", theme: "Technological", applicable: true,
        implementation: null, justification: null, complete: false,
        linked_risks: [{ risk_id: 3, asset_name: "Baza klientów", threat_name: "Ransomware", plan_id: 1, plan_title: "Kopie", plan_status: "in_progress" }] },
    ],
    ...overrides,
  } as SoaVersionDetail;
}

const summary = (v: SoaVersionDetail): SoaVersion => {
  const { entries: _entries, ...rest } = v;
  return rest;
};

function renderPage(ui: ReactNode = <SoaPage />) {
  return render(<MemoryRouter>{ui}</MemoryRouter>);
}

describe("SoaPage", () => {
  it("bez deklaracji: Risk Manager zakłada wersję roboczą", async () => {
    currentUser = makeMe({ abilities: { view_soa: true, edit_soa: true, download_soa: true } });
    const draft = version();
    let versions: SoaVersion[] = [];
    const fetchMock = mockApi({
      "GET /api/v1/soa/versions": () => ({ body: versions }),
      "POST /api/v1/soa/versions": () => { versions = [summary(draft)]; return { status: 201, body: draft }; },
      "GET /api/v1/soa/versions/5": { body: draft },
    });
    renderPage();
    expect(await screen.findByText(/Nie ma jeszcze deklaracji stosowania/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Nowa wersja robocza" }));

    expect(await screen.findByText("Information backup")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /R-3 Baza klientów/ })).toHaveAttribute("href", "/risks/3");
    expect(fetchMock.mock.calls.some(([, init]) => init?.method === "POST")).toBe(true);
    // Nowej wersji nie da się założyć, gdy jest już robocza.
    expect(screen.getByRole("button", { name: "Nowa wersja robocza" })).toBeDisabled();
  });

  it("edycja pozycji wysyła zastosowanie, stan wdrożenia i uzasadnienie", async () => {
    currentUser = makeMe({ abilities: { view_soa: true, edit_soa: true } });
    const draft = version();
    let patched: unknown = null;
    mockApi({
      "GET /api/v1/soa/versions": { body: [summary(draft)] },
      "GET /api/v1/soa/versions/5": { body: draft },
      "PATCH /api/v1/soa/versions/5/entries/A.8.13": ({ init }) => {
        patched = JSON.parse(String(init.body));
        return { body: draft };
      },
    });
    renderPage();
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "Edytuj A.8.13" }));
    // Niekompletnej pozycji nie da się zapisać – widać, czego brakuje.
    expect(screen.getByRole("button", { name: "Zapisz pozycję" })).toBeDisabled();
    expect(screen.getByText("Aby zapisać, uzupełnij: stan wdrożenia, uzasadnienie włączenia.")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Stan wdrożenia"), "partially_implemented");
    await user.type(screen.getByLabelText("Uzasadnienie włączenia"), "Kopie wymagane dla baz klientów");
    await user.click(screen.getByRole("button", { name: "Zapisz pozycję" }));
    expect(patched).toEqual({ applicable: true, implementation: "partially_implemented",
                              justification: "Kopie wymagane dla baz klientów" });

    // Filtr „Tylko niekompletne” i liczba pozycji w tytule tabeli.
    expect(screen.getByRole("heading", { name: "Kontrole (2 z 2)" })).toBeInTheDocument();
  });

  it("wysłanie jest zablokowane, dopóki są niekompletne pozycje", async () => {
    currentUser = makeMe({ abilities: { view_soa: true, edit_soa: true } });
    const draft = version();
    mockApi({ "GET /api/v1/soa/versions": { body: [summary(draft)] }, "GET /api/v1/soa/versions/5": { body: draft } });
    renderPage();
    expect(await screen.findByText(/Do uzupełnienia: 2 pozycji/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Wyślij do zatwierdzenia" })).toBeDisabled();
  });

  it("zarząd zatwierdza po potwierdzeniu w oknie dialogowym", async () => {
    currentUser = makeMe({ role: "board", abilities: { view_soa: true, download_soa: true } });
    const pending = version({
      status: "pending", change_summary: "Pierwsza wersja deklaracji", submitted_by_name: "Rita Manager",
      submitted_at: "2026-11-29T11:00:00Z", counts: { ...COUNTS, incomplete: 0 },
      can: { edit: false, submit: false, approve: true, reject: true },
    });
    const approved = version({ ...pending, status: "approved", version: 1, current: true, can: {} });
    let decided = "";
    mockApi({
      "GET /api/v1/soa/versions": { body: [summary(pending)] },
      "GET /api/v1/soa/versions/5": { body: pending },
      "POST /api/v1/soa/versions/5/approve": ({ url }) => { decided = url.pathname; return { body: approved }; },
    });
    renderPage();
    const user = userEvent.setup();
    expect(await screen.findByText(/Pierwsza wersja deklaracji/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edytuj A.5.1" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Zatwierdź" }));
    const dialog = screen.getByRole("dialog", { name: "Zatwierdzić deklarację stosowania?" });
    await user.click(within(dialog).getByRole("button", { name: "Zatwierdź" }));
    expect(decided).toBe("/api/v1/soa/versions/5/approve");
  });
});
