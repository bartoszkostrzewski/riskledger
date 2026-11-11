import { Fragment, useState, type FormEvent } from "react";

import { apiPatch } from "../../api/client";
import type { Role, User, UserUpdate } from "../../api/types";
import { DIRECTLY_GRANTED_ROLES } from "../../auth/roles";
import { formatDateTime, ROLE_LABEL } from "../../shared/lib/labels";
import { Badge, buttonClass, inputClass, Table, td } from "../../shared/ui";

const isLocked = (u: User) => !!u.locked_until && new Date(u.locked_until) > new Date();

const PASSWORD_MIN = 12; // zgodnie z backendem (identity/schemas.PASSWORD_MIN_LENGTH)
// Bez znaków łatwych do pomylenia przy przepisywaniu (0/O, 1/l/I).
const ALPHABET = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789";

/** Losowe hasło startowe z kryptograficznego generatora przeglądarki (nie Math.random). */
function generatePassword(length = 16): string {
  const bytes = crypto.getRandomValues(new Uint32Array(length));
  return Array.from(bytes, (b) => ALPHABET[b % ALPHABET.length]).join("");
}

const smallButton = "rounded-md border border-slate-300 px-2.5 py-1 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-50";

/**
 * Reset hasła przez admina: nowe hasło zna on sam, więc API wymusi jego zmianę przy logowaniu.
 * Reset zdejmuje też blokadę po nieudanych logowaniach.
 */
function PasswordResetForm({ user, onDone, onCancel }: { user: User; onDone: (password: string) => void; onCancel: () => void }) {
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await apiPatch<User>(`/api/v1/users/${user.id}`, { password });
      onDone(password);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={onSubmit} className="flex flex-wrap items-end gap-2">
      <label className="min-w-64 flex-1 text-sm">
        <span className="block text-slate-600">Nowe hasło dla {user.email} (min. {PASSWORD_MIN} znaków)</span>
        <input className={`${inputClass} font-mono`} required minLength={PASSWORD_MIN} maxLength={128} autoComplete="off"
          value={password} onChange={(e) => setPassword(e.target.value)} />
      </label>
      <button type="button" className={smallButton} onClick={() => setPassword(generatePassword())}>Wygeneruj</button>
      <button type="submit" disabled={saving} className={buttonClass}>{saving ? "Zapisywanie…" : "Ustaw hasło"}</button>
      <button type="button" className={smallButton} onClick={onCancel}>Anuluj</button>
      {error && <p role="alert" className="w-full text-sm text-red-700">{error}</p>}
    </form>
  );
}

/** Lista kont z edycją roli i (de)aktywacją. Własnego konta admin nie może zablokować – pilnuje tego też API. */
export function UserTable({ users, currentUserId, onChanged }: { users: User[]; currentUserId: number; onChanged: () => void }) {
  const [busyId, setBusyId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [resetFor, setResetFor] = useState<number | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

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
      {notice && (
        <p role="status" className="mb-3 rounded-md bg-emerald-50 px-3 py-2 text-sm text-emerald-900">
          {notice} <button type="button" className="ml-2 underline" onClick={() => setNotice(null)}>Zamknij</button>
        </p>
      )}
      <p className="mb-3 text-xs text-slate-500">
        Tutaj zmienisz rolę tylko na Pracownik. Administrator, Risk Manager, Zarząd i Audytor są nadawane wnioskiem
        zatwierdzanym przez członka zarządu (formularz „Wniosek o rolę uprzywilejowaną”), dlatego są wyszarzone.
      </p>
      <Table head={["Imię i nazwisko", "E-mail", "Rola", "Status", ""]} empty={users.length === 0}>
        {users.map((u) => {
          const self = u.id === currentUserId;
          const busy = busyId === u.id;
          return (
            <Fragment key={u.id}>
            <tr className={u.is_active ? "" : "text-slate-400"}>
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
              <td className={`${td} whitespace-nowrap text-right`}>
                {!self && u.is_active && (
                  <button type="button" disabled={busy} className={`${smallButton} mr-2`}
                    title="Nowe hasło trzeba będzie zmienić przy logowaniu. Reset zdejmuje też blokadę konta."
                    onClick={() => { setResetFor(resetFor === u.id ? null : u.id); setNotice(null); }}>
                    Resetuj hasło
                  </button>
                )}
                {!self && (() => {
                  // Konto z rolą uprzywilejowaną wraca jako Pracownik; rolę nadaje ponownie wniosek (pilnuje tego API).
                  const asEmployee = !u.is_active && !DIRECTLY_GRANTED_ROLES.includes(u.role);
                  return (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => update(u, asEmployee ? { is_active: true, role: "employee" } : { is_active: !u.is_active })}
                      title={asEmployee ? `Rolę „${ROLE_LABEL[u.role]}” trzeba nadać ponownie wnioskiem` : undefined}
                      className={smallButton}
                    >
                      {u.is_active ? "Dezaktywuj" : asEmployee ? "Aktywuj jako Pracownik" : "Aktywuj"}
                    </button>
                  );
                })()}
              </td>
            </tr>
            {resetFor === u.id && (
              <tr>
                <td colSpan={5} className="bg-slate-50 px-5 py-3">
                  <PasswordResetForm
                    user={u}
                    onCancel={() => setResetFor(null)}
                    onDone={(password) => {
                      setResetFor(null);
                      setNotice(`Nowe hasło dla ${u.email}: ${password} – przekaż je tej osobie bezpiecznym kanałem. `
                        + "Przy logowaniu będzie musiała ustawić własne.");
                      onChanged();
                    }}
                  />
                </td>
              </tr>
            )}
            </Fragment>
          );
        })}
      </Table>
    </>
  );
}
