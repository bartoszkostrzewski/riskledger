// Warstwa danych dla stron. Część hooków czyta już API, reszta zwraca mocki do czasu
// powstania endpointów – wtedy podmieniamy implementację tutaj, a strony zostają bez zmian.
import { useCallback, useEffect, useState } from "react";

import * as mock from "../mocks/data";
import { apiGet } from "./client";
import type { Asset, Assessment, AuditLogEntry, DirectoryEntry, MitigationPlan, Risk, RoleRequest, Threat, User } from "./types";
import type { SampleRisk } from "../mocks/data";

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
const NO_ASSETS: Asset[] = [];
const NO_DIRECTORY: DirectoryEntry[] = [];
const NO_THREATS: Threat[] = [];
const NO_RISKS: Risk[] = [];
const NO_ASSESSMENTS: Assessment[] = [];

// ── Z API ──
/** Pełna lista kont: admin (zarządzanie) i audytor (odczyt, A.5.18). */
export const useManagedUsers = () => useApi<User[]>("/api/v1/users", NO_USERS);

/** Audit log. Audytor widzi całość, pracownik tylko własne działania (API zawęża samo). */
export const useAuditLog = (query = "") =>
  useApi<AuditLogEntry[]>(`/api/v1/audit-log${query ? `?${query}` : ""}`, NO_ENTRIES);

/** Wnioski o role: admin (składa), zarząd (rozpatruje), audytor (odczyt). */
export const useRoleRequests = () => useApi<RoleRequest[]>("/api/v1/role-requests", NO_REQUESTS);

/** Aktywa widoczne dla zalogowanej osoby; `can` i `my_relation` przy każdym rekordzie. */
export const useAssets = (includeArchived = false) =>
  useApi<Asset[]>(`/api/v1/assets?limit=200${includeArchived ? "&include_archived=true" : ""}`, NO_ASSETS);

/** Katalog osób (bez e-maili): nazwiska w tabelach i wybór właściciela (`eligible_for`). */
export const useUserDirectory = () => useApi<DirectoryEntry[]>("/api/v1/users/directory", NO_DIRECTORY);

/** Katalog zagrożeń, posortowany po kodzie. */
export const useThreats = (includeArchived = false) =>
  useApi<Threat[]>(`/api/v1/threats?limit=200${includeArchived ? "&include_archived=true" : ""}`, NO_THREATS);

/** Ryzyka widoczne dla zalogowanej osoby (API zawęża: pracownik widzi tylko swoje). `query` np. "status=identified". */
export const useRisks = (query = "") => useApi<Risk[]>(`/api/v1/risks?limit=200${query ? `&${query}` : ""}`, NO_RISKS);

export const useRisk = (id: number) => useApi<Risk | null>(`/api/v1/risks/${id}`, null);

/** Historia ocen ryzyka, najnowsza pierwsza. */
export const useRiskAssessments = (id: number) => useApi<Assessment[]>(`/api/v1/risks/${id}/assessments`, NO_ASSESSMENTS);

// ── Mocki (brak endpointów) ──
// Przykładowe plany wskazują na przykładowe ryzyka, aktywa i osoby, więc karty planów korzystają
// z tego samego, spójnego zestawu, a nie z prawdziwych danych.
export const useSampleAssets = (): Loadable<Asset[]> => fromMock(mock.assets);
export const useSampleDirectory = (): Loadable<DirectoryEntry[]> => fromMock(mock.users);
export const useSampleThreats = (): Loadable<Threat[]> => fromMock(mock.threats);
export const useSampleRisks = (): Loadable<SampleRisk[]> => fromMock(mock.risks);
export const usePlans = (): Loadable<MitigationPlan[]> => fromMock(mock.plans);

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
