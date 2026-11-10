import type { ReactNode } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import type { Role } from "./api/types";
import { HOME_BY_ROLE } from "./auth/roles";
import { useCurrentUser, useSession } from "./auth/session";
import { Layout } from "./components/Layout";
import { Card } from "./components/ui";
import { ROLE_LABEL } from "./lib/labels";
import AdminDashboard from "./pages/AdminDashboard";
import AuditorDashboard from "./pages/AuditorDashboard";
import BoardDashboard from "./pages/BoardDashboard";
import ChangePasswordPage from "./pages/ChangePasswordPage";
import EmployeeDashboard from "./pages/EmployeeDashboard";
import LoginPage from "./pages/LoginPage";
import RiskManagerDashboard from "./pages/RiskManagerDashboard";

function RequireAuth({ children }: { children: ReactNode }) {
  const { user } = useSession();
  if (!user) return <Navigate to="/login" replace />;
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

function HomeRedirect() {
  const user = useCurrentUser();
  return <Navigate to={HOME_BY_ROLE[user.role]} replace />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth><Layout /></RequireAuth>}>
        <Route index element={<HomeRedirect />} />
        <Route path="admin" element={<RequireRole role="admin"><AdminDashboard /></RequireRole>} />
        <Route path="board" element={<RequireRole role="board"><BoardDashboard /></RequireRole>} />
        <Route path="employee" element={<RequireRole role="employee"><EmployeeDashboard /></RequireRole>} />
        <Route path="auditor" element={<RequireRole role="auditor"><AuditorDashboard /></RequireRole>} />
        <Route path="risk-manager" element={<RequireRole role="risk_manager"><RiskManagerDashboard /></RequireRole>} />
        <Route path="*" element={<HomeRedirect />} />
      </Route>
    </Routes>
  );
}
