import { beforeEach, describe, expect, it } from "vitest";

import { isUnseen, loadSeen, markSeen } from "./seenAssets";

const before = { id: 1, created_at: "2020-01-01T00:00:00Z" };
const later = (id: number) => ({ id, created_at: new Date(Date.now() + 60_000).toISOString() });

describe("seenAssets", () => {
  beforeEach(() => localStorage.clear());

  it("aktywa sprzed pierwszego wejścia nie są oznaczane jako nowe", () => {
    expect(isUnseen(loadSeen(7), before)).toBe(false);
  });

  it("nowe aktywo przestaje być nowe po otwarciu – tylko dla tej osoby", () => {
    loadSeen(7);
    loadSeen(8);
    const asset = later(42);
    expect(isUnseen(loadSeen(7), asset)).toBe(true);

    markSeen(7, 42);
    expect(isUnseen(loadSeen(7), asset)).toBe(false);
    expect(isUnseen(loadSeen(8), asset)).toBe(true);
  });
});
