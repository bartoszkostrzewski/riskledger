import { useState, type FormEvent } from "react";

import { apiPost } from "../../api/client";
import { useDelegations, useUserDirectory } from "../../api/hooks";
import type { Delegation, DelegationCreate, Responsibility } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { formatDate, formatDateTime, personLabel } from "../../shared/lib/labels";
import { Field, FormActions, FormError, useConfirm } from "../../shared/form";
import { ListView, useListView } from "../../shared/ListView";
import { useSubmit } from "../../shared/lib/useSubmit";
import { Badge, buttonClass, Card, PageHeader, smallButtonClass, Table, td } from "../../shared/ui";

const STATUS = {
  planned: { label: "Zaplanowane", style: "bg-sky-50 text-sky-800 ring-sky-600/20" },
  active: { label: "Trwa", style: "bg-emerald-50 text-emerald-800 ring-emerald-600/20" },
  expired: { label: "Zakończone", style: "bg-slate-100 text-slate-600 ring-slate-500/20" },
  revoked: { label: "Odwołane", style: "bg-slate-100 text-slate-500 ring-slate-500/20" },
} as const;

const SCOPES: { key: "covers_assets" | "covers_risks" | "covers_tasks"; label: string; responsibility: Responsibility }[] = [
  { key: "covers_assets", label: "Aktywa (właściciel aktywa)", responsibility: "asset_owner" },
  { key: "covers_risks", label: "Ryzyka (właściciel ryzyka)", responsibility: "risk_owner" },
  { key: "covers_tasks", label: "Zadania (wykonawca planu)", responsibility: "assignee" },
];

const scopeLabel = (d: Delegation) =>
  SCOPES.filter((s) => d[s.key]).map((s) => s.label.split(" (")[0]).join(", ");

const inDays = (n: number) => new Date(Date.now() + n * 86_400_000).toISOString().slice(0, 10);

function DelegationForm({ onSaved, onCancel }: { onSaved: () => void; onCancel: () => void }) {
  const user = useCurrentUser();
  const forOthers = !!user.abilities?.delegate_for_others;
  const directory = useUserDirectory().data.filter((p) => p.is_active);
  const [delegatorId, setDelegatorId] = useState<number>(user.id);
  const [delegateId, setDelegateId] = useState<number | "">("");
  const [scopes, setScopes] = useState({ covers_assets: false, covers_risks: true, covers_tasks: true });
  const [startsOn, setStartsOn] = useState(inDays(0));
  const [endsOn, setEndsOn] = useState(inDays(14));
  const [reason, setReason] = useState("");
  const submit = useSubmit();
  const err = submit.fieldError;

  // Zastępca musi móc pełnić każdą przejmowaną odpowiedzialność (`eligible_for` z API).
  const needed = SCOPES.filter((s) => scopes[s.key]).map((s) => s.responsibility);
  const candidates = directory.filter((p) => p.id !== delegatorId && needed.every((r) => p.eligible_for.includes(r)));

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    if (delegateId === "") return;
    const payload: DelegationCreate = {
      delegator_id: delegatorId === user.id ? null : delegatorId, delegate_id: delegateId, ...scopes,
      starts_on: startsOn, ends_on: endsOn, reason,
    };
    void submit.run(async () => {
      await apiPost("/api/v1/delegations", payload);
      onSaved();
    });
  };

  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <FormError error={submit.error} fieldMessages={submit.fieldMessages} />
      <div className="grid gap-3 md:grid-cols-2">
        {forOthers && (
          <Field label="Kogo zastępujemy" error={err("delegator_id")}>
            {(c) => (
              <select {...c} value={delegatorId} onChange={(e) => { setDelegatorId(Number(e.target.value)); setDelegateId(""); submit.clearField("delegator_id"); }}>
                <option value={user.id}>Mnie ({user.full_name})</option>
                {directory.filter((p) => p.id !== user.id && p.eligible_for.length > 0).map((p) => (
                  <option key={p.id} value={p.id}>{personLabel(p)}</option>
                ))}
              </select>
            )}
          </Field>
        )}
        <Field label="Zastępca" error={err("delegate_id")} hint="Lista obejmuje osoby, które mogą przejąć wybrane odpowiedzialności.">
          {(c) => (
            <select {...c} required value={delegateId}
              onChange={(e) => { setDelegateId(e.target.value ? Number(e.target.value) : ""); submit.clearField("delegate_id"); }}>
              <option value="">— wybierz —</option>
              {candidates.map((p) => <option key={p.id} value={p.id}>{personLabel(p)}</option>)}
            </select>
          )}
        </Field>
      </div>
      <fieldset className="flex flex-wrap gap-4 text-sm">
        <legend className="mb-1 font-medium text-slate-700">Zakres</legend>
        {SCOPES.map((s) => (
          <label key={s.key} className="flex items-center gap-2">
            <input type="checkbox" checked={scopes[s.key]} onChange={(e) => setScopes((v) => ({ ...v, [s.key]: e.target.checked }))} />
            {s.label}
          </label>
        ))}
      </fieldset>
      <div className="flex flex-wrap gap-3">
        <Field label="Od" error={err("starts_on")}>
          {(c) => (
            <input {...c} type="date" className={`${c.className} w-44`} min={inDays(0)} value={startsOn}
              onChange={(e) => { setStartsOn(e.target.value); submit.clearField("starts_on"); }} />
          )}
        </Field>
        <Field label="Do (włącznie)" error={err("ends_on")}>
          {(c) => (
            <input {...c} type="date" className={`${c.className} w-44`} min={startsOn} value={endsOn}
              onChange={(e) => { setEndsOn(e.target.value); submit.clearField("ends_on"); }} />
          )}
        </Field>
      </div>
      <Field label="Powód" error={err("reason")}>
        {(c) => (
          <input {...c} required minLength={5} maxLength={2000} placeholder="np. urlop, zwolnienie lekarskie"
            value={reason} onChange={(e) => { setReason(e.target.value); submit.clearField("reason"); }} />
        )}
      </Field>
      <p className="text-xs text-slate-500">
        Zastępca działa w Twoim imieniu w wybranym zakresie; decyzje zapisują, kto i za kogo je podjął.
        Zastępstwo nie zmienia właścicieli i wygasa samo po ostatnim dniu.
      </p>
      <FormActions busy={submit.busy} label="Ustaw zastępstwo" onCancel={onCancel}
        disabled={delegateId === "" || needed.length === 0 || reason.trim().length < 5} />
    </form>
  );
}

/** Zastępstwa: przekazanie odpowiedzialności na czas nieobecności. Role się nie delegują. */
export default function DelegationsPage() {
  const user = useCurrentUser();
  const delegations = useDelegations();
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { confirm, dialog } = useConfirm();
  const view = useListView(delegations.data, (d) => [d.delegator_name, d.delegate_name, d.reason, STATUS[d.status].label]);

  const revoke = async (d: Delegation) => {
    const ok = await confirm({
      title: "Odwołać zastępstwo?",
      message: <>{d.delegate_name} przestanie działać w imieniu: {d.delegator_name}. Odwołanie zostaje w historii.</>,
      confirmLabel: "Odwołaj zastępstwo",
      danger: true,
    });
    if (!ok) return;
    setError(null);
    try {
      await apiPost(`/api/v1/delegations/${d.id}/revoke`, {});
      delegations.reload();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <>
      {dialog}
      <PageHeader title="Zastępstwa" subtitle="Przekazanie odpowiedzialności za aktywa, ryzyka i zadania na czas nieobecności" />
      {creating && (
        <div className="mb-6">
          <Card title="Nowe zastępstwo">
            <DelegationForm onCancel={() => setCreating(false)} onSaved={() => { setCreating(false); delegations.reload(); }} />
          </Card>
        </div>
      )}
      <Card title={`Zastępstwa (${delegations.data.length})`}
        action={user.abilities?.create_delegation && !creating && (
          <button type="button" className={buttonClass} onClick={() => setCreating(true)}>Ustaw zastępstwo</button>
        )}>
        {error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
        <ListView view={view} placeholder="Zastępowany, zastępca, powód lub status">
        <Table head={["Zastępowany", "Zastępca", "Zakres", "Okres", "Status", ""]} empty={view.visible.length === 0}>
          {view.visible.map((d) => (
            <tr key={d.id} className="align-top">
              <td className={td}>
                {d.delegator_name}{d.my_relation?.includes("delegator") && <Badge className="ml-2">Ty</Badge>}
              </td>
              <td className={td}>
                {d.delegate_name}{d.my_relation?.includes("delegate") && <Badge className="ml-2">Ty</Badge>}
              </td>
              <td className={`${td} text-sm`}>{scopeLabel(d)}</td>
              <td className={`${td} whitespace-nowrap text-sm`}>
                {formatDate(d.starts_on)} – {formatDate(d.ends_on)}
                <span className="block max-w-xs whitespace-normal text-xs text-slate-500">„{d.reason}” · ustawione przez: {d.created_by_name}</span>
              </td>
              <td className={td}>
                <Badge className={STATUS[d.status].style}>{STATUS[d.status].label}</Badge>
                {d.revoked_at && (
                  <span className="block text-xs text-slate-500">{d.revoked_by_name}, {formatDateTime(d.revoked_at)}</span>
                )}
              </td>
              <td className={td}>
                {d.can?.revoke && <button type="button" className={smallButtonClass} onClick={() => revoke(d)}>Odwołaj</button>}
              </td>
            </tr>
          ))}
        </Table>
        </ListView>
      </Card>
    </>
  );
}
