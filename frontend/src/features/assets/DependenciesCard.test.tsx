import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";

import type { Asset } from "../../api/types";
import { mockApi } from "../../test/api";
import { DependenciesCard } from "./DependenciesCard";

const asset = (overrides: Partial<Asset> = {}) => ({
  id: 7, name: "Serwer bazy", asset_type: "hardware", classification: "internal", confidentiality: 1, integrity: 1,
  availability: 2, effective_confidentiality: 3, effective_integrity: 2, effective_availability: 2, criticality: 3,
  criticality_inherited: true, owner_id: null, location: null, description: null, created_at: "2026-11-01T10:00:00Z",
  archived_at: null, my_relation: [], suggested_impact: 5, supports: [{ id: 1, name: "Baza klientów" }],
  supported_by: [{ id: 9, name: "Szafa serwerowa" }], can: { manage_dependencies: true }, ...overrides,
}) as unknown as Asset;

const OTHERS = [asset({ id: 1, name: "Baza klientów" }), asset({ id: 2, name: "Dane kadrowe" }), asset()];

describe("zależności aktywów", () => {
  it("pokazuje oba kierunki i proponuje tylko aktywa, których jeszcze nie wspiera", async () => {
    mockApi({ "GET /api/v1/assets": { body: OTHERS } });
    render(<MemoryRouter><DependenciesCard asset={asset()} onChanged={() => {}} /></MemoryRouter>);
    expect(screen.getByRole("link", { name: "Baza klientów" })).toHaveAttribute("href", "/assets/1");
    expect(screen.getByRole("link", { name: "Szafa serwerowa" })).toBeInTheDocument();
    const select = screen.getByRole("combobox", { name: "To aktywo wspiera" });
    expect(await screen.findByRole("option", { name: "Dane kadrowe" })).toBeInTheDocument();
    // Ani samo aktywo, ani już wspierane nie są do wyboru.
    expect(Array.from((select as HTMLSelectElement).options).map((o) => o.text)).toEqual(["— wybierz aktywo —", "Dane kadrowe"]);
  });

  it("dodaje i usuwa zależność, po czym odświeża aktywo", async () => {
    const fetchMock = mockApi({
      "GET /api/v1/assets": { body: OTHERS },
      "POST /api/v1/assets/7/dependencies": { status: 201, body: asset() },
      "DELETE /api/v1/assets/7/dependencies/1": { body: asset({ supports: [] }) },
    });
    const onChanged = vi.fn();
    render(<MemoryRouter><DependenciesCard asset={asset()} onChanged={onChanged} /></MemoryRouter>);
    const user = userEvent.setup();
    await screen.findByRole("option", { name: "Dane kadrowe" });
    await user.selectOptions(screen.getByRole("combobox", { name: "To aktywo wspiera" }), "2");
    await user.click(screen.getByRole("button", { name: "Dodaj zależność" }));
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === "POST");
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ primary_asset_id: 2 });
    await user.click(screen.getByRole("button", { name: "Usuń zależność od Baza klientów" }));
    expect(onChanged).toHaveBeenCalledTimes(2);
  });

  it("bez uprawnień tylko podgląd", () => {
    mockApi({ "GET /api/v1/assets": { body: OTHERS } });
    render(<MemoryRouter><DependenciesCard asset={asset({ can: { manage_dependencies: false } })} onChanged={() => {}} /></MemoryRouter>);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
