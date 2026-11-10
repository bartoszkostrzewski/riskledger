import { useState } from "react";

import { apiPatch } from "../../api/client";
import type { Role, User, UserUpdate } from "../../api/types";
import { DIRECTLY_GRANTED_ROLES } from "../../auth/roles";
import { formatDateTime, ROLE_LABEL } from "../../lib/labels";
import { Badge, Table, td } from "../ui";

const isLocked = (u: User) => !!u.locked_until && new Date(u.locked_until) > new Date();

/** Lista kont z edycją roli i (de)aktywacją. Własnego konta admin nie może zablokować – pilnuje tego też API. */
export function UserTable({ users, currentUserId, onChanged }: { users: User[]; currentUserId: number; onChanged: () => void }) {
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const update = async (user: User, change: UserUpdate) => {
    setBusyId(user.id);
    setError(null);
    try {
      await apiPatch<User>(`/api/v1/users/${user.id}`, change);
      onChanged();
    } catch (err) {
      setError(`${user.email}: ${(err as Error).message}`);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <>
      {error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
      <Table head={["Imię i nazwisko", "E-mail", "Rola", "Status", ""]} empty={users.length === 0}>
        {users.map((u) => {
          const self = u.id === currentUserId;
          const busy = busyId === u.id;
          return (
            <tr key={u.id} className={u.is_active ? "" : "text-slate-400"}>
              <td className={td}>
                {u.full_name}
                {self && <span className="ml-2 text-xs text-slate-500">(Ty)</span>}
              </td>
              <td className={`${td} text-slate-500`}>{u.email}</td>
              <td className={td}>
                <select
                  aria-label={`Rola: ${u.full_name}`}
                  className="rounded border border-slate-300 bg-white px-1.5 py-1 text-sm disabled:bg-slate-50"
                  value={u.role}
                  disabled={self || busy}
                  title={self ? "Nie możesz zmienić własnej roli" : undefined}
                  onChange={(e) => update(u, { role: e.target.value as Role })}
                >
                  {/* Role uprzywilejowane zmienia tylko wniosek; tu widać je, ale nie da się ich wybrać. */}
                  {(Object.keys(ROLE_LABEL) as Role[]).map((r) => (
                    <option key={r} value={r} disabled={!DIRECTLY_GRANTED_ROLES.includes(r) && r !== u.role}>
                      {ROLE_LABEL[r]}{DIRECTLY_GRANTED_ROLES.includes(r) ? "" : " (wniosek)"}
                    </option>
                  ))}
                </select>
              </td>
              <td className={td}>
                {u.is_active ? <Badge>Aktywne</Badge> : <Badge className="bg-slate-50 text-slate-400 ring-slate-300/40">Nieaktywne</Badge>}
                {isLocked(u) && (
                  <Badge className="ml-1 bg-amber-50 text-amber-800 ring-amber-600/20">
                    <span title="Zbyt wiele nieudanych logowań. Blokada mija sama; odblokowuje też reset hasła.">
                      Zablokowane do {formatDateTime(u.locked_until!)}
                    </span>
                  </Badge>
                )}
              </td>
              <td className={`${td} text-right`}>
                {!self && (() => {
                  // Konto z rolą uprzywilejowaną wraca jako Pracownik; rolę nadaje ponownie wniosek (pilnuje tego API).
                  const asEmployee = !u.is_active && !DIRECTLY_GRANTED_ROLES.includes(u.role);
                  return (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => update(u, asEmployee ? { is_active: true, role: "employee" } : { is_active: !u.is_active })}
                      title={asEmployee ? `Rolę „${ROLE_LABEL[u.role]}” trzeba nadać ponownie wnioskiem` : undefined}
                      className="rounded-md border border-slate-300 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                    >
                      {u.is_active ? "Dezaktywuj" : asEmployee ? "Aktywuj jako Pracownik" : "Aktywuj"}
                    </button>
                  );
                })()}
              </td>
            </tr>
          );
        })}
      </Table>
    </>
  );
}
