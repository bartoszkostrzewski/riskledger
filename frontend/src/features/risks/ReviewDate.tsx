import type { Risk } from "../../api/types";
import { formatDate } from "../../shared/lib/labels";
import { Badge } from "../../shared/ui";

/** Termin przeglądu okresowego; po terminie – wyraźne oznaczenie (tekst, nie tylko kolor). */
export function ReviewDate({ risk }: { risk: Pick<Risk, "next_review_on" | "review_due"> }) {
  if (!risk.next_review_on) return <span className="text-slate-500">—</span>;
  return (
    <>
      <span className="tabular-nums">{formatDate(risk.next_review_on)}</span>
      {risk.review_due && <Badge className="ml-2 bg-amber-50 text-amber-800 ring-amber-600/20">do przeglądu</Badge>}
    </>
  );
}
