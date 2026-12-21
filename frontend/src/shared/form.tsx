// Wspólne elementy formularzy: pole z etykietą i błędem, komunikat ogólny, przyciski i potwierdzenie.
import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";

import { FIELDS_INVALID } from "../api/client";
import { buttonClass, inputClass } from "./ui";

const invalidInputClass = inputClass
  .replace("border-slate-300", "border-red-400")
  .replace("focus:border-slate-500", "focus:border-red-500")
  .replace("focus:ring-slate-200", "focus:ring-red-100");

/** Atrybuty kontrolki w polu: id dla etykiety, styl błędu i powiązanie z komunikatem dla czytników ekranu. */
export interface FieldControl {
  id: string;
  className: string;
  "aria-invalid"?: true;
  "aria-describedby"?: string;
}

/** Pole formularza. `children` dostaje atrybuty kontrolki, np. `{(c) => <input {...c} value=… />}`. */
export function Field({ label, error, hint, className = "", children }: {
  label: ReactNode;
  error?: string;
  hint?: ReactNode;
  className?: string;
  children: (control: FieldControl) => ReactNode;
}) {
  const id = useId();
  const errorId = error ? `${id}-error` : undefined;
  const hintId = hint ? `${id}-hint` : undefined;
  const describedBy = [errorId, hintId].filter(Boolean).join(" ");
  return (
    <div className={`text-sm ${className}`}>
      <label htmlFor={id} className="block font-medium text-slate-700">{label}</label>
      {children({
        id,
        className: `mt-1 ${error ? invalidInputClass : inputClass}`,
        "aria-invalid": error ? true : undefined,
        "aria-describedby": describedBy || undefined,
      })}
      {error && <p id={errorId} className="mt-1 text-xs font-medium text-red-700">{error}</p>}
      {hint && <p id={hintId} className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

/**
 * Komunikat nad formularzem. Błąd przypięty do pola pokazujemy przy polu, a tu tylko „Popraw zaznaczone pola”,
 * żeby ta sama treść nie pojawiała się dwa razy.
 */
export function FormError({ error, fieldMessages }: { error: string | null; fieldMessages: string[] }) {
  if (!error) return null;
  const text = error === FIELDS_INVALID || fieldMessages.includes(error) ? `${FIELDS_INVALID}.` : error;
  return <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{text}</p>;
}

const secondaryButtonClass =
  "rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-60";

/** Przyciski formularza: wysłanie (wyłączone w trakcie zapisu) i opcjonalnie anulowanie. */
export function FormActions({ busy, label, onCancel, disabled = false, className = "flex gap-2" }: {
  busy: boolean;
  label: ReactNode;
  onCancel?: () => void;
  disabled?: boolean;
  className?: string;
}) {
  return (
    <div className={className}>
      <button type="submit" disabled={busy || disabled} aria-busy={busy || undefined} className={buttonClass}>
        {busy ? "Zapisywanie…" : label}
      </button>
      {onCancel && <button type="button" onClick={onCancel} disabled={busy} className={secondaryButtonClass}>Anuluj</button>}
    </div>
  );
}

// ───────────────────────────── Potwierdzenie ─────────────────────────────
export interface ConfirmOptions {
  title: string;
  message: ReactNode;
  confirmLabel: string;
  /** Operacja zmieniająca stan rejestru (archiwizacja, odwołanie) – przycisk w kolorze ostrzeżenia. */
  danger?: boolean;
}

/**
 * Potwierdzenie w oknie modalnym zamiast `window.confirm`: własna treść i przyciski, a natywny `<dialog>`
 * zapewnia przechwycenie fokusu i zamknięcie klawiszem Esc. Fokus startuje na „Anuluj” (bezpieczny wybór).
 *
 * Użycie: `const { confirm, dialog } = useConfirm();` → `{dialog}` w JSX, `if (await confirm({...})) …`.
 */
export function useConfirm() {
  const [request, setRequest] = useState<{ options: ConfirmOptions; resolve: (ok: boolean) => void } | null>(null);

  const confirm = useCallback(
    (options: ConfirmOptions) => new Promise<boolean>((resolve) => setRequest({ options, resolve })),
    [],
  );
  const close = (ok: boolean) => {
    request?.resolve(ok);
    setRequest(null);
  };

  const dialog = request ? <ConfirmDialog {...request.options} onClose={close} /> : null;
  return { confirm, dialog };
}

function ConfirmDialog({ title, message, confirmLabel, danger = false, onClose }: ConfirmOptions & {
  onClose: (ok: boolean) => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const cancelRef = useRef<HTMLButtonElement>(null);
  const titleId = useId();
  useEffect(() => {
    // Okno odmontowujemy (a nie zamykamy przez close()), więc fokus na przycisk, który je otworzył, wraca ręcznie.
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    ref.current?.showModal();
    // Fokus po otwarciu (wzorzec dialogu WAI-ARIA): na bezpiecznym wyborze, a nie na „Archiwizuj”.
    cancelRef.current?.focus();
    return () => opener?.focus();
  }, []);

  return (
    <dialog ref={ref} aria-labelledby={titleId}
      onCancel={(e) => { e.preventDefault(); onClose(false); }}
      className="m-auto w-full max-w-md rounded-lg p-0 shadow-xl backdrop:bg-slate-900/40">
      <div className="p-5">
        <h2 id={titleId} className="text-base font-semibold text-slate-900">{title}</h2>
        <div className="mt-2 text-sm text-slate-600">{message}</div>
        <div className="mt-5 flex justify-end gap-2">
          <button ref={cancelRef} type="button" className={secondaryButtonClass} onClick={() => onClose(false)}>
            Anuluj
          </button>
          <button type="button" onClick={() => onClose(true)}
            className={danger
              ? "rounded-md bg-red-700 px-3 py-2 text-sm font-medium text-white hover:bg-red-600"
              : buttonClass}>
            {confirmLabel}
          </button>
        </div>
      </div>
    </dialog>
  );
}
