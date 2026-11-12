import { createContext, useContext, type ReactNode } from "react";

import { useApi } from "../api/hooks";
import type { RiskSettings } from "../api/types";
import { useCurrentUser } from "../auth/session";

const Context = createContext<{ settings: RiskSettings | null; reload: () => void }>({ settings: null, reload: () => {} });

function Loader({ children }: { children: ReactNode }) {
  const { data, reload } = useApi<RiskSettings | null>("/api/v1/risk-settings", null);
  return <Context.Provider value={{ settings: data, reload }}>{children}</Context.Provider>;
}

/**
 * Obowiązujący apetyt i progi, pobierane raz po zalogowaniu. Konta bez dostępu do danych biznesowych
 * (administrator) ich nie pobierają – `settings` jest wtedy null.
 */
export function RiskSettingsProvider({ children }: { children: ReactNode }) {
  const user = useCurrentUser();
  if (!user.abilities?.view_risk_settings) return <>{children}</>;
  return <Loader>{children}</Loader>;
}

export const useRiskSettings = () => useContext(Context);
