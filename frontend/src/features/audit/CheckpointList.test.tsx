import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import type { AuditCheckpoint, CheckpointCheck } from "../../api/types";
import { mockApi } from "../../test/api";
import { CheckpointList } from "./CheckpointList";

const checkpoint = (overrides: Partial<AuditCheckpoint>): AuditCheckpoint => ({
  id: 1, created_at: "2026-12-16T02:00:00Z", last_entry_id: 140, chain_hash: "a".repeat(64), entries: 140,
  hash_version: 2, status: "timestamped", gen_time: "2026-12-16T02:00:01Z", tsa_name: "Testowy TSA",
  tsa_url: "https://tsa.test", error: null, can: { download_statement: true, download_token: true }, ...overrides,
});

const check = (overrides: Partial<CheckpointCheck>): CheckpointCheck => ({
  source: "database", id: 1, created_at: null, last_entry_id: 140, chain_hash: "a".repeat(64), status: "timestamped",
  gen_time: null, tsa_name: null, chain_matches: true, token_valid: true, logged: true, file_present: true,
  problem: null, note: null, ok: true, ...overrides,
});

const LIST = [
  checkpoint({ id: 2, status: "tsa_failed", gen_time: null, error: "brak połączenia z TSA",
    can: { download_statement: true, download_token: false } }),
  checkpoint({ id: 1 }),
];

describe("punkty kontrolne audit logu", () => {
  it("pokazuje status znacznika czasu i pozwala pobrać token tylko tam, gdzie jest", () => {
    render(<CheckpointList checkpoints={LIST} />);
    expect(screen.getByText("znacznik czasu TSA")).toBeInTheDocument();
    expect(screen.getByText("bez znacznika (TSA niedostępny)")).toBeInTheDocument();
    expect(screen.getByText("brak połączenia z TSA")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Pobierz token TSA punktu #2" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Pobierz token TSA punktu #1" })).toBeEnabled();
    expect(screen.getAllByText("nie sprawdzono")).toHaveLength(2);       // przed weryfikacją
  });

  it("pokazuje wynik weryfikacji każdego punktu i punkty z plików, których nie ma w bazie", () => {
    render(<CheckpointList checkpoints={LIST} checks={[
      check({ id: 1, ok: false, chain_matches: false, problem: "Wpis #140 ma inny hash niż w chwili punktu kontrolnego" }),
      check({ id: 2, status: "tsa_failed", token_valid: null }),
      check({ source: "file", id: null, ok: false, problem: "Punkt kontrolny z pliku checkpoint-x.json nie istnieje w bazie" }),
    ]} />);
    expect(screen.getByText(/NIEZGODNY: Wpis #140 ma inny hash/)).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("nie istnieje w bazie");
    expect(screen.getByText("zgodny")).toBeInTheDocument();
  });

  it("pobiera token TSA z API", async () => {
    const fetchMock = mockApi({
      "GET /api/v1/audit-log/checkpoints/1/tsr": {
        body: "DER", headers: { "Content-Type": "application/timestamp-reply", "Content-Disposition": 'attachment; filename="checkpoint-1.tsr"' },
      },
    });
    URL.createObjectURL = () => "blob:x";
    URL.revokeObjectURL = () => {};
    render(<CheckpointList checkpoints={LIST} />);
    await userEvent.click(screen.getByRole("button", { name: "Pobierz token TSA punktu #1" }));
    expect(fetchMock.mock.calls.some(([url]) => String(url).endsWith("/api/v1/audit-log/checkpoints/1/tsr"))).toBe(true);
  });
});
