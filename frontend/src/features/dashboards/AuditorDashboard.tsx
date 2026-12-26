import { Fragment, useState } from "react";

import { useAcceptances, useAuditLog, useManagedUsers, useRoleRequests } from "../../api/hooks";
import { AcceptanceList } from "../acceptances/AcceptanceList";
import { MAX_RECOMMENDED_ADMINS } from "../../auth/roles";
import { IntegrityCheck } from "../audit/IntegrityCheck";
import { RoleRequestTable } from "../role-requests/RoleRequestTable";
import type { AuditAction, AuditLogEntry } from "../../api/types";
import { ReportsCard } from "../../shared/ReportDownloads";
import { ListView, useListView } from "../../shared/ListView";
import { Badge, Card, ExpandButton, inputClass, PageHeader, StatCard, StatGrid, Table, td } from "../../shared/ui";
import { formatDateTime, ROLE_LABEL } from "../../shared/lib/labels";

const ACTION_LABEL: Record<AuditAction, string> = {
  create: "Utworzenie",
  update: "Zmiana",
  archive: "Archiwizacja",
  restore: "Przywrócenie",
  delete: "Usunięcie",
  approve: "Zatwierdzenie",
  reject: "Odrzucenie",
  login: "Logowanie",
  login_failed: "Nieudane logowanie",
  account_locked: "Blokada konta",
  integrity_verified: "Weryfikacja integralności",
  report_generated: "Wygenerowanie raportu",
  audit_checkpoint_created: "Punkt kontrolny",
};

const ENTITY_LABEL: Record<string, string> = {
  assets: "Aktywa",
  threats: "Zagrożenia",
  users: "Konta",
  role_requests: "Wnioski o role",
  risks: "Ryzyka",
  risk_assessments: "Oceny ryzyk",
  risk_acceptances: "Akceptacje ryzyk",
  risk_settings: "Apetyt i progi",
  mitigation_plans: "Plany mitygacji",
  plan_submissions: "Zgłoszenia wykonania",
  delegations: "Zastępstwa",
  audit_findings: "Ustalenia audytowe",
  audit_log: "Audit log",
};

const formatValue = (v: unknown) => (v === null || v === undefined ? "—" : typeof v === "object" ? JSON.stringify(v) : String(v));

function ChangesPreview({ entry }: { entry: AuditLogEntry }) {
  const fields = Object.entries(entry.changes);
  if (fields.length === 0) return <p className="text-xs text-slate-500">Brak zmienionych pól.</p>;
  return (
    <table className="w-full text-xs">
      <thead className="text-left text-slate-500">
        <tr><th className="py-1 pr-4 font-medium">Pole</th><th className="py-1 pr-4 font-medium">Przed</th><th className="py-1 font-medium">Po</th></tr>
      </thead>
      <tbody>
        {fields.map(([field, { old, new: next }]) => (
          <tr key={field} className="align-top">
            <td className="py-1 pr-4 font-mono text-slate-600">{field}</td>
            <td className="py-1 pr-4 text-red-700">{formatValue(old)}</td>
            <td className="py-1 text-emerald-700">{formatValue(next)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** Panel audytora (3. linia obrony): pełny audit log i przegląd kont. Wyłącznie odczyt. */
export default function AuditorDashboard() {
  const exceptions = useAcceptances("exception_only=true");
  const [entityType, setEntityType] = useState("");
  const [actorId, setActorId] = useState("");
  const [expanded, setExpanded] = useState<number | null>(null);

  const params = new URLSearchParams({ limit: "200" });
  if (entityType) params.set("entity_type", entityType);
  if (actorId) params.set("actor_id", actorId);
  const log = useAuditLog(params.toString());
  const users = useManagedUsers();
  const requests = useRoleRequests();
  const governance = requests.data.filter((r) => r.governance_exception);

  const active = users.data.filter((u) => u.is_active);
  const admins = active.filter((u) => u.role === "admin");
  const accountChanges = log.data.filter((e) => e.entity_type === "users").length;
  // Domyślnie kilka najnowszych wpisów; zmiana filtra znów zwija listę.
  const logView = useListView(log.data, (e) => [e.actor_email, ACTION_LABEL[e.action], ENTITY_LABEL[e.entity_type], `${e.entity_type}#${e.entity_id}`, ...Object.keys(e.changes)]);
  const filter = (set: (v: string) => void) => (v: string) => { set(v); logView.collapse(); };
  const usersView = useListView(users.data, (u) => [u.full_name, u.email, ROLE_LABEL[u.role]]);

  return (
    <>
      <PageHeader title="Panel audytora" subtitle="Audit log, przegląd kont i ról. Tylko odczyt – audytor niczego nie zmienia." />
      <div className="mb-6"><ReportsCard /></div>

      <StatGrid>
        <StatCard label="Wpisy w widoku" value={log.loading && log.data.length === 0 ? "…" : log.data.length} hint="Najnowsze 200 wg filtrów" />
        <StatCard label="Zmiany kont i ról" value={accountChanges} hint="W bieżącym widoku" />
        <StatCard label="Aktywne konta" value={active.length} />
        <StatCard
          label="Konta administratorów"
          value={admins.length}
          tone={admins.length > MAX_RECOMMENDED_ADMINS ? "warning" : "good"}
          hint={admins.length > MAX_RECOMMENDED_ADMINS
            ? `Więcej niż ${MAX_RECOMMENDED_ADMINS} – sprawdź zasadność`
            : `W normie (≤ ${MAX_RECOMMENDED_ADMINS})`}
        />
      </StatGrid>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card title="Integralność audit logu" className="lg:col-span-3">
          <IntegrityCheck />
        </Card>

        <Card title={`Wyjątki od rozdziału obowiązków – akceptacje ryzyka (${exceptions.data.length})`} className="lg:col-span-3">
          <p className="mb-3 text-xs text-slate-500">
            Decyzje jedynego członka zarządu o własnym ryzyku (wyjątek governance) – do kontroli następczej.
          </p>
          <AcceptanceList items={exceptions.data} onChanged={exceptions.reload} showRisk empty="Brak wyjątków" />
        </Card>

        <Card title="Audit log" className="lg:col-span-3">
          <div className="mb-4 flex flex-wrap gap-3">
            <label className="text-sm">
              <span className="mr-2 text-slate-600">Obiekt</span>
              <select className={`${inputClass} w-auto`} value={entityType} onChange={(e) => filter(setEntityType)(e.target.value)}>
                <option value="">Wszystkie</option>
                {Object.entries(ENTITY_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select>
            </label>
            <label className="text-sm">
              <span className="mr-2 text-slate-600">Kto</span>
              <select className={`${inputClass} w-auto`} value={actorId} onChange={(e) => filter(setActorId)(e.target.value)}>
                <option value="">Wszyscy</option>
                {users.data.map((u) => <option key={u.id} value={u.id}>{u.full_name}</option>)}
              </select>
            </label>
          </div>
          {log.error ? (
            <p className="text-sm text-red-700">Nie udało się pobrać audit logu: {log.error}</p>
          ) : (
            <ListView view={logView} placeholder="Kto, akcja, obiekt lub zmienione pole" onCollapse={() => setExpanded(null)}>
            <Table head={["Kiedy", "Kto", "Akcja", "Obiekt", "Zmienione pola"]} empty={!log.loading && logView.visible.length === 0}>
              {logView.visible.map((e) => (
                <Fragment key={e.id}>
                  <tr className="hover:bg-slate-50">
                    <td className={`${td} whitespace-nowrap text-slate-500`}>{formatDateTime(e.occurred_at)}</td>
                    <td className={td}>{e.actor_email}</td>
                    <td className={td}><Badge>{ACTION_LABEL[e.action] ?? e.action}</Badge></td>
                    <td className={`${td} font-mono text-xs text-slate-500`}>{e.entity_type}#{e.entity_id}</td>
                    <td className={`${td} text-xs text-slate-600`}>
                      <ExpandButton expanded={expanded === e.id} onToggle={() => setExpanded(expanded === e.id ? null : e.id)}>
                        {Object.keys(e.changes).join(", ") || "szczegóły"}
                      </ExpandButton>
                    </td>
                  </tr>
                  {expanded === e.id && (
                    <tr><td colSpan={5} className="bg-slate-50 px-5 py-3"><ChangesPreview entry={e} /></td></tr>
                  )}
                </Fragment>
              ))}
            </Table>
            </ListView>
          )}
        </Card>

        <Card title="Konta i role" className="lg:col-span-2">
          <ListView view={usersView} placeholder="Imię, e-mail lub rola">
          <Table head={["Imię i nazwisko", "E-mail", "Rola", "Status"]} empty={usersView.visible.length === 0}>
            {usersView.visible.map((u) => (
              <tr key={u.id} className={u.is_active ? "" : "text-slate-500"}>
                <td className={td}>{u.full_name}</td>
                <td className={`${td} text-slate-500`}>{u.email}</td>
                <td className={td}>{ROLE_LABEL[u.role]}</td>
                <td className={td}>{u.is_active ? <Badge>Aktywne</Badge> : <Badge className="bg-slate-50 text-slate-500 ring-slate-300/40">Nieaktywne</Badge>}</td>
              </tr>
            ))}
          </Table>
          </ListView>
        </Card>

        <Card title="Wnioski o role" className="lg:col-span-3">
          <RoleRequestTable requests={requests.data} />
        </Card>

        <Card title="Kolejka wyjątków">
          <p className="text-sm text-slate-600">
            Tu trafią operacje wykonane jako wyjątek od rozdziału obowiązków: weryfikacja zadania bez niezależnego
            przeglądu (<code>no_independent_review</code>) i wyjątki governance jednoosobowego zarządu.
          </p>
          {governance.length > 0 ? (
            <ul className="mt-3 space-y-1 text-sm">
              {governance.map((r) => (
                <li key={r.id} className="text-amber-800">Wniosek #{r.id}: {r.user_name} → {ROLE_LABEL[r.requested_role]} (zatwierdził sam zainteresowany)</li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 text-xs text-slate-500">Brak wyjątków. Kolejne rodzaje dojdą z planami mitygacji i akceptacją ryzyka.</p>
          )}
        </Card>
      </div>
    </>
  );
}
