import { Fragment, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router";

import { apiPost, ApiError } from "../../api/client";
import { useSoaVersion, useSoaVersions } from "../../api/hooks";
import type { SoaEntry, SoaVersion, SoaVersionDetail } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { ReportButton } from "../../shared/ReportDownloads";
import {
  ANNEX_A_THEME_LABEL, formatDate, formatDateTime, IMPLEMENTATION_LABEL, SOA_STATUS_LABEL, SOA_STATUS_STYLE,
} from "../../shared/lib/labels";
import {
  ActionButton, Badge, buttonClass, Card, inputClass, PageHeader, SearchInput, smallButtonClass, Table, td,
} from "../../shared/ui";
import { ListTable } from "../../shared/ListView";
import { SoaEntryEditor } from "./SoaEntryEditor";
import { DecisionPanel, SubmitPanel } from "./SoaWorkflow";

const versionName = (v: SoaVersion) => (v.version ? `Wersja ${v.version}` : SOA_STATUS_LABEL[v.status]);
const isOpen = (v: SoaVersion) => v.status === "draft" || v.status === "pending";

/** Wersja pokazywana na start: otwarta (robocza albo czekająca), potem obowiązująca, potem najnowsza. */
function defaultVersion(versions: SoaVersion[]): number | null {
  return (versions.find(isOpen) ?? versions.find((v) => v.current) ?? versions[0])?.id ?? null;
}

/**
 * Deklaracja stosowania (ISO/IEC 27001 6.1.3 d): 93 kontrole Annex A. Risk Manager prowadzi wersję roboczą
 * i wysyła ją do zatwierdzenia, zarząd decyduje, audytor czyta. Przyciski według `can` i `abilities` z API.
 */
export default function SoaPage() {
  const abilities = useCurrentUser().abilities ?? {};
  const versions = useSoaVersions();
  const [params, setParams] = useSearchParams();
  const selectedId = Number(params.get("version")) || defaultVersion(versions.data);
  const detail = useSoaVersion(selectedId);
  const [actionError, setActionError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);

  const select = (id: number) => setParams({ version: String(id) });
  const refreshed = (v: SoaVersionDetail) => {
    versions.reload();
    detail.reload();
    select(v.id);
  };

  const createDraft = async () => {
    setCreating(true);
    setActionError(null);
    try {
      refreshed(await apiPost<SoaVersionDetail>("/api/v1/soa/versions", {}));
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Brak połączenia z serwerem. Spróbuj ponownie.");
    } finally {
      setCreating(false);
    }
  };

  const openExists = versions.data.some(isOpen);
  const version = detail.data;

  return (
    <>
      <PageHeader title="Deklaracja stosowania"
        subtitle="Kontrole ISO/IEC 27001:2022 Annex A: zastosowanie, uzasadnienie, stan wdrożenia i powiązane ryzyka" />

      <div className="mb-6">
        <Card title="Wersje"
          action={abilities.edit_soa && (
            <ActionButton allowed={!openExists} busy={creating} className={buttonClass} onClick={createDraft}
              deniedReason="Jest już wersja robocza albo wniosek czekający na decyzję zarządu">
              Nowa wersja robocza
            </ActionButton>
          )}>
          {actionError && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{actionError}</p>}
          {versions.error && <p role="alert" className="text-sm text-red-700">Nie udało się pobrać wersji: {versions.error}</p>}
          {!versions.loading && versions.data.length === 0 ? (
            <p className="text-sm text-slate-600">
              Nie ma jeszcze deklaracji stosowania.{abilities.edit_soa
                ? " Utwórz wersję roboczą: dostaniesz 93 kontrole Annex A do uzupełnienia."
                : " Przygotowuje ją Risk Manager, zatwierdza zarząd."}
            </p>
          ) : (
            <ListTable items={versions.data} text={(v) => [v.version, v.status, v.submitted_by_name]} placeholder="Wersja, status lub osoba"
                head={["Wersja", "Status", "Przygotowane przez", "Decyzja"]}
                row={(v) => (
                <tr key={v.id} className={v.id === selectedId ? "bg-slate-50" : undefined}>
                  <td className={td}>
                    <button type="button" className="font-medium hover:underline" aria-current={v.id === selectedId || undefined}
                      onClick={() => select(v.id)}>
                      {versionName(v)}
                    </button>
                    {v.current && <Badge className="ml-2 bg-emerald-50 text-emerald-800 ring-emerald-600/20">obowiązuje</Badge>}
                  </td>
                  <td className={td}><Badge className={SOA_STATUS_STYLE[v.status]}>{SOA_STATUS_LABEL[v.status]}</Badge></td>
                  <td className={`${td} text-slate-600`}>{v.created_by_name}, {formatDate(v.created_at)}</td>
                  <td className={`${td} text-slate-600`}>
                    {v.decided_by_name ? `${v.decided_by_name}, ${formatDateTime(v.decided_at!)}` : "—"}
                    {v.decision_note && <span className="block text-xs">„{v.decision_note}”</span>}
                  </td>
                </tr>
              )} />
          )}
        </Card>
      </div>

      {detail.error && <p role="alert" className="mb-3 text-sm text-red-700">Nie udało się pobrać wersji: {detail.error}</p>}
      {version && <VersionView version={version} onChanged={refreshed} canDownload={!!abilities.download_soa} />}
    </>
  );
}

function VersionView({ version, onChanged, canDownload }: {
  version: SoaVersionDetail;
  onChanged: (v: SoaVersionDetail) => void;
  canDownload: boolean;
}) {
  const [query, setQuery] = useState("");
  const [theme, setTheme] = useState("");
  const [onlyIncomplete, setOnlyIncomplete] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  const { counts } = version;

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return version.entries.filter((e) =>
      (!q || [e.control_code, e.title, e.justification ?? ""].some((x) => x.toLowerCase().includes(q)))
      && (!theme || e.theme === theme) && (!onlyIncomplete || !e.complete));
  }, [version.entries, query, theme, onlyIncomplete]);
  const groups = [...new Set(visible.map((e) => e.theme))];

  return (
    <div className="space-y-6">
      <Card title={`${versionName(version)} – ${SOA_STATUS_LABEL[version.status]}`}
        action={canDownload && (
          <ReportButton path={`/api/v1/reports/soa.pdf?version_id=${version.id}`} fallbackName="deklaracja-stosowania.pdf">
            {version.status === "approved" ? "Pobierz PDF" : "Pobierz PDF (projekt)"}
          </ReportButton>
        )}>
        <dl className="grid gap-x-6 gap-y-1 text-sm sm:grid-cols-4">
          <div><dt className="text-slate-600">Stosowane</dt><dd className="font-semibold">{counts.applicable}</dd></div>
          <div><dt className="text-slate-600">Wyłączone</dt><dd className="font-semibold">{counts.excluded}</dd></div>
          <div>
            <dt className="text-slate-600">Wdrożone / częściowo / planowane / nie</dt>
            <dd className="font-semibold">
              {counts.implemented} / {counts.partially_implemented} / {counts.planned} / {counts.not_implemented}
            </dd>
          </div>
          <div>
            <dt className="text-slate-600">Niekompletne</dt>
            <dd className={`font-semibold ${counts.incomplete ? "text-amber-700" : "text-emerald-700"}`}>{counts.incomplete}</dd>
          </div>
        </dl>
        {version.decision_note && <p className="mt-3 text-sm"><span className="text-slate-600">Uwagi zarządu:</span> {version.decision_note}</p>}
      </Card>

      {version.can?.submit && (
        <Card title="Wysłanie do zatwierdzenia przez zarząd">
          <SubmitPanel version={version} onDone={onChanged} />
        </Card>
      )}
      {(version.can?.approve || version.can?.reject) && (
        <Card title="Decyzja zarządu">
          <DecisionPanel version={version} onDone={onChanged} />
        </Card>
      )}

      <Card title={`Kontrole (${visible.length} z ${version.entries.length})`}>
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <SearchInput placeholder="Numer, nazwa kontroli lub uzasadnienie" value={query} onChange={setQuery} />
          <label className="text-sm">
            <span className="block text-slate-600">Grupa</span>
            <select className={inputClass} value={theme} onChange={(e) => setTheme(e.target.value)}>
              <option value="">Wszystkie</option>
              {Object.entries(ANNEX_A_THEME_LABEL).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
          </label>
          <label className="flex items-center gap-2 pb-2 text-sm">
            <input type="checkbox" checked={onlyIncomplete} onChange={(e) => setOnlyIncomplete(e.target.checked)} />
            Tylko niekompletne
          </label>
        </div>

        <Table head={["Kontrola", "Stosowana", "Wdrożenie", "Uzasadnienie", "Powiązane ryzyka", ""]} empty={visible.length === 0}>
          {groups.map((group) => (
            <Fragment key={group}>
              <tr className="bg-slate-50">
                <th colSpan={6} scope="colgroup" className="px-5 py-1.5 text-left text-xs font-semibold text-slate-700">
                  {ANNEX_A_THEME_LABEL[group] ?? group}
                </th>
              </tr>
              {visible.filter((e) => e.theme === group).map((e) => (
                <EntryRow key={e.control_code} entry={e} versionId={version.id} canEdit={!!version.can?.edit}
                  editing={editing === e.control_code} onEdit={() => setEditing(e.control_code)}
                  onClose={() => setEditing(null)} onSaved={(v) => { setEditing(null); onChanged(v); }} />
              ))}
            </Fragment>
          ))}
        </Table>
      </Card>
    </div>
  );
}

function EntryRow({ entry, versionId, canEdit, editing, onEdit, onClose, onSaved }: {
  entry: SoaEntry;
  versionId: number;
  canEdit: boolean;
  editing: boolean;
  onEdit: () => void;
  onClose: () => void;
  onSaved: (v: SoaVersionDetail) => void;
}) {
  return (
    <>
      <tr className={entry.applicable ? undefined : "text-slate-500"}>
        <td className={`${td} min-w-48`}>
          <span className="font-mono text-xs font-semibold">{entry.control_code}</span>
          <span className="block">{entry.title}</span>
        </td>
        <td className={td}>{entry.applicable ? "Tak" : "Nie"}</td>
        <td className={td}>
          {!entry.applicable ? "—"
            : entry.implementation ? IMPLEMENTATION_LABEL[entry.implementation]
            : <Badge className="bg-amber-50 text-amber-800 ring-amber-600/20">do uzupełnienia</Badge>}
        </td>
        <td className={`${td} max-w-md text-sm`}>
          {entry.justification ?? <Badge className="bg-amber-50 text-amber-800 ring-amber-600/20">brak uzasadnienia</Badge>}
        </td>
        <td className={`${td} text-sm`}>
          {entry.linked_risks?.length ? entry.linked_risks.map((r) => (
            <Link key={r.plan_id} to={`/risks/${r.risk_id}`} className="block hover:underline">
              R-{r.risk_id} {r.asset_name} <span className="text-slate-500">({r.threat_name})</span>
            </Link>
          )) : <span className="text-slate-500">—</span>}
        </td>
        <td className={td}>
          {canEdit && !editing && (
            <button type="button" className={smallButtonClass} onClick={onEdit}
              aria-label={`Edytuj ${entry.control_code}`}>Edytuj</button>
          )}
        </td>
      </tr>
      {editing && (
        <tr>
          <td colSpan={6} className="bg-slate-50 px-5 py-4">
            <SoaEntryEditor versionId={versionId} entry={entry} onSaved={onSaved} onCancel={onClose} />
          </td>
        </tr>
      )}
    </>
  );
}
