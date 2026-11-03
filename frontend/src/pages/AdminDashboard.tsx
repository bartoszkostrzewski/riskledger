import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { useAssets, useAuditLog, useHealth, useManagedUsers, useThreats, useUserDirectory } from "../api/hooks";
import type { Role } from "../api/types";
import { useCurrentUser } from "../auth/session";
import { CreateUserForm } from "../components/admin/CreateUserForm";
import { UserTable } from "../components/admin/UserTable";
import { Badge, Card, MockNotice, MockTag, PageHeader, StatCard, StatGrid, Table, td } from "../components/ui";
import { ASSET_TYPE_LABEL, formatDateTime, ROLE_LABEL } from "../lib/labels";
import { byId } from "../lib/lookup";

const ACTION_LABEL = { create: "Utworzenie", update: "Zmiana", delete: "Usunięcie", login: "Logowanie" } as const;

export default function AdminDashboard() {
  const me = useCurrentUser();
  const users = useManagedUsers();
  const { data: assets } = useAssets();
  const { data: threats } = useThreats();
  const { data: audit } = useAuditLog();
  const directory = byId(useUserDirectory().data);
  const health = useHealth();

  const active = users.data.filter((u) => u.is_active);
  const byRole = (Object.keys(ROLE_LABEL) as Role[]).map((r) => ({
    role: ROLE_LABEL[r],
    count: active.filter((u) => u.role === r).length,
  }));
  const orphanAssets = assets.filter((a) => a.owner_id == null);
  const userCount = (n: number) => (users.loading && users.data.length === 0 ? "…" : n);

  return (
    <>
      <PageHeader title="Panel administratora" subtitle="Konta, role, stan systemu i dziennik zdarzeń" />
      <MockNotice>
        Konta użytkowników i stan systemu pochodzą z API. Karty oznaczone „przykładowe” czekają na endpointy.
      </MockNotice>

      <StatGrid>
        <StatCard label="Aktywne konta" value={userCount(active.length)} />
        <StatCard label="Konta nieaktywne" value={userCount(users.data.length - active.length)} />
        <StatCard label="Aktywa bez właściciela" value={orphanAssets.length} tone={orphanAssets.length ? "warning" : "good"} hint="Przykładowe dane" />
        <StatCard label="Zagrożenia w katalogu" value={threats.length} hint="Przykładowe dane" />
      </StatGrid>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Użytkownicy" className="lg:col-span-2">
          {users.error ? (
            <p className="text-sm text-red-700">Nie udało się pobrać listy kont: {users.error}</p>
          ) : (
            <UserTable users={users.data} currentUserId={me.id} onChanged={users.reload} />
          )}
        </Card>

        <Card title="Nowe konto">
          <CreateUserForm onCreated={users.reload} />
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

        <Card title="Aktywa bez właściciela" action={<MockTag />}>
          <ul className="space-y-2 text-sm">
            {orphanAssets.map((a) => (
              <li key={a.id} className="flex justify-between gap-2">
                <span>{a.name}</span>
                <span className="text-slate-500">{ASSET_TYPE_LABEL[a.asset_type]}</span>
              </li>
            ))}
            {orphanAssets.length === 0 && <li className="text-slate-400">Wszystkie aktywa mają właściciela</li>}
          </ul>
        </Card>

        <Card title="Ostatnie zdarzenia (audit log)" action={<MockTag />} className="lg:col-span-3">
          <Table head={["Kiedy", "Kto", "Akcja", "Obiekt", "Opis"]}>
            {audit.map((e) => (
              <tr key={e.id}>
                <td className={`${td} whitespace-nowrap text-slate-500`}>{formatDateTime(e.at)}</td>
                <td className={td}>{directory.get(e.user_id)?.full_name ?? `#${e.user_id}`}</td>
                <td className={td}><Badge>{ACTION_LABEL[e.action]}</Badge></td>
                <td className={`${td} font-mono text-xs text-slate-500`}>{e.entity}{e.entity_id != null && `#${e.entity_id}`}</td>
                <td className={td}>{e.summary}</td>
              </tr>
            ))}
          </Table>
        </Card>
      </div>
    </>
  );
}
