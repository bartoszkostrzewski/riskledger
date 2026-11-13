import { Link } from "react-router-dom";

import { useDelegations } from "../../api/hooks";
import { formatDate } from "../../shared/lib/labels";

/**
 * Informacja o trwających zastępstwach, w których zalogowana osoba jest stroną. Pełni rolę powiadomienia:
 * osoba zastępowana widzi, kto działa w jej imieniu (także gdy zastępstwo ustawił Risk Manager).
 */
export function DelegationNotice() {
  const active = useDelegations().data.filter((d) => d.status === "active");
  const replacing = active.filter((d) => d.my_relation?.includes("delegate"));
  const replacedBy = active.filter((d) => d.my_relation?.includes("delegator"));
  if (replacing.length === 0 && replacedBy.length === 0) return null;
  return (
    <div role="status" className="mb-6 space-y-1 rounded-lg border border-sky-200 bg-sky-50 px-4 py-2 text-sm text-sky-900">
      {replacing.map((d) => (
        <p key={d.id}>Zastępujesz: <b>{d.delegator_name}</b> do {formatDate(d.ends_on)} – obsługujesz sprawy tej osoby w zakresie zastępstwa.</p>
      ))}
      {replacedBy.map((d) => (
        <p key={d.id}><b>{d.delegate_name}</b> zastępuje Cię do {formatDate(d.ends_on)}.</p>
      ))}
      <Link to="/delegations" className="text-xs underline">Szczegóły zastępstw</Link>
    </div>
  );
}
