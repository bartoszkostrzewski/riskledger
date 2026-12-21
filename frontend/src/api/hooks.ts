// Warstwa danych dla stron: każdy hook czyta API, strony nie wołają fetch bezpośrednio.
import { useCallback, useEffect, useRef, useState } from "react";

import { apiGet, apiGetPage, type Paged } from "./client";
import { useLiveRefresh } from "./liveRefresh";
import type {
  Acceptance, AnnexAControl, Asset, AssetComponent, Assessment, AuditCheckpoint, AuditLogEntry, DashboardSummary, Delegation, DirectoryEntry,
  FairAssessment, FairSummary, Finding,
  MitigationPlan, Risk, RiskMatrix, RiskSettings, RoleRequest, SoaVersion, SoaVersionDetail, Submission, Threat, User,
} from "./types";

/** GET z API ze stanem ładowania/błędu i możliwością przeładowania (np. po zapisie). Pusta ścieżka = nic nie pobieramy. */
export function useApi<T>(path: string, initial: T) {
  return useLoader(path, initial, (signal) => (path ? apiGet<T>(path, signal) : Promise.resolve(initial)));
}

const EMPTY_PAGE: Paged<never> = { items: [], total: 0 };

/** Strona listy z API (`skip`/`limit` w `path`) z liczbą wszystkich pasujących rekordów. */
function usePagedApi<T>(path: string) {
  return useLoader<Paged<T>>(path, EMPTY_PAGE, (signal) => apiGetPage<T>(path, signal));
}

/**
 * Poprzednie dane zostają widoczne podczas ładowania kolejnej strony (bez migania tabeli).
 *
 * `loading` nie jest osobnym stanem ustawianym w efekcie: wynika z porównania, dla jakiego żądania
 * (ścieżka + numer przeładowania) mamy już odpowiedź. Dzięki temu efekt tylko pobiera dane.
 *
 * Odświeżenie w tle (`useLiveRefresh`: powrót do okna, co minutę) zmienia tylko `tick`, a nie `request`,
 * więc nie włącza `loading` – widok niczego nie chowa, a nowe dane po prostu podmieniają stare.
 */
function useLoader<T>(path: string, initial: T, load: (signal: AbortSignal) => Promise<T>) {
  const [version, setVersion] = useState(0);
  const [tick, setTick] = useState(0);
  const request = `${version}:${path}`;
  const [state, setState] = useState<{ request: string | null; data: T; error: string | null }>({
    request: null,
    data: initial,
    error: null,
  });
  // Funkcja ładująca zależy tylko od `path`, więc wystarczy jej najnowsza wersja z ostatniego renderu.
  const loadRef = useRef(load);
  useEffect(() => {
    loadRef.current = load;
  });

  useEffect(() => {
    const ctrl = new AbortController();
    loadRef.current(ctrl.signal)
      .then((data) => setState({ request, data, error: null }))
      .catch((e: Error) => {
        if (e.name !== "AbortError") setState((s) => ({ ...s, request, error: e.message }));
      });
    return () => ctrl.abort();
  }, [request, tick]);

  useLiveRefresh(useCallback(() => setTick((t) => t + 1), []), path !== "");
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  const loading = state.request !== request;
  return { data: state.data, loading, error: loading ? null : state.error, reload };
}

const NO_USERS: User[] = [];
const NO_ENTRIES: AuditLogEntry[] = [];
const NO_CHECKPOINTS: AuditCheckpoint[] = [];
const NO_REQUESTS: RoleRequest[] = [];
const NO_ASSETS: Asset[] = [];
const NO_DIRECTORY: DirectoryEntry[] = [];
const NO_THREATS: Threat[] = [];
const NO_RISKS: Risk[] = [];
const NO_ASSESSMENTS: Assessment[] = [];
const NO_PLANS: MitigationPlan[] = [];
const NO_SUBMISSIONS: Submission[] = [];
const NO_CONTROLS: AnnexAControl[] = [];
const NO_SETTINGS: RiskSettings[] = [];
const NO_ACCEPTANCES: Acceptance[] = [];
const NO_DELEGATIONS: Delegation[] = [];
const NO_FINDINGS: Finding[] = [];
const NO_COMPONENTS: AssetComponent[] = [];
const NO_FAIR: FairAssessment[] = [];
const NO_SOA_VERSIONS: SoaVersion[] = [];

// ── Z API ──
/** Pełna lista kont: admin (zarządzanie) i audytor (odczyt, A.5.18). */
export const useManagedUsers = () => useApi<User[]>("/api/v1/users", NO_USERS);

/** Audit log. Audytor widzi całość, pracownik tylko własne działania (API zawęża samo). */
/** Zapisane punkty kontrolne audit logu (tylko audytor), najnowsze pierwsze. */
export const useAuditCheckpoints = () => useApi<AuditCheckpoint[]>("/api/v1/audit-log/checkpoints", NO_CHECKPOINTS);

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

/** Jedno aktywo (także zarchiwizowane – historia ryzyk nadal się do niego odwołuje). */
export const useAsset = (id: number) => useApi<Asset | null>(`/api/v1/assets/${id}`, null);

/** Pakiety aktywa z podatnościami (OSV.dev), najpoważniejsze pierwsze. */
export const useAssetComponents = (id: number) =>
  useApi<AssetComponent[]>(`/api/v1/assets/${id}/components`, NO_COMPONENTS);

/** Analizy FAIR ryzyka, najnowsza pierwsza. */
export const useRiskFair = (id: number) => useApi<FairAssessment[]>(`/api/v1/risks/${id}/fair`, NO_FAIR);

/** Łączna ekspozycja w PLN i największe ryzyka (dane widoczne dla zalogowanej osoby). */
export const useFairSummary = () => useApi<FairSummary | null>("/api/v1/dashboard/fair", null);

export const useRisk = (id: number) => useApi<Risk | null>(`/api/v1/risks/${id}`, null);

/** Historia ocen ryzyka, najnowsza pierwsza. */
export const useRiskAssessments = (id: number) => useApi<Assessment[]>(`/api/v1/risks/${id}/assessments`, NO_ASSESSMENTS);

/** Plany mitygacji widoczne dla zalogowanej osoby. `query` np. "risk_id=3" albo "overdue=true". */
export const usePlans = (query = "") =>
  useApi<MitigationPlan[]>(`/api/v1/plans?limit=200${query ? `&${query}` : ""}`, NO_PLANS);

// ── Rejestry ze stronicowaniem: filtry, sortowanie i strona liczone w API (`query` z useListParams) ──
export const useAssetPage = (query: string) => usePagedApi<Asset>(`/api/v1/assets?${query}`);
export const useThreatPage = (query: string) => usePagedApi<Threat>(`/api/v1/threats?${query}`);
export const useRiskPage = (query: string) => usePagedApi<Risk>(`/api/v1/risks?${query}`);
export const usePlanPage = (query: string) => usePagedApi<MitigationPlan>(`/api/v1/plans?${query}`);

/** Zgłoszenia wykonania zadania z decyzjami, najnowsze pierwsze. */
export const usePlanSubmissions = (id: number) => useApi<Submission[]>(`/api/v1/plans/${id}/submissions`, NO_SUBMISSIONS);

/** Kontrole ISO/IEC 27001:2022 Annex A do wyboru w planie. */
export const useAnnexAControls = () => useApi<AnnexAControl[]>("/api/v1/plans/annex-a-controls", NO_CONTROLS);

/** Wersje apetytu i progów: obowiązująca, oczekujący wniosek, odrzucone; najnowsze pierwsze. */
export const useRiskSettingsVersions = () => useApi<RiskSettings[]>("/api/v1/risk-settings/versions", NO_SETTINGS);

/** Akceptacje ryzyka, najnowsze pierwsze. */
export const useRiskAcceptances = (riskId: number) =>
  useApi<Acceptance[]>(`/api/v1/risks/${riskId}/acceptances`, NO_ACCEPTANCES);

/** Macierz 5×5 liczona w API: `inherent` (nieodłączne) albo `residual` (szczątkowe). */
export const useRiskMatrix = (mode: "inherent" | "residual" = "inherent") =>
  useApi<RiskMatrix | null>(`/api/v1/risks/matrix?mode=${mode}`, null);

/** Ustalenia audytowe widoczne dla zalogowanej osoby (pracownik: te, za których działania odpowiada). */
export const useFindings = () => useApi<Finding[]>("/api/v1/findings", NO_FINDINGS);

/** Zastępstwa widoczne dla zalogowanej osoby (pracownik: te, w których jest stroną). */
export const useDelegations = () => useApi<Delegation[]>("/api/v1/delegations", NO_DELEGATIONS);

/** Liczniki dla paneli liczone w API. */
export const useDashboardSummary = () => useApi<DashboardSummary | null>("/api/v1/dashboard/summary", null);

/** Wersje deklaracji stosowania, najnowsze pierwsze (`current` = obowiązująca). */
export const useSoaVersions = () => useApi<SoaVersion[]>("/api/v1/soa/versions", NO_SOA_VERSIONS);

/** Wersja deklaracji z 93 pozycjami Annex A i powiązanymi ryzykami; `id` null = nic nie wybrano. */
export const useSoaVersion = (id: number | null) =>
  useApi<SoaVersionDetail | null>(id ? `/api/v1/soa/versions/${id}` : "", null);

/** Kolejki akceptacji, np. "status=pending" (zarząd), "status=review_required", "exception_only=true" (audytor). */
export const useAcceptances = (query = "") =>
  useApi<Acceptance[]>(`/api/v1/acceptances${query ? `?${query}` : ""}`, NO_ACCEPTANCES);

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
