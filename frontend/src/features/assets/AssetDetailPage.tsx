import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { useAsset, useUserDirectory } from "../../api/hooks";
import { ASSET_TYPE_LABEL, CIA_LABEL, CLASSIFICATION_LABEL, formatDate } from "../../shared/lib/labels";
import { byId } from "../../shared/lib/lookup";
import { Badge, Card, PageHeader, RelationBadge } from "../../shared/ui";
import { RiskCreateForm, type RiskDraft } from "../risks/RiskCreateForm";
import { ComponentsCard } from "./ComponentsCard";

/** Aktywo: opis, ocena CIA i – dla oprogramowania – pakiety z podatnościami (OSV.dev). */
export default function AssetDetailPage() {
  const id = Number(useParams().id);
  const asset = useAsset(id);
  const people = byId(useUserDirectory().data);
  const navigate = useNavigate();
  const [draft, setDraft] = useState<RiskDraft | null>(null);

  if (asset.error) {
    return (
      <Card title="Nie udało się otworzyć aktywa">
        <p className="text-sm text-red-700">{asset.error}</p>
        <Link to="/assets" className="mt-3 inline-block text-sm underline">Wróć do ewidencji</Link>
      </Card>
    );
  }
  const a = asset.data;
  if (!a) return <p className="text-sm text-slate-500">Ładowanie…</p>;

  return (
    <>
      <Link to="/assets" className="text-sm text-slate-600 hover:underline">← Ewidencja aktywów</Link>
      <PageHeader title={a.name} subtitle={`${ASSET_TYPE_LABEL[a.asset_type]} · ${CLASSIFICATION_LABEL[a.classification ?? "internal"]}`} />

      <div className="mb-6 grid gap-6 lg:grid-cols-3">
        <Card title="Opis" className="lg:col-span-2">
          <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2">
            <div><dt className="text-slate-600">Właściciel</dt>
              <dd>{a.owner_id ? people.get(a.owner_id)?.full_name ?? `#${a.owner_id}` : "brak"}<RelationBadge relation={a.my_relation} /></dd></div>
            <div><dt className="text-slate-600">Lokalizacja</dt><dd>{a.location ?? "—"}</dd></div>
            <div className="sm:col-span-2"><dt className="text-slate-600">Opis</dt><dd className="whitespace-pre-line">{a.description ?? "—"}</dd></div>
            {a.archived_at && <div><dt className="text-slate-600">Status</dt><dd><Badge>zarchiwizowane {formatDate(a.archived_at)}</Badge></dd></div>}
          </dl>
        </Card>
        <Card title="Ocena CIA">
          <dl className="space-y-1 text-sm">
            <div className="flex justify-between"><dt>Poufność</dt><dd>{a.confidentiality} – {CIA_LABEL[a.confidentiality]}</dd></div>
            <div className="flex justify-between"><dt>Integralność</dt><dd>{a.integrity} – {CIA_LABEL[a.integrity]}</dd></div>
            <div className="flex justify-between"><dt>Dostępność</dt><dd>{a.availability} – {CIA_LABEL[a.availability]}</dd></div>
            <div className="flex justify-between border-t border-slate-100 pt-1 font-semibold"><dt>Krytyczność</dt><dd>{a.criticality}/3</dd></div>
          </dl>
        </Card>
      </div>

      {draft && (
        <div className="mb-6">
          <Card title="Ryzyko z podatności pakietu">
            <RiskCreateForm initial={draft} onCancel={() => setDraft(null)} onCreated={(r) => navigate(`/risks/${r.id}`)} />
          </Card>
        </div>
      )}

      {a.asset_type === "software" ? (
        <ComponentsCard asset={a} onCreateRisk={(d) => { setDraft(d); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
      ) : (
        <p className="text-sm text-slate-600">Pakiety i ich podatności (OSV.dev) prowadzi się dla aktywów typu oprogramowanie.</p>
      )}
    </>
  );
}
