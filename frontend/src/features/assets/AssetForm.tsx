import { useState, type FormEvent } from "react";

import { apiPatch, apiPost } from "../../api/client";
import type { Asset, AssetCreate, AssetType, AssetUpdate, Classification, DirectoryEntry } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { ASSET_TYPE_LABEL, CIA_LABEL, CLASSIFICATION_LABEL, personLabel } from "../../shared/lib/labels";
import { buttonClass, inputClass } from "../../shared/ui";

type FormState = Required<Omit<AssetCreate, "description" | "location" | "owner_id">> & {
  description: string;
  location: string;
  owner_id: number | null;
};

const CIA_FIELDS = [
  ["confidentiality", "Poufność (C)"],
  ["integrity", "Integralność (I)"],
  ["availability", "Dostępność (A)"],
] as const;

function initial(asset: Asset | null, defaultOwnerId: number | null): FormState {
  return {
    name: asset?.name ?? "",
    description: asset?.description ?? "",
    asset_type: asset?.asset_type ?? "information",
    classification: asset?.classification ?? "internal",
    location: asset?.location ?? "",
    confidentiality: asset?.confidentiality ?? 1,
    integrity: asset?.integrity ?? 1,
    availability: asset?.availability ?? 1,
    owner_id: asset ? asset.owner_id ?? null : defaultOwnerId,
  };
}

/** Puste pola tekstowe wysyłamy jako null, a przy edycji tylko to, co się zmieniło (PATCH). */
function toPayload(form: FormState, asset: Asset | null): AssetCreate | AssetUpdate {
  const full: AssetCreate = {
    ...form,
    name: form.name.trim(),
    description: form.description.trim() || null,
    location: form.location.trim() || null,
  };
  if (!asset) return full;
  return Object.fromEntries(
    Object.entries(full).filter(([key, value]) => asset[key as keyof Asset] !== value),
  ) as AssetUpdate;
}

/**
 * Dodanie lub edycja aktywa. Pole właściciela jest aktywne tylko, gdy API na to pozwala
 * (`abilities.assign_asset_owner` przy nowym aktywie, `can.change_owner` przy edycji).
 * Pracownik rejestruje aktywo na siebie.
 */
export function AssetForm({ asset, directory, onSaved, onCancel }: {
  asset: Asset | null;
  directory: DirectoryEntry[];
  onSaved: (asset: Asset) => void;
  onCancel: () => void;
}) {
  const user = useCurrentUser();
  const canPickOwner = asset ? !!asset.can?.change_owner : !!user.abilities?.assign_asset_owner;
  const [form, setForm] = useState<FormState>(() => initial(asset, canPickOwner ? null : user.id));
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setForm((f) => ({ ...f, [key]: value }));

  // Kandydaci według `eligible_for` z API; obecny właściciel zostaje na liście, nawet jeśli konto jest nieaktywne.
  const owners = directory.filter(
    (p) => (p.is_active && p.eligible_for.includes("asset_owner")) || p.id === asset?.owner_id,
  );
  const ownerName = (id: number | null) =>
    id == null ? "brak" : id === user.id ? `${user.full_name} (Ty)` : directory.find((p) => p.id === id)?.full_name ?? `#${id}`;

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    const payload = toPayload(form, asset);
    if (asset && Object.keys(payload).length === 0) {
      onCancel();
      return;
    }
    setSaving(true);
    try {
      onSaved(asset
        ? await apiPatch<Asset>(`/api/v1/assets/${asset.id}`, payload)
        : await apiPost<Asset>("/api/v1/assets", payload));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  // Podgląd; właściwą krytyczność liczy backend (max z C, I, A).
  const criticality = Math.max(form.confidentiality, form.integrity, form.availability);

  return (
    <form onSubmit={onSubmit} className="space-y-4">
      {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}

      <div className="grid gap-4 md:grid-cols-2">
        <label className="block text-sm md:col-span-2">
          <span className="font-medium text-slate-700">Nazwa</span>
          <input className={`mt-1 ${inputClass}`} required minLength={2} maxLength={200}
            value={form.name} onChange={(e) => set("name", e.target.value)} />
        </label>
        <label className="block text-sm">
          <span className="font-medium text-slate-700">Typ</span>
          <select className={`mt-1 ${inputClass}`} value={form.asset_type}
            onChange={(e) => set("asset_type", e.target.value as AssetType)}>
            {Object.entries(ASSET_TYPE_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="block text-sm">
          <span className="font-medium text-slate-700">Klasyfikacja</span>
          <select className={`mt-1 ${inputClass}`} value={form.classification}
            onChange={(e) => set("classification", e.target.value as Classification)}>
            {Object.entries(CLASSIFICATION_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
        <label className="block text-sm">
          <span className="font-medium text-slate-700">Lokalizacja</span>
          <input className={`mt-1 ${inputClass}`} maxLength={200} placeholder="np. Serwerownia A"
            value={form.location} onChange={(e) => set("location", e.target.value)} />
        </label>
        <label className="block text-sm">
          <span className="font-medium text-slate-700">Właściciel</span>
          {canPickOwner ? (
            <select className={`mt-1 ${inputClass}`} value={form.owner_id ?? ""}
              onChange={(e) => set("owner_id", e.target.value ? Number(e.target.value) : null)}>
              <option value="">— brak właściciela —</option>
              {owners.map((p) => <option key={p.id} value={p.id}>{personLabel(p)}{p.is_active ? "" : " (nieaktywne)"}</option>)}
            </select>
          ) : (
            <span className="mt-1 block rounded-md bg-slate-50 px-3 py-2 text-slate-700">
              {ownerName(form.owner_id)}
              <span className="block text-xs text-slate-500">Właściciela zmienia Risk Manager.</span>
            </span>
          )}
        </label>
        <label className="block text-sm md:col-span-2">
          <span className="font-medium text-slate-700">Opis</span>
          <textarea className={`mt-1 ${inputClass}`} rows={2}
            value={form.description} onChange={(e) => set("description", e.target.value)} />
        </label>
      </div>

      <fieldset>
        <legend className="text-sm font-medium text-slate-700">Ocena CIA (skala 1–3)</legend>
        <div className="mt-1 grid gap-4 md:grid-cols-4">
          {CIA_FIELDS.map(([key, label]) => (
            <label key={key} className="block text-sm">
              <span className="text-slate-600">{label}</span>
              <select className={`mt-1 ${inputClass}`} value={form[key]} onChange={(e) => set(key, Number(e.target.value))}>
                {[1, 2, 3].map((v) => <option key={v} value={v}>{v} – {CIA_LABEL[v]}</option>)}
              </select>
            </label>
          ))}
          <div className="text-sm">
            <span className="text-slate-600">Krytyczność</span>
            <p className="mt-1 px-1 py-2 font-semibold tabular-nums">{criticality}/3</p>
          </div>
        </div>
      </fieldset>

      <div className="flex gap-2">
        <button type="submit" disabled={saving} className={buttonClass}>
          {saving ? "Zapisywanie…" : asset ? "Zapisz zmiany" : "Dodaj aktywo"}
        </button>
        <button type="button" onClick={onCancel}
          className="rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50">
          Anuluj
        </button>
      </div>
    </form>
  );
}
