// Warstwa danych dla stron. Część hooków czyta już API, reszta zwraca mocki do czasu
// powstania endpointów – wtedy podmieniamy implementację tutaj, a strony zostają bez zmian.
import { useCallback, useEffect, useState } from "react";

import * as mock from "../mocks/data";
import { apiGet } from "./client";
import type { Asset, AuditLogEntry, DirectoryEntry, MitigationPlan, Risk, RoleRequest, Threat, User } from "./types";

export interface Loadable<T> {
  data: T;
  loading: boolean;
  error: string | null;
  source: "api" | "mock";
}

const fromMock = <T,>(data: T): Loadable<T> => ({ data, loading: false, error: null, source: "mock" });

/** GET z API ze stanem ładowania/błędu i możliwością przeładowania (np. po zapisie). */
export function useApi<T>(path: string, initial: T) {
  const [state, setState] = useState<{ data: T; loading: boolean; error: string | null }>({
    data: initial,
    loading: true,
    error: null,
  });
  const [version, setVersion] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    setState((s) => ({ ...s, loading: true, error: null }));
    apiGet<T>(path, ctrl.signal)
      .then((data) => setState({ data, loading: false, error: null }))
      .catch((e: Error) => {
        if (e.name !== "AbortError") setState((s) => ({ ...s, loading: false, error: e.message }));
      });
    return () => ctrl.abort();
  }, [path, version]);

  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return { ...state, source: "api" as const, reload };
}

const NO_USERS: User[] = [];
const NO_ENTRIES: AuditLogEntry[] = [];
const NO_REQUESTS: RoleRequest[] = [];

// ── Z API ──
/** Pełna lista kont: admin (zarządzanie) i audytor (odczyt, A.5.18). */
export const useManagedUsers = () => useApi<User[]>("/api/v1/users", NO_USERS);

/** Audit log. Audytor widzi całość, pracownik tylko własne działania (API zawęża samo). */
export const useAuditLog = (query = "") =>
  useApi<AuditLogEntry[]>(`/api/v1/audit-log${query ? `?${query}` : ""}`, NO_ENTRIES);

/** Wnioski o role: admin (składa), zarząd (rozpatruje), audytor (odczyt). */
export const useRoleRequests = () => useApi<RoleRequest[]>("/api/v1/role-requests", NO_REQUESTS);

// ── Mocki (brak endpointów) ──
/** Katalog osób do wyświetlania nazwisk w mockowanych danych (odpowiedzialni, autorzy zdarzeń). */
export const useUserDirectory = (): Loadable<DirectoryEntry[]> => fromMock(mock.users);
export const useAssets = (): Loadable<Asset[]> => fromMock(mock.assets);
export const useThreats = (): Loadable<Threat[]> => fromMock(mock.threats);
export const useRisks = (): Loadable<Risk[]> => fromMock(mock.risks);
export const usePlans = (): Loadable<MitigationPlan[]> => fromMock(mock.plans);

/** Właściciel, którego aktywa pokazujemy, dopóki aktywa pochodzą z mocków. */
export const DEMO_OWNER_ID = 3;

/** GET /health – działa bez logowania. */
export function useHealth() {
  const [state, setState] = useState<{ status: "loading" | "ok" | "down"; detail?: string }>({ status: "loading" });

  useEffect(() => {
    const ctrl = new AbortController();
    apiGet<{ status: string; database: string }>("/health", ctrl.signal)
      .then((r) => setState({ status: r.status === "ok" ? "ok" : "down", detail: `baza: ${r.database}` }))
      .catch((e: Error) => {
        if (e.name !== "AbortError") setState({ status: "down", detail: e.message });
      });
    return () => ctrl.abort();
  }, []);

  return state;
}
