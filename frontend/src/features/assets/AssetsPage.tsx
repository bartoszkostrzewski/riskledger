import { useState } from "react";
import { Link } from "react-router";

import { apiPost } from "../../api/client";
import { useAssetPage, useUserDirectory } from "../../api/hooks";
import type { Asset, AssetSort } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { ASSET_TYPE_LABEL, CLASSIFICATION_LABEL, formatDate } from "../../shared/lib/labels";
import { useConfirm } from "../../shared/form";
import { PAGE_SIZES, useListParams } from "../../shared/lib/listParams";
import { byId } from "../../shared/lib/lookup";
import { isUnseen, loadSeen } from "../../shared/lib/seenAssets";
import {
  ActionButton, Badge, buttonClass, Card, inputClass, PageHeader, Pagination, RelationBadge, SearchInput, Table, td,
} from "../../shared/ui";
import { AssetForm } from "./AssetForm";

/** null = formularz zamknięty, "new" = nowe aktywo, Asset = edycja. */
type Editing = null | "new" | Asset;

/** Ewidencja aktywów informacyjnych (ISO 27001 A.5.9). Przyciski według pól `can` i `abilities` z API. */
export default function AssetsPage() {
  const user = useCurrentUser();
  const abilities = user.abilities ?? {};
  // Odczyt raz na wejście do rejestru; otwarcie aktywa zapisuje je jako przeczytane.
  const [seen] = useState(() => loadSeen(user.id));
  // Domyślnie najnowsze na górze – świeżo zarejestrowane aktywa (np. do przeglądu przez RM) są od razu widoczne.
  const list = useListParams<AssetSort>("-created_at");
  const showArchived = list.get("archived") === "true" && !!abilities.view_archived_assets;
  const assets = useAssetPage(list.apiQuery({
    q: list.get("q"), asset_type: list.get("type"), classification: list.get("classification"),
    mine: list.get("mine") === "true", include_archived: showArchived,
  }));
  const visible = assets.data.items;
  const directory = useUserDirectory();
  const people = byId(directory.data);

  const [editing, setEditing] = useState<Editing>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const { confirm, dialog } = useConfirm();

  const setArchived = async (asset: Asset, archived: boolean) => {
    if (archived && !await confirm({
      title: `Zarchiwizować „${asset.name}”?`,
      message: "Aktywo zniknie z ewidencji, ale zostanie w historii i Risk Manager może je przywrócić. "
        + "Do zarchiwizowanego aktywa nie zgłosi się nowych ryzyk.",
      confirmLabel: "Archiwizuj",
      danger: true,
    })) {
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
      {dialog}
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
        title={`Ewidencja (${assets.data.total})`}
        action={!editing && (
          <ActionButton allowed={abilities.create_asset} className={buttonClass} onClick={() => setEditing("new")}
            deniedReason="Aktywa rejestruje Risk Manager albo Pracownik (na siebie)">
            Dodaj aktywo
          </ActionButton>
        )}
      >
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <SearchInput placeholder="Nazwa lub lokalizacja" value={list.get("q")}
            onChange={(q) => list.set({ q }, { replace: true })} />
          <label className="text-sm">
            <span className="block text-slate-600">Typ</span>
            <select className={inputClass} value={list.get("type")} onChange={(e) => list.set({ type: e.target.value })}>
              <option value="">Wszystkie</option>
              {Object.entries(ASSET_TYPE_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label className="text-sm">
            <span className="block text-slate-600">Klasyfikacja</span>
            <select className={inputClass} value={list.get("classification")}
              onChange={(e) => list.set({ classification: e.target.value })}>
              <option value="">Wszystkie</option>
              {Object.entries(CLASSIFICATION_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={list.get("mine") === "true"} onChange={(e) => list.set({ mine: e.target.checked })} />
            Tylko moje
          </label>
          {abilities.view_archived_assets && (
            <label className="flex items-center gap-2 pb-2 text-sm">
              <input type="checkbox" checked={showArchived} onChange={(e) => list.set({ archived: e.target.checked })} />
              Pokaż zarchiwizowane
            </label>
          )}
        </div>

        {assets.error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">Nie udało się pobrać aktywów: {assets.error}</p>}
        {actionError && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{actionError}</p>}

        {assets.loading && visible.length === 0 ? (
          <p className="py-6 text-center text-sm text-slate-500">Ładowanie…</p>
        ) : (
          <Table head={[{ label: "Nazwa", sort: "name" }, { label: "Typ", sort: "asset_type" },
            { label: "Klasyfikacja", sort: "classification" }, "C", "I", "A", { label: "Krytyczność", sort: "criticality" },
            "Właściciel", { label: "Dodano", sort: "created_at" }, "Akcje"]} empty={visible.length === 0} sort={list.sort} onSort={(s) => list.setSort(s as AssetSort)}>
            {visible.map((a) => (
              <tr key={a.id} className={a.archived_at ? "bg-slate-50 text-slate-500" : undefined}>
                <td className={td}>
                  <Link to={`/assets/${a.id}`} className="font-medium text-slate-900 hover:underline">{a.name}</Link>
                  <RelationBadge relation={a.my_relation} />
                  {!a.archived_at && isUnseen(seen, a) && <Badge className="ml-2 bg-sky-50 text-sky-800 ring-sky-600/20">nowe</Badge>}
                  {a.archived_at && <Badge className="ml-2">zarchiwizowane {formatDate(a.archived_at)}</Badge>}
                  {a.location && <span className="block text-xs text-slate-500">{a.location}</span>}
                </td>
                <td className={td}>{ASSET_TYPE_LABEL[a.asset_type]}</td>
                <td className={td}><Badge>{CLASSIFICATION_LABEL[a.classification ?? "internal"]}</Badge></td>
                <td className={`${td} tabular-nums`}>{a.confidentiality}</td>
                <td className={`${td} tabular-nums`}>{a.integrity}</td>
                <td className={`${td} tabular-nums`}>{a.availability}</td>
                <td className={`${td} whitespace-nowrap font-semibold tabular-nums`}>{a.criticality}/3
                  {a.criticality_inherited && <span className="block text-xs font-normal text-slate-500">dziedziczona</span>}</td>
                <td className={td}>{ownerName(a.owner_id)}</td>
                <td className={`${td} whitespace-nowrap text-slate-500 tabular-nums`}>{formatDate(a.created_at)}</td>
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
        <Pagination page={list.page} size={list.size} total={assets.data.total} sizes={PAGE_SIZES}
          onPage={list.setPage} onSize={list.setSize} />
      </Card>
    </>
  );
}
