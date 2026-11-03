import type { Role } from "../api/types";

/** Panel startowy każdej roli. */
export const HOME_BY_ROLE: Record<Role, string> = {
  admin: "/admin",
  risk_manager: "/risk-manager",
  asset_owner: "/owner",
  board: "/board",
};
