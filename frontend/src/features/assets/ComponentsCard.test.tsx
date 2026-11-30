import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { describe, expect, it, vi } from "vitest";

import type { Asset, AssetComponent, Me } from "../../api/types";
import { makeMe, mockApi } from "../../test/api";
import { RiskCreateForm } from "../risks/RiskCreateForm";
import { ComponentsCard, riskDraftFrom } from "./ComponentsCard";

let currentUser: Me = makeMe();
vi.mock("../../auth/session", () => ({ useCurrentUser: () => currentUser }));

const ASSET = {
  id: 4, name: "Portal klienta", asset_type: "software", classification: "confidential", confidentiality: 3, integrity: 2,
  availability: 2, criticality: 3, owner_id: 2, location: null, description: null, created_at: "2026-11-01T10:00:00Z",
  archived_at: null, my_relation: [], suggested_impact: 5,
  can: { edit: true, report_risk: true, manage_components: true, scan_vulnerabilities: true },
} as unknown as Asset;

const COMPONENT = {
  id: 9, asset_id: 4, ecosystem: "PyPI", name: "django", version: "4.2.1", last_scanned_at: "2026-11-30T08:00:00Z",
  scan_error: null, can: { edit: true, remove: true },
  vulnerabilities: [{
    osv_id: "GHSA-crit", cve_ids: ["CVE-2026-0002"], summary: "Wstrzyknięcie SQL w ORM", severity_level: "critical",
    cvss_score: 9.8, fixed_versions: ["4.2.9"], url: "https://osv.dev/vulnerability/GHSA-crit", detected_at: "2026-11-30T08:00:00Z",
  }],
} as unknown as AssetComponent;

describe("pakiety i podatności", () => {
  it("szkic ryzyka z podatności: zagrożenie TH-07, identyfikatory, pakiet i poprawka", () => {
    expect(riskDraftFrom(ASSET, COMPONENT, COMPONENT.vulnerabilities[0])).toEqual({
      assetId: 4, threatCode: "TH-07", description: "Wstrzyknięcie SQL w ORM",
      vulnerability: "CVE-2026-0002, GHSA-crit w pakiecie PyPI django 4.2.1. Poprawka w wersji: 4.2.9.",
    });
  });

  it("pokazuje podatności pakietu i przekazuje szkic ryzyka", async () => {
    mockApi({ "GET /api/v1/assets/4/components": { body: [COMPONENT] } });
    const onCreateRisk = vi.fn();
    render(<MemoryRouter><ComponentsCard asset={ASSET} onCreateRisk={onCreateRisk} /></MemoryRouter>);
    const user = userEvent.setup();
    expect(await screen.findByText("krytyczna · CVSS 9.8")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "django" }));
    expect(screen.getByRole("link", { name: "GHSA-crit" })).toHaveAttribute("href", "https://osv.dev/vulnerability/GHSA-crit");
    expect(screen.getByText("Poprawka w wersji: 4.2.9")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Utwórz ryzyko z tej podatności" }));
    expect(onCreateRisk).toHaveBeenCalledWith(expect.objectContaining({ threatCode: "TH-07", assetId: 4 }));
  });

  it("dodaje pakiet i blokuje skan na żądanie bez uprawnienia", async () => {
    let posted: unknown = null;
    mockApi({
      "GET /api/v1/assets/4/components": { body: [] },
      "POST /api/v1/assets/4/components": ({ init }) => { posted = JSON.parse(String(init.body)); return { status: 201, body: COMPONENT }; },
    });
    const owner = { ...ASSET, can: { ...ASSET.can, scan_vulnerabilities: false } } as Asset;
    render(<MemoryRouter><ComponentsCard asset={owner} onCreateRisk={vi.fn()} /></MemoryRouter>);
    const user = userEvent.setup();
    expect(await screen.findByRole("button", { name: "Sprawdź teraz w OSV.dev" })).toBeDisabled();
    await user.selectOptions(screen.getByLabelText("Ekosystem"), "npm");
    await user.type(screen.getByLabelText("Nazwa pakietu"), " lodash ");
    await user.type(screen.getByLabelText("Wersja"), "4.17.20");
    await user.click(screen.getByRole("button", { name: "Dodaj pakiet" }));
    expect(posted).toEqual({ ecosystem: "npm", name: "lodash", version: "4.17.20" });
  });

  it("formularz ryzyka przyjmuje szkic: aktywo, zagrożenie po kodzie i opis podatności", async () => {
    currentUser = makeMe({ role: "employee", abilities: { create_risk: true } });
    mockApi({
      "GET /api/v1/assets": { body: [ASSET] },
      "GET /api/v1/threats": { body: [{ id: 1, code: "TH-01", name: "Pożar" }, { id: 7, code: "TH-07", name: "Wykorzystanie podatności oprogramowania" }] },
      "GET /api/v1/users/directory": { body: [] },
    });
    render(<MemoryRouter><RiskCreateForm initial={riskDraftFrom(ASSET, COMPONENT, COMPONENT.vulnerabilities[0])}
      onCreated={vi.fn()} onCancel={vi.fn()} /></MemoryRouter>);
    expect(await screen.findByRole("option", { name: /TH-07/ })).toBeInTheDocument();
    expect(screen.getByLabelText("Zagrożenie")).toHaveValue("7");
    expect(screen.getByLabelText("Aktywo")).toHaveValue("4");
    expect(screen.getByLabelText("Podatność (opcjonalnie)")).toHaveValue(
      "CVE-2026-0002, GHSA-crit w pakiecie PyPI django 4.2.1. Poprawka w wersji: 4.2.9.");
  });
});
