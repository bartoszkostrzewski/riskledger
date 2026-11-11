import { useMemo, useState } from "react";

import { apiPost } from "../../api/client";
import { useThreats } from "../../api/hooks";
import type { Threat, ThreatSource } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { formatDate, THREAT_SOURCE_LABEL } from "../../shared/lib/labels";
import { ActionButton, Badge, buttonClass, Card, inputClass, PageHeader, Table, td } from "../../shared/ui";
import { ThreatForm } from "./ThreatForm";

/** null = formularz zamknięty, "new" = nowe zagrożenie, Threat = edycja. */
type Editing = null | "new" | Threat;

/** Katalog zagrożeń (ISO 27005): prowadzi Risk Manager, pozostałe role biznesowe czytają. */
export default function ThreatsPage() {
  const user = useCurrentUser();
  const abilities = user.abilities ?? {};
  const [showArchived, setShowArchived] = useState(false);
  const threats = useThreats(showArchived);

  const [query, setQuery] = useState("");
  const [source, setSource] = useState<ThreatSource | "">("");
  const [editing, setEditing] = useState<Editing>(null);
  const [busyId, setBusyId] = useState<number | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return threats.data.filter((t) =>
      (!q || t.name.toLowerCase().includes(q) || (t.code ?? "").toLowerCase().includes(q)
        || (t.description ?? "").toLowerCase().includes(q))
      && (!source || t.source === source),
    );
  }, [threats.data, query, source]);

  const setArchived = async (threat: Threat, archived: boolean) => {
    if (archived && !window.confirm(`Zarchiwizować „${threat.name}”? Zniknie z katalogu, ale istniejące ryzyka nadal będą je wskazywać.`)) {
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
        title={`Katalog (${visible.length})`}
        action={!editing && (
          <ActionButton allowed={abilities.create_threat} className={buttonClass} onClick={() => setEditing("new")}
            deniedReason="Katalog zagrożeń prowadzi Risk Manager">
            Dodaj zagrożenie
          </ActionButton>
        )}
      >
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <label className="min-w-48 flex-1 text-sm">
            <span className="block text-slate-600">Szukaj</span>
            <input className={inputClass} placeholder="Kod, nazwa lub opis" value={query} onChange={(e) => setQuery(e.target.value)} />
          </label>
          <label className="text-sm">
            <span className="block text-slate-600">Źródło</span>
            <select className={inputClass} value={source} onChange={(e) => setSource(e.target.value as ThreatSource | "")}>
              <option value="">Wszystkie</option>
              {Object.entries(THREAT_SOURCE_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          {abilities.view_archived_threats && (
            <label className="flex items-center gap-2 pb-2 text-sm">
              <input type="checkbox" checked={showArchived} onChange={(e) => setShowArchived(e.target.checked)} />
              Pokaż zarchiwizowane
            </label>
          )}
        </div>

        {threats.error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">Nie udało się pobrać zagrożeń: {threats.error}</p>}
        {actionError && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{actionError}</p>}

        {threats.loading && threats.data.length === 0 ? (
          <p className="py-6 text-center text-sm text-slate-500">Ładowanie…</p>
        ) : (
          <Table head={["Kod", "Nazwa", "Źródło", "Akcje"]} empty={visible.length === 0}>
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
      </Card>
    </>
  );
}
