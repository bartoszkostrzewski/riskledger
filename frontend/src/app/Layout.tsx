import { NavLink, Outlet } from "react-router";

import { HOME_BY_ROLE } from "../auth/roles";
import { useCurrentUser, useSession } from "../auth/session";
import { ROLE_LABEL } from "../shared/lib/labels";
import { DelegationNotice } from "../features/delegations/DelegationNotice";
import { RiskSettingsProvider } from "../shared/RiskSettingsContext";
import { SessionExpiryWarning } from "../auth/SessionExpiryWarning";

export function Layout() {
  const user = useCurrentUser();
  const { logout } = useSession();
  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `block rounded-md px-3 py-2 text-sm ${isActive ? "bg-slate-700 text-white" : "text-slate-300 hover:bg-slate-800"}`;

  return (
    <div className="min-h-screen md:flex">
      {/* Pierwszy element dla klawiatury: pozwala ominąć menu i przejść od razu do treści strony. */}
      <a href="#main"
        className="sr-only z-50 rounded-md bg-white px-3 py-2 text-sm font-medium text-slate-900 shadow focus:not-sr-only focus:fixed focus:left-3 focus:top-3">
        Przejdź do treści
      </a>
      {/* Od md pasek stoi w miejscu (sticky, wysokość okna): menu jest widoczne przy przewijaniu długich stron. */}
      <aside className="dark-surface border-b border-slate-200 bg-slate-900 text-slate-100 md:sticky md:top-0 md:h-screen md:w-60 md:shrink-0 md:overflow-y-auto md:border-b-0">
        <div className="px-5 py-4">
          <p className="text-lg font-semibold">RiskLedger</p>
          <p className="text-xs text-slate-400">ISO/IEC 27001 · 27005</p>
        </div>
        <nav aria-label="Menu główne" className="px-3 pb-4">
          <NavLink to={HOME_BY_ROLE[user.role]} className={linkClass}>Panel: {ROLE_LABEL[user.role]}</NavLink>
          {user.abilities?.list_assets && <NavLink to="/assets" className={linkClass}>Aktywa</NavLink>}
          {user.abilities?.list_risks && <NavLink to="/risks" className={linkClass}>Ryzyka</NavLink>}
          {user.abilities?.list_plans && <NavLink to="/plans" className={linkClass}>Plany mitygacji</NavLink>}
          {user.abilities?.view_risk_settings && <NavLink to="/risk-settings" className={linkClass}>Apetyt na ryzyko</NavLink>}
          {user.abilities?.list_delegations && <NavLink to="/delegations" className={linkClass}>Zastępstwa</NavLink>}
          {user.abilities?.view_soa && <NavLink to="/soa" className={linkClass}>Deklaracja stosowania</NavLink>}
          {user.abilities?.list_findings && <NavLink to="/findings" className={linkClass}>Ustalenia audytowe</NavLink>}
          {user.abilities?.list_threats && <NavLink to="/threats" className={linkClass}>Zagrożenia</NavLink>}
        </nav>
      </aside>

      <div className="min-w-0 flex-1">
        <header className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-3 md:px-8">
          <div>
            <p className="text-sm font-medium">{user.full_name}</p>
            <p className="text-xs text-slate-500">{user.email} · {ROLE_LABEL[user.role]}</p>
          </div>
          <button
            type="button"
            onClick={() => logout()}
            className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-50"
          >
            Wyloguj
          </button>
        </header>
        <main id="main" tabIndex={-1} className="mx-auto max-w-7xl px-4 py-6 focus:outline-none md:px-8">
          {user.abilities?.list_delegations && <DelegationNotice />}
          <RiskSettingsProvider><Outlet /></RiskSettingsProvider>
          <SessionExpiryWarning />
        </main>
      </div>
    </div>
  );
}
