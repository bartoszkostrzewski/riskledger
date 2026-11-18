import { act, renderHook } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter, useLocation } from "react-router";
import { describe, expect, it } from "vitest";

import { useListParams } from "./listParams";

function setup(url: string, defaults?: Record<string, string>) {
  const wrapper = ({ children }: { children: ReactNode }) => <MemoryRouter initialEntries={[url]}>{children}</MemoryRouter>;
  return renderHook(() => ({ list: useListParams<"name" | "-name" | "due_date">("name", defaults), location: useLocation() }), { wrapper });
}

const query = (search: string) => Object.fromEntries(new URLSearchParams(search));

describe("useListParams", () => {
  it("czyta filtry, sortowanie i stronę z URL i liczy skip/limit dla API", () => {
    const { result } = setup("/assets?q=crm&sort=-name&page=3&size=50");
    expect(result.current.list.get("q")).toBe("crm");
    expect(result.current.list.sort).toBe("-name");
    expect(query(result.current.list.apiQuery({ q: "crm", mine: false, type: "" }))).toEqual({
      sort: "-name", skip: "100", limit: "50", q: "crm",
    });
  });

  it("zmiana filtra wraca na pierwszą stronę, a wartości domyślne nie trafiają do URL", () => {
    const { result } = setup("/plans?page=4&sort=-name", { status: "open" });
    act(() => result.current.list.set({ status: "all", mine: true }));
    expect(query(result.current.location.search)).toEqual({ sort: "-name", status: "all", mine: "true" });
    act(() => result.current.list.set({ status: "open", mine: false }));
    expect(query(result.current.location.search)).toEqual({ sort: "-name" });
    expect(result.current.list.get("status")).toBe("open");
    act(() => result.current.list.setSort("name"));
    expect(result.current.location.search).toBe("");
  });

  it("nieobsługiwana wielkość strony i zła strona wracają do wartości domyślnych", () => {
    const { result } = setup("/risks?size=1000&page=-2");
    expect(result.current.list.size).toBe(25);
    expect(result.current.list.page).toBe(1);
  });
});
