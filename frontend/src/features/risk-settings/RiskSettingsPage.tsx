import { useState, type FormEvent } from "react";

import { apiPost } from "../../api/client";
import { useRiskSettingsVersions } from "../../api/hooks";
import type { RiskSettings, SettingsProposal } from "../../api/types";
import { useCurrentUser } from "../../auth/session";
import { formatDateTime, LEVEL_LABEL } from "../../shared/lib/labels";
import { LEVELS, LEVEL_STYLE, riskLevel, type Thresholds } from "../../shared/lib/risk";
import { useRiskSettings } from "../../shared/RiskSettingsContext";
import { ListTable } from "../../shared/ListView";
import { Badge, buttonClass, Card, inputClass, PageHeader, td } from "../../shared/ui";

const SCALE = [1, 2, 3, 4, 5];
const STATUS = {
  pending: { label: "Czeka na decyzję zarządu", style: "bg-violet-50 text-violet-800 ring-violet-600/20" },
  approved: { label: "Zatwierdzona", style: "bg-emerald-50 text-emerald-800 ring-emerald-600/20" },
  rejected: { label: "Odrzucona", style: "bg-slate-100 text-slate-600 ring-slate-500/20" },
} as const;

/** Siatka 5×5: kolor = poziom, obramowanie = ponad apetytem. Podgląd skutków progów i apetytu. */
function LevelGrid({ t, appetite }: { t: Thresholds; appetite: number }) {
  return (
    <div>
      <div className="grid w-fit grid-cols-[1.25rem_repeat(5,2.25rem)] gap-0.5 text-xs">
        {[...SCALE].reverse().map((l) => (
          <div key={l} className="contents">
            <div className="flex items-center justify-center text-slate-500">{l}</div>
            {SCALE.map((i) => {
              const score = l * i;
              const above = score > appetite;
              return (
                <div key={i} title={`P=${l}, S=${i}: wynik ${score}${above ? ", ponad apetytem" : ""}`}
                  className={`flex aspect-square items-center justify-center rounded font-semibold text-slate-900 ${LEVEL_STYLE[riskLevel(score, t)].cell} ${above ? "ring-2 ring-inset ring-slate-900" : ""}`}>
                  {score}
                </div>
              );
            })}
          </div>
        ))}
        <div />
        {SCALE.map((i) => <div key={i} className="pt-1 text-center text-slate-500">{i}</div>)}
      </div>
      <p className="mt-1 text-xs text-slate-500">Pionowo prawdopodobieństwo, poziomo skutek. Obramowane: ponad apetytem.</p>
    </div>
  );
}

function Ranges({ s }: { s: Thresholds & { appetite: number } }) {
  const ranges = { low: `1–${s.low_max}`, medium: `${s.low_max + 1}–${s.medium_max}`, high: `${s.medium_max + 1}–${s.high_max}`, critical: `${s.high_max + 1}–25` };
  return (
    <dl className="space-y-1 text-sm">
      {LEVELS.map((lvl) => (
        <div key={lvl} className="flex items-center gap-2">
          <span className={`h-3 w-3 rounded-sm ${LEVEL_STYLE[lvl].cell}`} />
          <dt className="w-20">{LEVEL_LABEL[lvl]}</dt>
          <dd className="tabular-nums">{ranges[lvl]}</dd>
        </div>
      ))}
      <div className="flex gap-2 pt-2 font-medium">
        <dt>Apetyt na ryzyko:</dt><dd className="tabular-nums">wynik do {s.appetite} włącznie</dd>
      </div>
    </dl>
  );
}

/** Decyzja członka zarządu o oczekującym wniosku (`can.approve` / `can.reject` z API). */
function Decision({ proposal, onDone }: { proposal: RiskSettings; onDone: () => void }) {
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const decide = async (kind: "approve" | "reject") => {
    setBusy(true);
    setError(null);
    try {
      await apiPost(`/api/v1/risk-settings/versions/${proposal.id}/${kind}`, { note: note.trim() || null });
      onDone();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-2">
      {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
      <textarea className={`${inputClass} text-sm`} rows={2} maxLength={4000} value={note} onChange={(e) => setNote(e.target.value)}
        placeholder="Uzasadnienie decyzji, np. numer uchwały (wymagane przy odrzuceniu)" />
      <div className="flex gap-2">
        {proposal.can?.approve && <button type="button" disabled={busy} className={buttonClass} onClick={() => decide("approve")}>Zatwierdź nową wersję</button>}
        {proposal.can?.reject && <button type="button" disabled={busy || note.trim().length < 5}
          className="rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          onClick={() => decide("reject")}>Odrzuć</button>}
      </div>
    </div>
  );
}

/** Wniosek Risk Managera z podglądem skutków na siatce 5×5. */
function ProposalForm({ current, onDone }: { current: RiskSettings; onDone: () => void }) {
  const [form, setForm] = useState<SettingsProposal>({
    appetite: current.appetite, low_max: current.low_max, medium_max: current.medium_max, high_max: current.high_max,
    justification: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const setNum = (key: keyof Omit<SettingsProposal, "justification">, v: string) => setForm((f) => ({ ...f, [key]: Number(v) }));
  // Tylko podpowiedź przy wpisywaniu; tę samą regułę sprawdza backend (422).
  const ordered = 1 <= form.low_max && form.low_max < form.medium_max && form.medium_max < form.high_max && form.high_max < 25;

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await apiPost("/api/v1/risk-settings/versions", form);
      onDone();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const field = (key: keyof Omit<SettingsProposal, "justification">, label: string) => (
    <label className="block text-sm">
      <span className="text-slate-600">{label}</span>
      <input type="number" min={1} max={25} className={`mt-1 ${inputClass} w-24`} value={form[key]} onChange={(e) => setNum(key, e.target.value)} />
    </label>
  );

  return (
    <form onSubmit={onSubmit} className="grid gap-6 lg:grid-cols-2">
      <div className="space-y-3">
        {error && <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
        <div className="flex flex-wrap gap-3">
          {field("appetite", "Apetyt (wynik do)")}
          {field("low_max", "Niskie do")}
          {field("medium_max", "Średnie do")}
          {field("high_max", "Wysokie do")}
        </div>
        {!ordered && <p className="text-xs text-amber-700">Progi muszą rosnąć: 1 ≤ niskie &lt; średnie &lt; wysokie &lt; 25.</p>}
        <label className="block text-sm">
          <span className="text-slate-600">Uzasadnienie dla zarządu</span>
          <textarea className={`mt-1 ${inputClass}`} rows={3} required minLength={10} maxLength={4000}
            value={form.justification} onChange={(e) => setForm((f) => ({ ...f, justification: e.target.value }))} />
        </label>
        <button type="submit" disabled={busy || !ordered} className={buttonClass}>{busy ? "Wysyłanie…" : "Złóż wniosek do zarządu"}</button>
      </div>
      {ordered && <LevelGrid t={form} appetite={form.appetite} />}
    </form>
  );
}

/** Apetyt na ryzyko i progi poziomów (ISO 27001 6.1.2 – kryteria akceptacji ryzyka). Wersjonowane. */
export default function RiskSettingsPage() {
  const user = useCurrentUser();
  const versions = useRiskSettingsVersions();
  const { reload: reloadCurrent } = useRiskSettings();
  const [proposing, setProposing] = useState(false);
  const current = versions.data.find((v) => v.current);
  const pending = versions.data.find((v) => v.status === "pending");

  const changed = () => {
    setProposing(false);
    versions.reload();
    reloadCurrent();   // nowe progi od razu w całej aplikacji
  };

  return (
    <>
      <PageHeader title="Apetyt na ryzyko" subtitle="Progi poziomów i najwyższy akceptowalny wynik. Zmianę proponuje Risk Manager, zatwierdza zarząd" />
      {versions.error && <p role="alert" className="mb-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-800">{versions.error}</p>}

      <div className="grid gap-6 lg:grid-cols-3">
        {current && (
          <Card title={`Obowiązuje: wersja ${current.version}`} className="lg:col-span-3">
            <div className="grid gap-6 md:grid-cols-2">
              <div>
                <Ranges s={current} />
                <p className="mt-3 text-xs text-slate-500">
                  Od {current.decided_at ? formatDateTime(current.decided_at) : "—"}
                  {current.decided_by_name && `, zatwierdzone przez: ${current.decided_by_name}`}
                </p>
              </div>
              <LevelGrid t={current} appetite={current.appetite} />
            </div>
          </Card>
        )}

        {pending && current && (
          <Card title="Wniosek o zmianę" className="lg:col-span-3">
            <div className="grid gap-6 md:grid-cols-2">
              <div className="space-y-3">
                <Ranges s={pending} />
                <p className="text-sm text-slate-700">„{pending.justification}”</p>
                <p className="text-xs text-slate-500">{pending.requested_by_name}, {formatDateTime(pending.requested_at)}</p>
                {(pending.can?.approve || pending.can?.reject)
                  ? <Decision proposal={pending} onDone={changed} />
                  : <p className="text-sm text-violet-700">Czeka na decyzję członka zarządu.</p>}
              </div>
              <LevelGrid t={pending} appetite={pending.appetite} />
            </div>
          </Card>
        )}

        {user.abilities?.propose_risk_settings && current && !pending && (
          <Card title="Nowy wniosek" className="lg:col-span-3"
            action={!proposing && <button type="button" className={buttonClass} onClick={() => setProposing(true)}>Zaproponuj zmianę</button>}>
            {proposing
              ? <ProposalForm current={current} onDone={changed} />
              : <p className="text-sm text-slate-500">Zmiana apetytu lub progów wymaga zatwierdzenia przez zarząd i tworzy nową wersję.</p>}
          </Card>
        )}

        <Card title="Historia wersji" className="lg:col-span-3">
          <ListTable items={versions.data} text={(v) => [v.version, v.justification, v.status]} placeholder="Wersja, uzasadnienie lub status"
              head={["Wersja", "Apetyt", "Progi (niskie / średnie / wysokie)", "Status", "Wniosek", "Decyzja"]}
              row={(v) => (
              <tr key={v.id} className="align-top">
                <td className={`${td} tabular-nums`}>{v.version ?? "—"}{v.current && <Badge className="ml-2">obowiązuje</Badge>}</td>
                <td className={`${td} tabular-nums`}>{v.appetite}</td>
                <td className={`${td} tabular-nums`}>{v.low_max} / {v.medium_max} / {v.high_max}</td>
                <td className={td}><Badge className={STATUS[v.status].style}>{STATUS[v.status].label}</Badge></td>
                <td className={`${td} max-w-xs text-xs text-slate-600`}>
                  {v.requested_by_name ?? "system"}, {formatDateTime(v.requested_at)}
                  <span className="block">„{v.justification}”</span>
                </td>
                <td className={`${td} max-w-xs text-xs text-slate-600`}>
                  {v.decided_by_name ?? (v.status === "pending" ? "—" : "system")}{v.decided_at && `, ${formatDateTime(v.decided_at)}`}
                  {v.decision_note && <span className="block">„{v.decision_note}”</span>}
                </td>
              </tr>
            )} />
        </Card>
      </div>
    </>
  );
}
