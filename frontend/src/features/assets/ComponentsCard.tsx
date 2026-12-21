import { Fragment, useState, type FormEvent } from "react";

import { apiDelete, apiPatch, apiPost, ApiError } from "../../api/client";
import { useAssetComponents } from "../../api/hooks";
import type { Asset, AssetComponent, ComponentCreate, Ecosystem, PackageVulnerability } from "../../api/types";
import { Field, FormActions, FormError, useConfirm } from "../../shared/form";
import { formatDateTime } from "../../shared/lib/labels";
import { LEVEL_STYLE } from "../../shared/lib/risk";
import { useSubmit } from "../../shared/lib/useSubmit";
import { ListView, useListView } from "../../shared/ListView";
import { ActionButton, Badge, Card, ExpandButton, smallButtonClass, Table, td } from "../../shared/ui";
import type { RiskDraft } from "../risks/RiskCreateForm";

const ECOSYSTEMS: Ecosystem[] = ["PyPI", "npm", "Maven", "Go", "NuGet", "crates.io", "RubyGems", "Packagist", "Pub", "Hex",
  "Debian", "Alpine", "Ubuntu"];
const SEVERITY_LABEL = { low: "niska", medium: "średnia", high: "wysoka", critical: "krytyczna" } as const;
/** Zagrożenie z katalogu startowego, do którego przypisujemy ryzyka z podatności pakietów. */
const VULNERABILITY_THREAT_CODE = "TH-07";

function SeverityBadge({ vuln }: { vuln: PackageVulnerability }) {
  if (!vuln.severity_level) return <Badge>ważność nieznana</Badge>;
  return (
    <Badge className={LEVEL_STYLE[vuln.severity_level].badge}>
      {SEVERITY_LABEL[vuln.severity_level]}{vuln.cvss_score != null && ` · CVSS ${vuln.cvss_score.toFixed(1)}`}
    </Badge>
  );
}

/** Szkic ryzyka z podatności: zagrożenie „Wykorzystanie podatności”, podatność opisana identyfikatorami i poprawką. */
export function riskDraftFrom(asset: Asset, component: AssetComponent, vuln: PackageVulnerability): RiskDraft {
  const ids = [...vuln.cve_ids, vuln.osv_id].join(", ");
  const fix = vuln.fixed_versions.length ? ` Poprawka w wersji: ${vuln.fixed_versions.join(", ")}.` : "";
  return {
    assetId: asset.id,
    threatCode: VULNERABILITY_THREAT_CODE,
    vulnerability: `${ids} w pakiecie ${component.ecosystem} ${component.name} ${component.version}.${fix}`,
    description: vuln.summary ?? undefined,
  };
}

function AddComponentForm({ assetId, onAdded }: { assetId: number; onAdded: () => void }) {
  const empty: ComponentCreate = { ecosystem: "PyPI", name: "", version: "" };
  const [form, setForm] = useState<ComponentCreate>(empty);
  const submit = useSubmit();
  const set = <K extends keyof ComponentCreate>(key: K, value: ComponentCreate[K]) => {
    setForm((f) => ({ ...f, [key]: value }));
    submit.clearField(key);
  };
  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submit.run(async () => {
      await apiPost(`/api/v1/assets/${assetId}/components`, { ...form, name: form.name.trim(), version: form.version.trim() });
      setForm(empty);
      onAdded();
    });
  };
  return (
    <form onSubmit={onSubmit} className="space-y-3">
      <FormError error={submit.error} fieldMessages={submit.fieldMessages} />
      <div className="grid gap-3 sm:grid-cols-[10rem_1fr_10rem]">
        <Field label="Ekosystem" error={submit.fieldError("ecosystem")}>
          {(c) => (
            <select {...c} value={form.ecosystem} onChange={(e) => set("ecosystem", e.target.value as Ecosystem)}>
              {ECOSYSTEMS.map((e) => <option key={e} value={e}>{e}</option>)}
            </select>
          )}
        </Field>
        <Field label="Nazwa pakietu" error={submit.fieldError("name")}>
          {(c) => <input {...c} required maxLength={200} placeholder="np. django" value={form.name} onChange={(e) => set("name", e.target.value)} />}
        </Field>
        <Field label="Wersja" error={submit.fieldError("version")}>
          {(c) => <input {...c} required maxLength={100} placeholder="np. 4.2.1" value={form.version} onChange={(e) => set("version", e.target.value)} />}
        </Field>
      </div>
      <FormActions busy={submit.busy} label="Dodaj pakiet" />
    </form>
  );
}

function VersionForm({ assetId, component, onDone }: { assetId: number; component: AssetComponent; onDone: () => void }) {
  const [version, setVersion] = useState(component.version);
  const submit = useSubmit();
  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submit.run(async () => {
      await apiPatch(`/api/v1/assets/${assetId}/components/${component.id}`, { version: version.trim() });
      onDone();
    });
  };
  return (
    <form onSubmit={onSubmit} className="flex flex-wrap items-end gap-2">
      <Field label={`Nowa wersja ${component.name}`} error={submit.fieldError("version") ?? submit.error ?? undefined}>
        {(c) => <input {...c} required maxLength={100} value={version} onChange={(e) => setVersion(e.target.value)} />}
      </Field>
      <FormActions busy={submit.busy} label="Zapisz" onCancel={onDone} />
    </form>
  );
}

/**
 * Pakiety aktywa typu oprogramowanie i ich podatności z OSV.dev (ISO 27001 A.8.8). Zadanie w tle sprawdza je
 * codziennie; Risk Manager może sprawdzić od razu. Z podatności można zgłosić ryzyko (wypełniony szkic).
 */
export function ComponentsCard({ asset, onCreateRisk }: { asset: Asset; onCreateRisk: (draft: RiskDraft) => void }) {
  const components = useAssetComponents(asset.id);
  const [open, setOpen] = useState<number | null>(null);
  const [editing, setEditing] = useState<number | null>(null);
  const [scanning, setScanning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { confirm, dialog } = useConfirm();

  const scan = async () => {
    setScanning(true);
    setError(null);
    try {
      await apiPost(`/api/v1/assets/${asset.id}/components/scan`, {});
      components.reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Brak połączenia z serwerem.");
    } finally {
      setScanning(false);
    }
  };

  const remove = async (component: AssetComponent) => {
    if (!await confirm({
      title: `Usunąć pakiet ${component.name} ${component.version}?`,
      message: "Pakiet zniknie z opisu aktywa razem z wykrytymi w nim podatnościami. Usunięcie zostaje w audit logu.",
      confirmLabel: "Usuń pakiet",
      danger: true,
    })) return;
    try {
      await apiDelete(`/api/v1/assets/${asset.id}/components/${component.id}`);
      components.reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Brak połączenia z serwerem.");
    }
  };

  const vulnerable = components.data.filter((c) => c.vulnerabilities.length > 0).length;
  const view = useListView(components.data, (c) => [c.name, c.ecosystem, c.version]);

  return (
    <Card title={`Pakiety i podatności (${components.data.length})`}
      action={(
        <ActionButton allowed={asset.can?.scan_vulnerabilities && components.data.length > 0} busy={scanning}
          className={smallButtonClass} onClick={scan}
          deniedReason={components.data.length ? "Sprawdzenie na żądanie uruchamia Risk Manager (codziennie robi to zadanie w tle)"
            : "Najpierw dodaj pakiety"}>
          {scanning ? "Sprawdzanie…" : "Sprawdź teraz w OSV.dev"}
        </ActionButton>
      )}>
      {dialog}
      {error && <p role="alert" className="mb-3 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
      {components.data.length > 0 && (
        <p className="mb-3 text-sm text-slate-600">
          {vulnerable ? `Podatne pakiety: ${vulnerable} z ${components.data.length}.` : "Żaden pakiet nie ma znanych podatności."}{" "}
          Dane: OSV.dev (wysyłamy tylko ekosystem, nazwę i wersję pakietu).
        </p>
      )}

      <ListView view={view} placeholder="Nazwa pakietu, ekosystem lub wersja" onCollapse={() => setOpen(null)}>
      <Table head={["Pakiet", "Wersja", "Podatności", "Sprawdzono", ""]} empty={!components.loading && view.visible.length === 0}>
        {view.visible.map((c) => (
          <Fragment key={c.id}>
            <tr>
              <td className={td}>
                <span className="mr-2 font-mono text-xs text-slate-500">{c.ecosystem}</span>
                {c.vulnerabilities.length
                  ? <ExpandButton expanded={open === c.id} onToggle={() => setOpen(open === c.id ? null : c.id)}>{c.name}</ExpandButton>
                  : c.name}
              </td>
              <td className={`${td} font-mono text-xs`}>{c.version}</td>
              <td className={td}>
                {c.vulnerabilities.length ? (
                  <span className="flex flex-wrap items-center gap-1.5">
                    <SeverityBadge vuln={c.vulnerabilities[0]} />
                    <span className="text-sm text-slate-600">{c.vulnerabilities.length} szt.</span>
                  </span>
                ) : c.last_scanned_at ? <span className="text-sm text-emerald-700">brak znanych</span> : <span className="text-sm text-slate-500">jeszcze nie sprawdzono</span>}
              </td>
              <td className={`${td} text-sm text-slate-600`}>
                {c.last_scanned_at ? formatDateTime(c.last_scanned_at) : "—"}
                {c.scan_error && <span role="alert" className="block text-xs text-red-700">{c.scan_error}</span>}
              </td>
              <td className={`${td} whitespace-nowrap`}>
                <div className="flex gap-1.5">
                  {c.can?.edit && <button type="button" className={smallButtonClass} onClick={() => setEditing(c.id)}>Zmień wersję</button>}
                  {c.can?.remove && <button type="button" className={smallButtonClass} onClick={() => remove(c)}>Usuń</button>}
                </div>
              </td>
            </tr>
            {editing === c.id && (
              <tr><td colSpan={5} className="bg-slate-50 px-5 py-3">
                <VersionForm assetId={asset.id} component={c} onDone={() => { setEditing(null); components.reload(); }} />
              </td></tr>
            )}
            {open === c.id && (
              <tr><td colSpan={5} className="bg-slate-50 px-5 py-3">
                <ul className="space-y-3">
                  {c.vulnerabilities.map((v) => (
                    <li key={v.osv_id} className="rounded-md border border-slate-200 bg-white p-3 text-sm">
                      <div className="flex flex-wrap items-center gap-2">
                        <SeverityBadge vuln={v} />
                        <a href={v.url} target="_blank" rel="noopener noreferrer" className="font-mono text-xs underline">{v.osv_id}</a>
                        {v.cve_ids.map((cve) => <span key={cve} className="font-mono text-xs text-slate-600">{cve}</span>)}
                      </div>
                      {v.summary && <p className="mt-1">{v.summary}</p>}
                      <p className="mt-1 text-xs text-slate-600">
                        {v.fixed_versions.length ? `Poprawka w wersji: ${v.fixed_versions.join(", ")}` : "Brak wersji z poprawką w OSV"}
                      </p>
                      {asset.can?.report_risk && (
                        <button type="button" className={`${smallButtonClass} mt-2`} onClick={() => onCreateRisk(riskDraftFrom(asset, c, v))}>
                          Utwórz ryzyko z tej podatności
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              </td></tr>
            )}
          </Fragment>
        ))}
      </Table>
      </ListView>

      {asset.can?.manage_components && (
        <div className="mt-5 border-t border-slate-100 pt-4">
          <h3 className="mb-2 text-sm font-semibold text-slate-700">Dodaj pakiet</h3>
          <AddComponentForm assetId={asset.id} onAdded={components.reload} />
        </div>
      )}
      {!asset.can?.manage_components && components.data.length === 0 && (
        <p className="mt-3 text-sm text-slate-600">Pakiety dodaje Risk Manager albo właściciel aktywa.</p>
      )}
    </Card>
  );
}
