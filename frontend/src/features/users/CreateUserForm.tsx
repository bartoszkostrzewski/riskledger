import { useState, type FormEvent } from "react";

import { apiPost } from "../../api/client";
import type { Role, User, UserCreate } from "../../api/types";
import { DIRECTLY_GRANTED_ROLES } from "../../auth/roles";
import { useSession } from "../../auth/session";
import { Field, FormActions, FormError } from "../../shared/form";
import { ROLE_LABEL } from "../../shared/lib/labels";
import { useSubmit } from "../../shared/lib/useSubmit";

const EMPTY: UserCreate = { email: "", full_name: "", role: "employee", password: "" };
const PASSWORD_MIN = 12; // zgodnie z backendem (identity/schemas.py: PASSWORD_MIN_LENGTH)

export function CreateUserForm({ onCreated }: { onCreated: (user: User) => void }) {
  const [form, setForm] = useState<UserCreate>(EMPTY);
  // Przy Keycloaku hasło ustawia się w Keycloaku (polecenie keycloak-provision), a nie w aplikacji.
  const keycloak = useSession().mode === "oidc";
  const submit = useSubmit();
  const err = submit.fieldError;

  const set = <K extends keyof UserCreate>(key: K, value: UserCreate[K]) => {
    setForm((f) => ({ ...f, [key]: value }));
    submit.clearField(key);
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submit.run(async () => {
      const user = await apiPost<User>("/api/v1/users", keycloak ? { ...form, password: null } : form);
      setForm(EMPTY);
      onCreated(user);
    });
  };

  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <FormError error={submit.error} fieldMessages={submit.fieldMessages} />
      <Field label="Imię i nazwisko" error={err("full_name")}>
        {(c) => <input {...c} required minLength={2} maxLength={120} value={form.full_name} onChange={(e) => set("full_name", e.target.value)} />}
      </Field>
      <Field label="E-mail" error={err("email")}>
        {(c) => <input {...c} type="email" required autoComplete="off" value={form.email} onChange={(e) => set("email", e.target.value)} />}
      </Field>
      <Field label="Rola" error={err("role")}
        hint="Administrator, Risk Manager, Zarząd i Audytor: utwórz konto jako Pracownik i złóż wniosek o rolę.">
        {(c) => (
          <select {...c} value={form.role} onChange={(e) => set("role", e.target.value as Role)}>
            {DIRECTLY_GRANTED_ROLES.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}
          </select>
        )}
      </Field>
      {keycloak ? (
        <p className="rounded-md bg-slate-50 px-3 py-2 text-xs text-slate-600">
          Logowanie przez Keycloak: po utworzeniu konta uruchom <code>python -m app.cli keycloak-provision</code> –
          założy konto w Keycloaku z hasłem tymczasowym do przekazania tej osobie.
        </p>
      ) : (
        <Field label="Hasło startowe" error={err("password")}
          hint={`Min. ${PASSWORD_MIN} znaków. Przekaż je użytkownikowi bezpiecznym kanałem.`}>
          {(c) => (
            <input {...c} type="password" required minLength={PASSWORD_MIN} maxLength={128} autoComplete="new-password"
              value={form.password ?? ""} onChange={(e) => set("password", e.target.value)} />
          )}
        </Field>
      )}
      <FormActions busy={submit.busy} label="Utwórz konto" className="[&>button]:w-full" />
    </form>
  );
}
