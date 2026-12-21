import { Link } from "react-router";

import { useAssets, useFindings, usePlans, useRisks } from "../../api/hooks";
import type { Finding, Risk } from "../../api/types";
import { isOpenPlan, PlanList } from "../plans/PlanList";
import { ListTable } from "../../shared/ListView";
import { Badge, Card, LevelBadge, PageHeader, StatCard, StatGrid, td } from "../../shared/ui";
import {
  ASSET_TYPE_LABEL, CLASSIFICATION_LABEL, FINDING_CLASSIFICATION_LABEL, FINDING_CLASSIFICATION_STYLE, formatDate,
  RISK_STATUS_LABEL, TREATMENT_LABEL,
} from "../../shared/lib/labels";

const riskText = (r: Risk) => [r.asset_name, r.threat_name];

/** Strategia „Akceptacja” bez wniosku w toku i bez ważnej akceptacji – bez wniosku zarząd nie ma czego rozpatrzyć. */
const needsAcceptanceRequest = (r: Risk) => r.treatment === "accept" && !!r.can?.request_acceptance;

function RiskRows({ risks, showTreatment }: { risks: Risk[]; showTreatment?: boolean }) {
  return (
    <ListTable items={risks} text={riskText} placeholder="Aktywo lub zagrożenie" head={["Aktywo / zagrożenie", "Wynik", "Poziom", showTreatment ? "Strategia" : "Status"]}
        row={(r) => (
        <tr key={r.id}>
          <td className={td}>
            <Link to={`/risks/${r.id}`} className="hover:underline">{r.asset_name}</Link>
            <span className="block text-xs text-slate-500">{r.threat_name}</span>
          </td>
          <td className={`${td} tabular-nums`}>{r.score ?? "—"}</td>
          <td className={td}>{r.level ? <LevelBadge level={r.level} /> : <span className="text-xs text-slate-500">do oceny</span>}</td>
          <td className={`${td} text-slate-600`}>
            {showTreatment
              ? needsAcceptanceRequest(r) ? <Badge className="bg-amber-50 text-amber-800 ring-amber-600/20">złóż wniosek o akceptację</Badge>
                : r.treatment ? TREATMENT_LABEL[r.treatment]
                : r.can?.choose_treatment ? <Badge className="bg-amber-50 text-amber-800 ring-amber-600/20">wybierz strategię</Badge>
                : "—"
              : RISK_STATUS_LABEL[r.status]}
          </td>
        </tr>
      )} />
  );
}

/** Działania korygujące z ustaleń audytowych, za które pracownik odpowiada (sam albo w zastępstwie). */
function FindingRows({ findings }: { findings: Finding[] }) {
  return (
    <ListTable items={findings} text={(f) => [f.title, f.corrective_action]} placeholder="Ustalenie lub działanie" head={["Ustalenie", "Klasyfikacja", "Termin", "Stan"]}
        row={(f) => (
        <tr key={f.id}>
          <td className={td}>
            <Link to={`/findings?open=${f.id}`} className="hover:underline">{f.title}</Link>
            <span className="block text-xs text-slate-500">{f.corrective_action}</span>
            {f.review_note && f.status === "action_planned" && (
              <span className="block text-xs text-amber-800">Audytor odrzucił wykonanie: „{f.review_note}”</span>
            )}
          </td>
          <td className={td}><Badge className={FINDING_CLASSIFICATION_STYLE[f.classification]}>{FINDING_CLASSIFICATION_LABEL[f.classification]}</Badge></td>
          <td className={`${td} tabular-nums`}>
            {f.action_due_date ? formatDate(f.action_due_date) : "—"}
            {f.overdue && <Badge className="ml-1 bg-red-100 text-red-800 ring-red-600/20">po terminie</Badge>}
          </td>
          <td className={td}>
            {f.can?.report
              ? <Badge className="bg-amber-50 text-amber-800 ring-amber-600/20">zgłoś wykonanie</Badge>
              : <span className="text-xs text-slate-500">czeka na audytora</span>}
          </td>
        </tr>
      )} />
  );
}

/** Panel pracownika (sekcja „Moje”): własne aktywa, ich ryzyka i ryzyka, za które odpowiada. Relacje podaje API. */
export default function EmployeeDashboard() {
  const assets = useAssets();
  const risks = useRisks();
  const myAssets = assets.data.filter((a) => a.my_relation?.includes("asset_owner"));
  const critical = myAssets.filter((a) => a.criticality === 3);
  const byScore = (a: Risk, b: Risk) => (b.score ?? 0) - (a.score ?? 0);
  const onMyAssets = risks.data.filter((r) => r.my_relation?.includes("asset_owner") && r.status !== "closed").sort(byScore);
  const owned = risks.data.filter((r) => r.my_relation?.includes("risk_owner") && r.status !== "closed").sort(byScore);
  const decisions = owned.filter((r) => (r.can?.choose_treatment && !r.treatment) || needsAcceptanceRequest(r));
  const plans = usePlans();
  const myTasks = plans.data.filter((p) => p.my_relation?.includes("assignee") && isOpenPlan(p));
  const overdueTasks = myTasks.filter((p) => p.overdue);
  const findings = useFindings();
  const myFindings = findings.data.filter((f) =>
    (f.my_relation?.includes("action_owner") || f.my_relation?.includes("delegate"))
    && (f.status === "action_planned" || f.status === "action_done"));
  const findingsToDo = myFindings.filter((f) => f.can?.report);

  return (
    <>
      <PageHeader title="Panel pracownika" subtitle="Aktywa, których jesteś właścicielem, ich ryzyka i Twoje zadania" />

      <StatGrid>
        <StatCard label="Moje aktywa" value={myAssets.length} hint={`${critical.length} o krytyczności 3`} />
        <StatCard label="Ryzyka na moich aktywach" value={onMyAssets.length} />
        <StatCard label="Moje ryzyka" value={owned.length} hint="jestem właścicielem ryzyka" />
        <StatCard label="Do decyzji" value={decisions.length} hint="strategia albo wniosek o akceptację" tone={decisions.length ? "warning" : "good"} />
        <StatCard label="Moje zadania" value={myTasks.length} hint={`${overdueTasks.length} po terminie`} tone={overdueTasks.length ? "critical" : "neutral"} />
        <StatCard label="Ustalenia audytowe" value={findingsToDo.length} hint="działania korygujące do wykonania"
          tone={myFindings.some((f) => f.overdue) ? "critical" : findingsToDo.length ? "warning" : "neutral"} />
      </StatGrid>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Moje aktywa" className="lg:col-span-2"
          action={<Link to="/assets" className="text-xs text-slate-600 hover:underline">Ewidencja i dodawanie →</Link>}>
          {assets.error && <p role="alert" className="mb-3 text-sm text-red-700">Nie udało się pobrać aktywów: {assets.error}</p>}
          <ListTable items={myAssets} text={(a) => [a.name, a.location, ASSET_TYPE_LABEL[a.asset_type]]} placeholder="Nazwa, lokalizacja lub typ"
            loading={assets.loading} head={["Nazwa", "Typ", "Klasyfikacja", "C", "I", "A", "Krytyczność"]}
            row={(a) => (
              <tr key={a.id}>
                <td className={td}>
                  {a.name}
                  {a.location && <span className="block text-xs text-slate-500">{a.location}</span>}
                </td>
                <td className={td}>{ASSET_TYPE_LABEL[a.asset_type]}</td>
                <td className={td}><Badge>{CLASSIFICATION_LABEL[a.classification ?? "internal"]}</Badge></td>
                <td className={`${td} tabular-nums`}>{a.confidentiality}</td>
                <td className={`${td} tabular-nums`}>{a.integrity}</td>
                <td className={`${td} tabular-nums`}>{a.availability}</td>
                <td className={`${td} font-semibold tabular-nums`}>{a.criticality}/3</td>
              </tr>
            )} />
        </Card>

        <Card title="Ryzyka na moich aktywach"
          action={<Link to="/risks" className="text-xs text-slate-600 hover:underline">Zgłoś ryzyko →</Link>}>
          {risks.error && <p role="alert" className="mb-3 text-sm text-red-700">Nie udało się pobrać ryzyk: {risks.error}</p>}
          <RiskRows risks={onMyAssets} />
        </Card>
        <Card title="Ryzyka, za które odpowiadam">
          <RiskRows risks={owned} showTreatment />
        </Card>
        <Card title="Moje zadania (plany mitygacji)" className="lg:col-span-2">
          <PlanList plans={myTasks} onChanged={plans.reload} showRisk empty="Nie masz otwartych zadań" />
        </Card>
        <Card title="Moje działania korygujące (ustalenia audytowe)" className="lg:col-span-2"
          action={<Link to="/findings" className="text-xs text-slate-600 hover:underline">Wszystkie ustalenia →</Link>}>
          {findings.error && <p role="alert" className="mb-3 text-sm text-red-700">Nie udało się pobrać ustaleń: {findings.error}</p>}
          <FindingRows findings={myFindings} />
        </Card>
      </div>
    </>
  );
}
