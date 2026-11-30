import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router";

import type { Role } from "../api/types";
import { HOME_BY_ROLE } from "../auth/roles";
import { useCurrentUser, useSession } from "../auth/session";
import { Layout } from "./Layout";
import { Card } from "../shared/ui";
import { ROLE_LABEL } from "../shared/lib/labels";
import AdminDashboard from "../features/dashboards/AdminDashboard";
import AssetsPage from "../features/assets/AssetsPage";
import AssetDetailPage from "../features/assets/AssetDetailPage";
import ThreatsPage from "../features/threats/ThreatsPage";
import RiskDetailPage from "../features/risks/RiskDetailPage";
import RisksPage from "../features/risks/RisksPage";
import PlansPage from "../features/plans/PlansPage";
import RiskSettingsPage from "../features/risk-settings/RiskSettingsPage";
import DelegationsPage from "../features/delegations/DelegationsPage";
import FindingsPage from "../features/findings/FindingsPage";
import SoaPage from "../features/soa/SoaPage";
import AuditorDashboard from "../features/dashboards/AuditorDashboard";
import BoardDashboard from "../features/dashboards/BoardDashboard";
import ChangePasswordPage from "../features/account/ChangePasswordPage";
import EmployeeDashboard from "../features/dashboards/EmployeeDashboard";
import LoginPage from "../features/account/LoginPage";
import KeycloakCallback from "../features/account/KeycloakCallback";
import { CALLBACK_PATH } from "../auth/oidc";
import RiskManagerDashboard from "../features/dashboards/RiskManagerDashboard";

function RequireAuth({ children }: { children: ReactNode }) {
  const { user, mode } = useSession();
  const location = useLocation();
  // Przy Keycloaku sesja może się jeszcze przywracać (ciche logowanie po odświeżeniu) – nie wyrzucamy na logowanie.
  if (mode === null) return <p className="p-8 text-center text-sm text-slate-500">Ładowanie…</p>;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  // Hasło od administratora: API i tak odrzuci inne operacje, więc od razu pokazujemy formularz zmiany.
  if (user.must_change_password) return <ChangePasswordPage />;
  return <>{children}</>;
}

/** Strażnik trasy po stronie UI. Właściwa kontrola dostępu odbywa się w API. */
function RequireRole({ role, children }: { role: Role; children: ReactNode }) {
  const user = useCurrentUser();
  if (user.role !== role) {
    return (
      <Card title="Brak dostępu (403)">
        <p className="text-sm text-slate-600">
          Ten panel jest dostępny dla roli „{ROLE_LABEL[role]}”. Twoja rola: „{ROLE_LABEL[user.role]}”.
        </p>
      </Card>
    );
  }
  return <>{children}</>;
}

/** Strażnik trasy według `abilities` z API (np. admin nie ma dostępu do danych biznesowych). */
function RequireAbility({ ability, children }: { ability: string; children: ReactNode }) {
  const user = useCurrentUser();
  if (!user.abilities?.[ability]) {
    return (
      <Card title="Brak dostępu (403)">
        <p className="text-sm text-slate-600">Twoja rola („{ROLE_LABEL[user.role]}”) nie ma dostępu do tego widoku.</p>
      </Card>
    );
  }
  return <>{children}</>;
}

function HomeRedirect() {
  const user = useCurrentUser();
  return <Navigate to={HOME_BY_ROLE[user.role]} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path={CALLBACK_PATH} element={<KeycloakCallback />} />
      <Route element={<RequireAuth><Layout /></RequireAuth>}>
        <Route index element={<HomeRedirect />} />
        <Route path="admin" element={<RequireRole role="admin"><AdminDashboard /></RequireRole>} />
        <Route path="board" element={<RequireRole role="board"><BoardDashboard /></RequireRole>} />
        <Route path="employee" element={<RequireRole role="employee"><EmployeeDashboard /></RequireRole>} />
        <Route path="auditor" element={<RequireRole role="auditor"><AuditorDashboard /></RequireRole>} />
        <Route path="risk-manager" element={<RequireRole role="risk_manager"><RiskManagerDashboard /></RequireRole>} />
        <Route path="assets" element={<RequireAbility ability="list_assets"><AssetsPage /></RequireAbility>} />
        <Route path="assets/:id" element={<RequireAbility ability="list_assets"><AssetDetailPage /></RequireAbility>} />
        <Route path="threats" element={<RequireAbility ability="list_threats"><ThreatsPage /></RequireAbility>} />
        <Route path="risks" element={<RequireAbility ability="list_risks"><RisksPage /></RequireAbility>} />
        <Route path="risks/:id" element={<RequireAbility ability="list_risks"><RiskDetailPage /></RequireAbility>} />
        <Route path="plans" element={<RequireAbility ability="list_plans"><PlansPage /></RequireAbility>} />
        <Route path="risk-settings" element={<RequireAbility ability="view_risk_settings"><RiskSettingsPage /></RequireAbility>} />
        <Route path="delegations" element={<RequireAbility ability="list_delegations"><DelegationsPage /></RequireAbility>} />
        <Route path="findings" element={<RequireAbility ability="list_findings"><FindingsPage /></RequireAbility>} />
        <Route path="soa" element={<RequireAbility ability="view_soa"><SoaPage /></RequireAbility>} />
        <Route path="*" element={<HomeRedirect />} />
      </Route>
    </Routes>
  );
}
