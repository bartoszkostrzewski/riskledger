import { useState, type FormEvent } from "react";

import { apiPost } from "../../api/client";
import type { Role, RoleRequest, User } from "../../api/types";
import { ROLE_LABEL } from "../../shared/lib/labels";
import { buttonClass, inputClass } from "../../shared/ui";

const PRIVILEGED: Role[] = ["admin", "risk_manager", "board", "auditor"];

/** Wniosek o rolę uprzywilejowaną składany przez admina. Rola zmienia się dopiero po decyzji zarządu. */
export function RoleRequestForm({ users, onCreated }: {
  users: User[];
  onCreated: () => void;
}) {
  // Kogo można wskazać, mówi API (`can.request_role`): aktywne konta poza własnym.
  const candidates = users.filter((u) => u.can?.request_role);
  const [userId, setUserId] = useState<number | "">("");
  const [role, setRole] = useState<Role>("risk_manager");
  const [justification, setJustification] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (userId === "") return;
    setError(null);
    setSaving(true);
    try {
      await apiPost<RoleRequest>("/api/v1/role-requests", { user_id: userId, role, justification });
      setUserId("");
      setJustification("");
      onCreated();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <form onSubmit={onSubmit} className="space-y-3">
      {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
      <label className="block text-sm">
        <span className="font-medium text-slate-700">Osoba</span>
        <select className={`mt-1 ${inputClass}`} required value={userId}
          onChange={(e) => setUserId(e.target.value ? Number(e.target.value) : "")}>
          <option value="">Wybierz…</option>
          {/* E-mail jednoznacznie wskazuje konto – dwie osoby mogą mieć to samo imię i nazwisko. */}
          {candidates.map((u) => (
            <option key={u.id} value={u.id}>{u.email} – {u.full_name} ({ROLE_LABEL[u.role]})</option>
          ))}
        </select>
      </label>
      <label className="block text-sm">
        <span className="font-medium text-slate-700">Wnioskowana rola</span>
        <select className={`mt-1 ${inputClass}`} value={role} onChange={(e) => setRole(e.target.value as Role)}>
          {PRIVILEGED.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
        </select>
      </label>
      <label className="block text-sm">
        <span className="font-medium text-slate-700">Uzasadnienie</span>
        <textarea className={`mt-1 ${inputClass}`} required minLength={10} maxLength={2000} rows={3}
          value={justification} onChange={(e) => setJustification(e.target.value)}
          placeholder="Np. powołanie na stanowisko CISO od 1 grudnia" />
      </label>
      <p className="text-xs text-slate-500">Wniosek zatwierdza członek zarządu inny niż osoba, której dotyczy.</p>
      <button type="submit" disabled={saving || userId === ""} className={`w-full ${buttonClass}`}>
        {saving ? "Wysyłanie…" : "Złóż wniosek"}
      </button>
    </form>
  );
}
