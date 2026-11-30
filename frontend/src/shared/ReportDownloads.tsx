import { useState } from "react";

import { apiDownload, ApiError } from "../api/client";
import { useCurrentUser } from "../auth/session";
import { Card, smallButtonClass } from "./ui";

/** Pobranie raportu (PDF albo CSV) z API: blokada w trakcie generowania i komunikat, gdy się nie uda. */
export function ReportButton({ path, fallbackName, children, className = smallButtonClass }: {
  path: string;
  fallbackName: string;
  children: string;
  className?: string;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const download = async () => {
    setBusy(true);
    setError(null);
    try {
      await apiDownload(path, fallbackName);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Brak połączenia z serwerem. Spróbuj ponownie.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <span className="inline-flex flex-col gap-1">
      <button type="button" className={className} disabled={busy} aria-busy={busy || undefined} onClick={download}>
        {busy ? "Generowanie…" : children}
      </button>
      {error && <span role="alert" className="text-xs text-red-700">{error}</span>}
    </span>
  );
}

/** Raporty dostępne dla zalogowanej osoby (według `abilities` z API). Bez uprawnień karta się nie pokazuje. */
export function ReportsCard() {
  const abilities = useCurrentUser().abilities ?? {};
  if (!abilities.download_risk_register && !abilities.download_soa && !abilities.download_asset_register) return null;
  return (
    <Card title="Raporty i eksport">
      <p className="mb-3 text-sm text-slate-600">
        Raport zawiera dane widoczne dla Ciebie w aplikacji. Każde pobranie zostaje w audit logu z hashem pliku.
        CSV otworzysz w Excelu (separator średnik).
      </p>
      <div className="flex flex-wrap gap-3">
        {abilities.download_risk_register && (<>
          <ReportButton path="/api/v1/reports/risk-register.pdf" fallbackName="rejestr-ryzyk.pdf">
            Rejestr ryzyk (PDF)
          </ReportButton>
          <ReportButton path="/api/v1/reports/risk-register.csv" fallbackName="rejestr-ryzyk.csv">
            Rejestr ryzyk (CSV)
          </ReportButton>
        </>)}
        {abilities.download_asset_register && (<>
          <ReportButton path="/api/v1/reports/asset-register.pdf" fallbackName="rejestr-aktywow.pdf">
            Rejestr aktywów (PDF)
          </ReportButton>
          <ReportButton path="/api/v1/reports/asset-register.csv" fallbackName="rejestr-aktywow.csv">
            Rejestr aktywów (CSV)
          </ReportButton>
        </>)}
        {abilities.download_soa && (
          <ReportButton path="/api/v1/reports/soa.pdf" fallbackName="deklaracja-stosowania.pdf">
            Deklaracja stosowania (PDF)
          </ReportButton>
        )}
      </div>
    </Card>
  );
}
