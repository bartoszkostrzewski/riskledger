import type { Role } from "../api/types";

/** Panel startowy każdej roli. */
export const HOME_BY_ROLE: Record<Role, string> = {
  admin: "/admin",
  risk_manager: "/risk-manager",
  employee: "/employee",
  board: "/board",
  auditor: "/auditor",
};

/**
 * Role, które admin nadaje od razu. Pozostałe (Administrator, Risk Manager, Zarząd, Audytor) są uprzywilejowane:
 * wymagają wniosku zatwierdzonego przez członka zarządu.
 */
export const DIRECTLY_GRANTED_ROLES: Role[] = ["employee"];

/** Zalecana maksymalna liczba aktywnych kont administratora (backend: identity/roles.MAX_RECOMMENDED_ADMINS). */
export const MAX_RECOMMENDED_ADMINS = 2;
