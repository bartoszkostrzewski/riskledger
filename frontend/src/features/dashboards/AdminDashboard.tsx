import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { useHealth, useManagedUsers, useRoleRequests } from "../../api/hooks";
import type { Role } from "../../api/types";
import { MAX_RECOMMENDED_ADMINS } from "../../auth/roles";
import { useSession } from "../../auth/session";
import { CreateUserForm } from "../users/CreateUserForm";
import { UserTable } from "../users/UserTable";
import { RoleRequestForm } from "../role-requests/RoleRequestForm";
import { RoleRequestTable } from "../role-requests/RoleRequestTable";
import { Badge, Card, PageHeader, StatCard, StatGrid } from "../../shared/ui";
import { ROLE_LABEL } from "../../shared/lib/labels";

/**
 * Panel administratora: konta, role i stan systemu. Bez danych biznesowych (aktywa, ryzyka) i bez audit logu –
 * te widzi odpowiednio Risk Manager i Audytor (rozdział obowiązków).
 */
export default function AdminDashboard() {
  // Tryb logowania z /auth/config: przy Keycloaku zamiast nadawania hasła – link do zmiany wysyłany e-mailem.
  const { mode } = useSession();
  const users = useManagedUsers();
  const requests = useRoleRequests();
  const health = useHealth();

  const active = users.data.filter((u) => u.is_active);
  const byRole = (Object.keys(ROLE_LABEL) as Role[]).map((r) => ({
    role: ROLE_LABEL[r],
    count: active.filter((u) => u.role === r).length,
  }));
  const admins = active.filter((u) => u.role === "admin");
  const userCount = (n: number) => (users.loading && users.data.length === 0 ? "…" : n);

  return (
    <>
      <PageHeader title="Panel administratora" subtitle="Konta, role i stan systemu" />

      <StatGrid>
        <StatCard label="Aktywne konta" value={userCount(active.length)} />
        <StatCard label="Konta nieaktywne" value={userCount(users.data.length - active.length)} />
        <StatCard
          label="Konta administratorów"
          value={userCount(admins.length)}
          tone={admins.length > MAX_RECOMMENDED_ADMINS ? "warning" : "good"}
          hint={admins.length > MAX_RECOMMENDED_ADMINS
            ? `Więcej niż ${MAX_RECOMMENDED_ADMINS} – ogranicz liczbę adminów`
            : `Zalecane: najwyżej ${MAX_RECOMMENDED_ADMINS}`}
        />
        <StatCard label="Role uprzywilejowane" value={userCount(active.filter((u) => u.role !== "employee").length)} hint="admin, RM, zarząd, audytor" />
      </StatGrid>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Użytkownicy" className="lg:col-span-2">
          {users.error ? (
            <p className="text-sm text-red-700">Nie udało się pobrać listy kont: {users.error}</p>
          ) : (
            <UserTable users={users.data} onChanged={users.reload} keycloak={mode === "oidc"} />
          )}
        </Card>

        <Card title="Nowe konto">
          <CreateUserForm onCreated={users.reload} />
        </Card>

        <Card title="Wniosek o rolę uprzywilejowaną">
          <RoleRequestForm users={users.data} onCreated={requests.reload} />
        </Card>

        <Card title="Wnioski o role" className="lg:col-span-2">
          {requests.error
            ? <p className="text-sm text-red-700">Nie udało się pobrać wniosków: {requests.error}</p>
            : <RoleRequestTable requests={requests.data} />}
        </Card>

        <Card title="Stan systemu">
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between">
              <dt className="text-slate-500">API backendu</dt>
              <dd>
                {health.status === "loading" && <Badge>Sprawdzanie…</Badge>}
                {health.status === "ok" && <Badge className="bg-emerald-100 text-emerald-800 ring-emerald-600/20">✓ Działa</Badge>}
                {health.status === "down" && <Badge className="bg-red-100 text-red-800 ring-red-600/20">✕ Niedostępne</Badge>}
              </dd>
            </div>
            {health.detail && (
              <div className="flex justify-between">
                <dt className="text-slate-500">Szczegóły</dt>
                <dd className="text-right text-slate-700">{health.detail}</dd>
              </div>
            )}
          </dl>
        </Card>

        <Card title="Aktywni użytkownicy wg ról">
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={byRole} layout="vertical" margin={{ left: 8, right: 16 }}>
                <CartesianGrid horizontal={false} stroke="#e2e8f0" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 12, fill: "#64748b" }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="role" width={120} tick={{ fontSize: 12, fill: "#334155" }} axisLine={false} tickLine={false} />
                <Tooltip cursor={{ fill: "#f1f5f9" }} formatter={(v) => [v, "Użytkownicy"]} />
                <Bar dataKey="count" fill="#475569" radius={[0, 4, 4, 0]} barSize={18} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>
    </>
  );
}
