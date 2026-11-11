import { useState, type FormEvent } from "react";

import { apiPost } from "../../api/client";
import type { Role, User, UserCreate } from "../../api/types";
import { DIRECTLY_GRANTED_ROLES } from "../../auth/roles";
import { ROLE_LABEL } from "../../shared/lib/labels";
import { buttonClass, inputClass } from "../../shared/ui";

const EMPTY: UserCreate = { email: "", full_name: "", role: "employee", password: "" };
const PASSWORD_MIN = 12; // zgodnie z backendem (identity/schemas.py: PASSWORD_MIN_LENGTH)

export function CreateUserForm({ onCreated }: { onCreated: (user: User) => void }) {
  const [form, setForm] = useState<UserCreate>(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const set = <K extends keyof UserCreate>(key: K, value: UserCreate[K]) => setForm((f) => ({ ...f, [key]: value }));

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSaving(true);
    try {
      const user = await apiPost<User>("/api/v1/users", form);
      setForm(EMPTY);
      onCreated(user);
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
        <span className="font-medium text-slate-700">Imię i nazwisko</span>
        <input className={`mt-1 ${inputClass}`} required minLength={2} maxLength={120}
          value={form.full_name} onChange={(e) => set("full_name", e.target.value)} />
      </label>
      <label className="block text-sm">
        <span className="font-medium text-slate-700">E-mail</span>
        <input className={`mt-1 ${inputClass}`} type="email" required autoComplete="off"
          value={form.email} onChange={(e) => set("email", e.target.value)} />
      </label>
      <label className="block text-sm">
        <span className="font-medium text-slate-700">Rola</span>
        <select className={`mt-1 ${inputClass}`} value={form.role} onChange={(e) => set("role", e.target.value as Role)}>
          {DIRECTLY_GRANTED_ROLES.map((r) => (
            <option key={r} value={r}>{ROLE_LABEL[r]}</option>
          ))}
        </select>
        <span className="mt-1 block text-xs text-slate-500">
          Administrator, Risk Manager, Zarząd i Audytor: utwórz konto jako Pracownik i złóż wniosek o rolę.
        </span>
      </label>
      <label className="block text-sm">
        <span className="font-medium text-slate-700">Hasło startowe</span>
        <input className={`mt-1 ${inputClass}`} type="password" required minLength={PASSWORD_MIN} maxLength={128}
          autoComplete="new-password" value={form.password} onChange={(e) => set("password", e.target.value)} />
        <span className="mt-1 block text-xs text-slate-500">Min. {PASSWORD_MIN} znaków. Przekaż je użytkownikowi bezpiecznym kanałem.</span>
      </label>
      <button type="submit" disabled={saving} className={`w-full ${buttonClass}`}>
        {saving ? "Zapisywanie…" : "Utwórz konto"}
      </button>
    </form>
  );
}
