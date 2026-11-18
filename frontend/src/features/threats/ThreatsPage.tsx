import { useState } from "react";

import { apiPost } from "../../api/client";
import { useThreatPage } from "../../api/hooks";
import type { Threat, ThreatSort } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { formatDate, THREAT_SOURCE_LABEL } from "../../shared/lib/labels";
import { useConfirm } from "../../shared/form";
import { PAGE_SIZES, useListParams } from "../../shared/lib/listParams";
import {
  ActionButton, Badge, buttonClass, Card, inputClass, PageHeader, Pagination, SearchInput, Table, td,
} from "../../shared/ui";
import { ThreatForm } from "./ThreatForm";

/** null = formularz zamknięty, "new" = nowe zagrożenie, Threat = edycja. */
type Editing = null | "new" | Threat;

/** Katalog zagrożeń (ISO 27005): prowadzi Risk Manager, pozostałe role biznesowe czytają. */
export default function ThreatsPage() {
  const user = useCurrentUser();
  const abilities = user.abilities ?? {};
  const list = useListParams<ThreatSort>("code");
  const showArchived = list.get("archived") === "true" && !!abilities.view_archived_threats;
  const threats = useThreatPage(list.apiQuery({ q: list.get("q"), source: list.get("source"), include_archived: showArchived }));
  const visible = threats.data.items;
  const [editing, setEditing] = useState<Editing>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const { confirm, dialog } = useConfirm();

  const setArchived = async (threat: Threat, archived: boolean) => {
    if (archived && !await confirm({
      title: `Zarchiwizować „${threat.name}”?`,
      message: "Zagrożenie zniknie z katalogu i nie będzie można wybrać go dla nowych ryzyk. Istniejące ryzyka nadal będą je wskazywać.",
      confirmLabel: "Archiwizuj",
      danger: true,
    })) {
      return;
    }
    setBusyId(threat.id);
    setActionError(null);
    try {
      await apiPost<Threat>(`/api/v1/threats/${threat.id}/${archived ? "archive" : "restore"}`, {});
      threats.reload();
    } catch (err) {
      setActionError((err as Error).message);
    } finally {
      setBusyId(null);
    }
  };

  const onSaved = () => {
    setEditing(null);
    threats.reload();
  };

  return (
    <>
      {dialog}
      <PageHeader title="Zagrożenia" subtitle="Katalog zagrożeń, z którego tworzy się ryzyka dla aktywów" />

      {editing && (
        <div className="mb-6">
          <Card title={editing === "new" ? "Nowe zagrożenie" : `Edycja: ${editing.name}`}>
            <ThreatForm key={editing === "new" ? "new" : editing.id} threat={editing === "new" ? null : editing}
              onSaved={onSaved} onCancel={() => setEditing(null)} />
          </Card>
        </div>
      )}

      <Card
        title={`Katalog (${threats.data.total})`}
        action={!editing && (
          <ActionButton allowed={abilities.create_threat} className={buttonClass} onClick={() => setEditing("new")}
            deniedReason="Katalog zagrożeń prowadzi Risk Manager">
            Dodaj zagrożenie
          </ActionButton>
        )}
      >
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <SearchInput placeholder="Kod, nazwa lub opis" value={list.get("q")}
            onChange={(q) => list.set({ q }, { replace: true })} />
          <label className="text-sm">
            <span className="block text-slate-600">Źródło</span>
            <select className={inputClass} value={list.get("source")} onChange={(e) => list.set({ source: e.target.value })}>
              <option value="">Wszystkie</option>
              {Object.entries(THREAT_SOURCE_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          {abilities.view_archived_threats && (
            <label className="flex items-center gap-2 pb-2 text-sm">
              <input type="checkbox" checked={showArchived} onChange={(e) => list.set({ archived: e.target.checked })} />
              Pokaż zarchiwizowane
            </label>
          )}
        </div>

        {threats.error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">Nie udało się pobrać zagrożeń: {threats.error}</p>}
        {actionError && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{actionError}</p>}

        {threats.loading && visible.length === 0 ? (
          <p className="py-6 text-center text-sm text-slate-500">Ładowanie…</p>
        ) : (
          <Table head={[{ label: "Kod", sort: "code" }, { label: "Nazwa", sort: "name" }, { label: "Źródło", sort: "source" }, "Akcje"]}
            empty={visible.length === 0} sort={list.sort} onSort={(s) => list.setSort(s as ThreatSort)}>
            {visible.map((t) => (
              <tr key={t.id} className={t.archived_at ? "bg-slate-50 text-slate-500" : undefined}>
                <td className={`${td} whitespace-nowrap font-mono text-xs`}>{t.code ?? "—"}</td>
                <td className={`${td} max-w-xl`}>
                  {t.name}
                  {t.archived_at && <Badge className="ml-2">zarchiwizowane {formatDate(t.archived_at)}</Badge>}
                  {t.description && <span className="block text-xs text-slate-500">{t.description}</span>}
                </td>
                <td className={`${td} whitespace-nowrap`}><Badge>{THREAT_SOURCE_LABEL[t.source]}</Badge></td>
                <td className={`${td} whitespace-nowrap`}>
                  <div className="flex gap-1.5">
                    {t.archived_at ? (
                      <ActionButton allowed={t.can?.restore} busy={busyId === t.id} onClick={() => setArchived(t, false)}
                        deniedReason="Zagrożenia przywraca Risk Manager">
                        Przywróć
                      </ActionButton>
                    ) : (
                      <>
                        <ActionButton allowed={t.can?.edit} onClick={() => setEditing(t)}
                          deniedReason="Katalog zagrożeń edytuje Risk Manager">
                          Edytuj
                        </ActionButton>
                        <ActionButton allowed={t.can?.archive} busy={busyId === t.id} onClick={() => setArchived(t, true)}
                          deniedReason="Zagrożenia archiwizuje Risk Manager">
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
        <Pagination page={list.page} size={list.size} total={threats.data.total} sizes={PAGE_SIZES}
          onPage={list.setPage} onSize={list.setSize} />
      </Card>
    </>
  );
}
