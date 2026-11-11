import { useMemo, useState } from "react";

import { apiPost } from "../../api/client";
import { useAssets, useUserDirectory } from "../../api/hooks";
import type { Asset, AssetType, Classification } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { ASSET_TYPE_LABEL, CLASSIFICATION_LABEL, formatDate } from "../../shared/lib/labels";
import { byId } from "../../shared/lib/lookup";
import {
  ActionButton, Badge, buttonClass, Card, inputClass, PageHeader, RelationBadge, Table, td,
} from "../../shared/ui";
import { AssetForm } from "./AssetForm";

/** null = formularz zamknięty, "new" = nowe aktywo, Asset = edycja. */
type Editing = null | "new" | Asset;

/** Ewidencja aktywów informacyjnych (ISO 27001 A.5.9). Przyciski według pól `can` i `abilities` z API. */
export default function AssetsPage() {
  const user = useCurrentUser();
  const abilities = user.abilities ?? {};
  const [showArchived, setShowArchived] = useState(false);
  const assets = useAssets(showArchived);
  const directory = useUserDirectory();
  const people = byId(directory.data);

  const [query, setQuery] = useState("");
  const [type, setType] = useState<AssetType | "">("");
  const [classification, setClassification] = useState<Classification | "">("");
  const [onlyMine, setOnlyMine] = useState(false);
  const [editing, setEditing] = useState<Editing>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return assets.data.filter((a) =>
      (!q || a.name.toLowerCase().includes(q) || (a.location ?? "").toLowerCase().includes(q))
      && (!type || a.asset_type === type)
      && (!classification || a.classification === classification)
      && (!onlyMine || a.my_relation?.includes("asset_owner")),
    );
  }, [assets.data, query, type, classification, onlyMine]);

  const setArchived = async (asset: Asset, archived: boolean) => {
    if (archived && !window.confirm(`Zarchiwizować „${asset.name}”? Aktywo zniknie z ewidencji, ale zostanie w historii i można je przywrócić.`)) {
      return;
    }
    setBusyId(asset.id);
    setActionError(null);
    try {
      await apiPost<Asset>(`/api/v1/assets/${asset.id}/${archived ? "archive" : "restore"}`, {});
      assets.reload();
    } catch (err) {
      setActionError((err as Error).message);
    } finally {
      setBusyId(null);
    }
  };

  const onSaved = () => {
    setEditing(null);
    assets.reload();
  };

  const ownerName = (id: number | null | undefined) =>
    id == null ? <span className="text-amber-700">brak</span> : people.get(id)?.full_name ?? `#${id}`;

  return (
    <>
      <PageHeader title="Aktywa" subtitle="Ewidencja aktywów informacyjnych z oceną poufności, integralności i dostępności" />

      {editing && (
        <div className="mb-6">
          <Card title={editing === "new" ? "Nowe aktywo" : `Edycja: ${editing.name}`}>
            <AssetForm key={editing === "new" ? "new" : editing.id} asset={editing === "new" ? null : editing}
              directory={directory.data} onSaved={onSaved} onCancel={() => setEditing(null)} />
          </Card>
        </div>
      )}

      <Card
        title={`Ewidencja (${visible.length})`}
        action={!editing && (
          <ActionButton allowed={abilities.create_asset} className={buttonClass} onClick={() => setEditing("new")}
            deniedReason="Aktywa rejestruje Risk Manager albo Pracownik (na siebie)">
            Dodaj aktywo
          </ActionButton>
        )}
      >
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <label className="min-w-48 flex-1 text-sm">
            <span className="block text-slate-600">Szukaj</span>
            <input className={inputClass} placeholder="Nazwa lub lokalizacja" value={query} onChange={(e) => setQuery(e.target.value)} />
          </label>
          <label className="text-sm">
            <span className="block text-slate-600">Typ</span>
            <select className={inputClass} value={type} onChange={(e) => setType(e.target.value as AssetType | "")}>
              <option value="">Wszystkie</option>
              {Object.entries(ASSET_TYPE_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label className="text-sm">
            <span className="block text-slate-600">Klasyfikacja</span>
            <select className={inputClass} value={classification}
              onChange={(e) => setClassification(e.target.value as Classification | "")}>
              <option value="">Wszystkie</option>
              {Object.entries(CLASSIFICATION_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={onlyMine} onChange={(e) => setOnlyMine(e.target.checked)} />
            Tylko moje
          </label>
          {abilities.view_archived_assets && (
            <label className="flex items-center gap-2 pb-2 text-sm">
              <input type="checkbox" checked={showArchived} onChange={(e) => setShowArchived(e.target.checked)} />
              Pokaż zarchiwizowane
            </label>
          )}
        </div>

        {assets.error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">Nie udało się pobrać aktywów: {assets.error}</p>}
        {actionError && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{actionError}</p>}

        {assets.loading && assets.data.length === 0 ? (
          <p className="py-6 text-center text-sm text-slate-500">Ładowanie…</p>
        ) : (
          <Table head={["Nazwa", "Typ", "Klasyfikacja", "C", "I", "A", "Krytyczność", "Właściciel", "Akcje"]} empty={visible.length === 0}>
            {visible.map((a) => (
              <tr key={a.id} className={a.archived_at ? "bg-slate-50 text-slate-500" : undefined}>
                <td className={td}>
                  {a.name}
                  <RelationBadge relation={a.my_relation} />
                  {a.archived_at && <Badge className="ml-2">zarchiwizowane {formatDate(a.archived_at)}</Badge>}
                  {a.location && <span className="block text-xs text-slate-500">{a.location}</span>}
                </td>
                <td className={td}>{ASSET_TYPE_LABEL[a.asset_type]}</td>
                <td className={td}><Badge>{CLASSIFICATION_LABEL[a.classification ?? "internal"]}</Badge></td>
                <td className={`${td} tabular-nums`}>{a.confidentiality}</td>
                <td className={`${td} tabular-nums`}>{a.integrity}</td>
                <td className={`${td} tabular-nums`}>{a.availability}</td>
                <td className={`${td} font-semibold tabular-nums`}>{a.criticality}/3</td>
                <td className={td}>{ownerName(a.owner_id)}</td>
                <td className={`${td} whitespace-nowrap`}>
                  <div className="flex gap-1.5">
                    {a.archived_at ? (
                      <ActionButton allowed={a.can?.restore} busy={busyId === a.id} onClick={() => setArchived(a, false)}
                        deniedReason="Aktywa przywraca Risk Manager">
                        Przywróć
                      </ActionButton>
                    ) : (
                      <>
                        <ActionButton allowed={a.can?.edit} onClick={() => setEditing(a)}
                          deniedReason="Edytuje Risk Manager albo właściciel aktywa">
                          Edytuj
                        </ActionButton>
                        <ActionButton allowed={a.can?.archive} busy={busyId === a.id} onClick={() => setArchived(a, true)}
                          deniedReason="Aktywa archiwizuje Risk Manager">
                          Archiwizuj
                        </ActionButton>
                      </>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Card>
    </>
  );
}
