import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";

import type { DirectoryEntry, Me } from "../../api/types";
import { makeMe, mockApi } from "../../test/api";
import FindingsPage from "./FindingsPage";

let currentUser: Me = makeMe();
vi.mock("../../auth/session", () => ({ useCurrentUser: () => currentUser }));

const person = (id: number, role: string, is_active = true) =>
  ({ id, full_name: `Osoba ${id}`, role, is_active, email: null, eligible_for: [] }) as unknown as DirectoryEntry;

function renderWith(directory: DirectoryEntry[]) {
  mockApi({
    "GET /api/v1/findings": { body: [] },
    "GET /api/v1/users/directory": { body: directory },
  });
  render(<MemoryRouter><FindingsPage /></MemoryRouter>);
}

const NOTE = /Do kontroli ustaleń potrzebni są co najmniej dwaj aktywni audytorzy/;

describe("FindingsPage – liczba audytorów", () => {
  it("jeden aktywny audytor: komunikat, że ustaleń nie da się zamknąć", async () => {
    currentUser = makeMe({ role: "auditor" });
    renderWith([person(1, "auditor"), person(2, "auditor", false), person(3, "risk_manager")]);
    expect(await screen.findByText(NOTE)).toHaveTextContent("jest jeden");
  });

  it("dwaj aktywni audytorzy: bez komunikatu", async () => {
    currentUser = makeMe({ role: "auditor" });
    renderWith([person(1, "auditor"), person(2, "auditor")]);
    expect(await screen.findByText("Ustalenia (0)")).toBeInTheDocument();
    expect(screen.queryByText(NOTE)).not.toBeInTheDocument();
  });

  it("pracownik nie widzi komunikatu – nie jego decyzja", async () => {
    currentUser = makeMe({ role: "employee" });
    renderWith([person(1, "auditor")]);
    expect(await screen.findByText("Ustalenia (0)")).toBeInTheDocument();
    expect(screen.queryByText(NOTE)).not.toBeInTheDocument();
  });
});
