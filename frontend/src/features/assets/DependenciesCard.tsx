import { useState, type FormEvent } from "react";
import { Link } from "react-router";

import { apiDelete, apiPost } from "../../api/client";
import { useAssets } from "../../api/hooks";
import type { Asset } from "../../api/types";
import { useSubmit } from "../../shared/lib/useSubmit";
import { ActionButton, buttonClass, Card, inputClass } from "../../shared/ui";

/** Zależności aktywa: które aktywa podstawowe wspiera (i dziedziczy ich oceny CIA) i co wspiera jego. */
export function DependenciesCard({ asset, onChanged }: { asset: Asset; onChanged: () => void }) {
  const canManage = !!asset.can?.manage_dependencies;
  const candidates = useAssets().data;
  const [primaryId, setPrimaryId] = useState("");
  const { busy, error, run } = useSubmit();

  const supports = asset.supports ?? [];
  const supportedBy = asset.supported_by ?? [];
  const taken = new Set([asset.id, ...supports.map((s) => s.id)]);
  const options = candidates.filter((c) => !taken.has(c.id));

  const add = (e: FormEvent) => {
    e.preventDefault();
    run(async () => {
      await apiPost(`/api/v1/assets/${asset.id}/dependencies`, { primary_asset_id: Number(primaryId) });
      setPrimaryId("");
      onChanged();
    });
  };
  const remove = (primary: number) => run(async () => {
    await apiDelete(`/api/v1/assets/${asset.id}/dependencies/${primary}`);
    onChanged();
  });

  return (
    <Card title="Zależności aktywów">
      <p className="mb-3 text-sm text-slate-600">
        Aktywo wspierające (np. serwer, aplikacja) dziedziczy oceny poufności, integralności i dostępności aktywów,
        które wspiera (np. danych): jego ocena nie może być niższa od ocen wspieranych aktywów.
      </p>
      {error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}

      <div className="grid gap-4 md:grid-cols-2">
        <section>
          <h3 className="mb-1 text-sm font-medium text-slate-700">Wspiera</h3>
          {supports.length === 0 ? <p className="text-sm text-slate-500">—</p> : (
            <ul className="space-y-1 text-sm">
              {supports.map((s) => (
                <li key={s.id} className="flex items-center justify-between gap-2">
                  <Link to={`/assets/${s.id}`} className="hover:underline">{s.name}</Link>
                  {canManage && (
                    <ActionButton allowed={canManage} busy={busy} onClick={() => remove(s.id)}
                      deniedReason="Zależności zmienia Risk Manager albo właściciel aktywa" aria-label={`Usuń zależność od ${s.name}`}>
                      Usuń
                    </ActionButton>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
        <section>
          <h3 className="mb-1 text-sm font-medium text-slate-700">Wspierane przez</h3>
          {supportedBy.length === 0 ? <p className="text-sm text-slate-500">—</p> : (
            <ul className="space-y-1 text-sm">
              {supportedBy.map((s) => (
                <li key={s.id}><Link to={`/assets/${s.id}`} className="hover:underline">{s.name}</Link></li>
              ))}
            </ul>
          )}
        </section>
      </div>

      {canManage && (
        <form onSubmit={add} className="mt-4 flex flex-wrap items-end gap-3">
          <label className="text-sm">
            <span className="block text-slate-600">To aktywo wspiera</span>
            <select className={`mt-1 ${inputClass}`} value={primaryId} onChange={(e) => setPrimaryId(e.target.value)}>
              <option value="">— wybierz aktywo —</option>
              {options.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </label>
          <button type="submit" className={buttonClass} disabled={busy || !primaryId}>Dodaj zależność</button>
        </form>
      )}
    </Card>
  );
}
