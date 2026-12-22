import { AlertTriangle } from "lucide-react";
import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from "react";

import { type ApiError, postJson } from "../api";
import {
  type ChoiceRoute,
  type DecisionHistory,
  type DecisionHistoryItem,
  type DecisionIn,
  formatSingaporeTime,
  type MeDecision,
  type ReviewStatus,
  type Route,
  ROUTE_LABELS,
  ROUTES,
  STATUS_LABELS,
} from "../types";
import { Chip } from "./Chip";
import {
  type EvidenceStore,
  PANEL,
  RetryMessage,
  SECONDARY_BUTTON,
  useEvidence,
} from "./RouteAnalysis";
import { Skeleton } from "./Skeleton";

const COMMENT_MIN = 3;
const COMMENT_MAX = 1000;

const UNKNOWN_OUTCOME =
  "The decision may not have been saved. Check the decision history before you save again.";
/** The backend answers these before it stores anything. */
const REJECTED_BEFORE_SAVE = [401, 403, 404, 422];

export const STATUS_TONES = {
  OPEN: "mute",
  ACCEPTED: "ok",
  CHANGED: "warn",
  REJECTED: "err",
} as const satisfies Record<ReviewStatus, string>;

const STATUS_OF: Record<MeDecision, ReviewStatus> = {
  ACCEPTED: "ACCEPTED",
  MODIFIED: "CHANGED",
  REJECTED: "REJECTED",
};

const OPTIONS: [MeDecision, string][] = [
  ["ACCEPTED", "Accept recommendation"],
  ["MODIFIED", "Change route"],
  ["REJECTED", "Reject recommendation"],
];

interface DecisionFormProps {
  partPath: string;
  recommendedRoute: Route;
  evidence: EvidenceStore;
  /** After a stored decision. */
  onSaved: () => void;
  /** Read the history again. */
  onCheckHistory: () => Promise<unknown>;
  /** Read the part again; true when the new recommendation is on the screen. */
  onReload: () => Promise<boolean>;
}

interface DecisionPanelProps extends DecisionFormProps {
  canDecide: boolean;
  history: DecisionHistory | null;
  isHistoryFailed: boolean;
}

/** The decision of the ME on this part, and the earlier decisions. */
export function DecisionPanel({
  canDecide,
  history,
  isHistoryFailed,
  ...form
}: DecisionPanelProps) {
  return (
    // A long history scrolls inside the panel, so that all of it can be reached.
    <div className={`sticky top-4 max-h-[calc(100vh-2rem)] overflow-y-auto ${PANEL}`}>
      <section aria-labelledby="decision-title">
        <h2 id="decision-title" className="mb-2 text-base font-semibold">
          Your decision
        </h2>
        {canDecide ? (
          <DecisionForm {...form} />
        ) : (
          <p>Only Manufacturing Engineers can save a decision.</p>
        )}
      </section>
      <section aria-labelledby="history-title" className="mt-4 border-t border-asm-line pt-4">
        <h2 id="history-title" className="mb-2 text-base font-semibold">
          Decision history
        </h2>
        {isHistoryFailed && (
          <RetryMessage
            message="The decision history could not be loaded. Try again."
            onRetry={() => void form.onCheckHistory()}
          />
        )}
        {history && <History items={history.items} />}
        {!history && !isHistoryFailed && <Skeleton rows={3} />}
      </section>
    </div>
  );
}

/** What the ME picked. It only counts for the recommendation it was picked for. */
interface Choice {
  seenRoute: Route;
  decision: MeDecision | null;
  newRoute: ChoiceRoute | null;
  targetId: string | null;
}

function DecisionForm({
  partPath,
  recommendedRoute,
  evidence,
  onSaved,
  onCheckHistory,
  onReload,
}: DecisionFormProps) {
  const noChoice: Choice = {
    seenRoute: recommendedRoute,
    decision: null,
    newRoute: null,
    targetId: null,
  };
  const [storedChoice, setChoice] = useState(noChoice);
  const choice = storedChoice.seenRoute === recommendedRoute ? storedChoice : noChoice;
  const { decision, newRoute, targetId } = choice;
  const [comment, setComment] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [conflict, setConflict] = useState<string | null>(null);
  const [isReloading, setIsReloading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  // The state is one render behind, and a second click in between would store a second row. The
  // lock opens in an effect, when the emptied form is on the screen.
  const isLocked = useRef(false);
  useEffect(() => {
    isLocked.current = isSaving;
  }, [isSaving]);

  const trimmed = comment.trim();
  const length = [...trimmed].length; // Characters as the backend counts them.
  const hasReason = length >= COMMENT_MIN && length <= COMMENT_MAX;
  const isValid =
    (decision === "ACCEPTED" && length <= COMMENT_MAX) ||
    (decision === "MODIFIED" && newRoute !== null && hasReason) ||
    (decision === "REJECTED" && hasReason);
  const canSave = isValid && !isSaving && conflict === null;
  const newRoutes: ChoiceRoute[] = [
    ...ROUTES.filter((route) => route !== recommendedRoute),
    "SELL_BACK_VENDOR",
  ];
  const resultRoute = decision === "ACCEPTED" ? recommendedRoute : newRoute;

  async function save() {
    if (!canSave || decision === null || isLocked.current) return;
    isLocked.current = true;
    setIsSaving(true);
    setError(null);
    const body: DecisionIn = {
      me_decision: decision,
      final_route: newRoute,
      selected_candidate_pn: targetId,
      comment: trimmed || null,
      seen_recommended_route: choice.seenRoute,
    };
    try {
      await postJson(`${partPath}/decisions`, body);
      setChoice(noChoice);
      setComment("");
      onSaved();
    } catch (reason) {
      const { status, detail } = reason as ApiError;
      if (status === 409) setConflict(detail);
      else if (REJECTED_BEFORE_SAVE.includes(status)) setError(detail);
      else {
        setError(UNKNOWN_OUTCOME);
        // Until the new history is there, the old one would tell that nothing was stored.
        await onCheckHistory();
      }
    }
    setIsSaving(false);
  }

  async function reload() {
    setIsReloading(true);
    if (await onReload()) {
      setChoice(noChoice);
      setConflict(null);
    }
    setIsReloading(false);
  }

  function handleKeyDown(event: KeyboardEvent) {
    // A key that is held down repeats, and would save again after an error.
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey) && !event.repeat) void save();
  }

  return (
    <div className="space-y-3">
      {conflict !== null && (
        <Banner tone="chip-warn">
          <p className="mb-2">{conflict}</p>
          <button
            type="button"
            className={SECONDARY_BUTTON}
            disabled={isReloading}
            onClick={() => void reload()}
          >
            Reload part
          </button>
        </Banner>
      )}

      <fieldset disabled={isSaving || conflict !== null} className="min-w-0">
        <legend className="sr-only">Your decision</legend>
        {OPTIONS.map(([value, label]) => (
          <div key={value}>
            <label className="flex h-11 cursor-pointer items-center gap-2">
              <input
                type="radio"
                name="decision"
                className="h-4 w-4 accent-asm-blue"
                checked={decision === value}
                onChange={() => setChoice({ ...noChoice, decision: value })}
              />
              {label}
            </label>
            {decision === value && (
              <div className="space-y-2 pl-6">
                {value === "MODIFIED" && (
                  <Select
                    label="New route"
                    emptyLabel="Pick a route"
                    options={newRoutes.map((route) => [route, ROUTE_LABELS[route]])}
                    value={newRoute}
                    onChange={(route) =>
                      setChoice({
                        ...choice,
                        newRoute: route as ChoiceRoute | null,
                        targetId: null,
                      })
                    }
                  />
                )}
                {resultRoute === "REWORK" && (
                  <TargetSelect
                    evidence={evidence}
                    value={targetId}
                    onChange={(id) => setChoice({ ...choice, targetId: id })}
                  />
                )}
              </div>
            )}
          </div>
        ))}
      </fieldset>

      <div>
        <label htmlFor="decision-comment" className="mb-1 block text-xs font-medium">
          Comment
        </label>
        <textarea
          id="decision-comment"
          rows={4}
          className="block w-full rounded-lg border border-asm-muted bg-white px-3 py-2"
          aria-describedby="decision-help"
          maxLength={COMMENT_MAX}
          readOnly={isSaving}
          value={comment}
          onChange={(event) => setComment(event.target.value)}
          onKeyDown={handleKeyDown}
        />
        <div className="mt-2 flex justify-between gap-2 text-xs">
          <span id="decision-help">Required for change and reject.</span>
          <span className="whitespace-nowrap">
            {comment.length} / {COMMENT_MAX}
          </span>
        </div>
      </div>

      {error !== null && <Banner tone="chip-err">{error}</Banner>}

      <div className="flex items-center gap-3">
        <button
          type="button"
          className="h-11 rounded-lg bg-asm-blue px-4 font-medium text-white hover:bg-asm-navy disabled:cursor-not-allowed disabled:bg-asm-mist disabled:text-asm-muted"
          disabled={!canSave}
          onClick={() => void save()}
        >
          Save decision
        </button>
        {isSaving && <span>Saving…</span>}
      </div>
    </div>
  );
}

function Banner({ tone, children }: { tone: "chip-warn" | "chip-err"; children: ReactNode }) {
  return (
    <div role="alert" className={`flex gap-2 rounded-lg border p-3 ${tone}`}>
      <AlertTriangle size={16} aria-hidden="true" className="mt-0.5 shrink-0" />
      <div className="min-w-0 break-words">{children}</div>
    </div>
  );
}

interface SelectProps {
  label: string;
  /** The first option: nothing is picked. */
  emptyLabel: string;
  options: [value: string, label: string][];
  value: string | null;
  onChange: (value: string | null) => void;
}

function Select({ label, emptyLabel, options, value, onChange }: SelectProps) {
  return (
    <label className="block">
      <span className="mb-1 block text-xs font-medium">{label}</span>
      <select
        className="h-11 w-full rounded-lg border border-asm-muted bg-white px-3"
        value={value ?? ""}
        onChange={(event) => onChange(event.target.value || null)}
      >
        <option value="">{emptyLabel}</option>
        {options.map(([option, text]) => (
          <option key={option} value={option}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

interface TargetSelectProps {
  evidence: EvidenceStore;
  value: string | null;
  onChange: (targetId: string | null) => void;
}

/** The optional rework target. Its list is the answer that the Rework tab shows. */
function TargetSelect({ evidence, value, onChange }: TargetSelectProps) {
  const { data, isFailed, retry } = useEvidence(evidence, "REWORK");
  const targets = data?.targets.filter((target) => target.has_demand) ?? [];
  return (
    <>
      <Select
        label="Rework target"
        emptyLabel="No target picked"
        options={targets.map(({ target_id: id, target_desc: description }) => [
          id,
          description ? `${id} ${description}` : id,
        ])}
        value={value}
        onChange={onChange}
      />
      {isFailed && (
        <RetryMessage message="The rework targets could not be loaded." onRetry={retry} />
      )}
    </>
  );
}

function History({ items }: { items: DecisionHistoryItem[] }) {
  if (items.length === 0) return <p>No decision saved for this part yet.</p>;
  return (
    <ul>
      {items.map((item) => (
        <HistoryEntry key={item.decision_id} item={item} />
      ))}
    </ul>
  );
}

function HistoryEntry({ item }: { item: DecisionHistoryItem }) {
  const status = STATUS_OF[item.me_decision];
  const recommended = ROUTE_LABELS[item.recommended_route];
  return (
    <li className="space-y-1 border-b border-asm-line py-3 first:pt-0 last:border-b-0 last:pb-0">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-medium">{formatSingaporeTime(item.decided_at)}</span>
        <Chip tone={STATUS_TONES[status]}>{STATUS_LABELS[status]}</Chip>
      </div>
      <p className="break-words">{item.decided_by}</p>
      {item.final_route === null ? (
        <p>
          {recommended}: <span>Rejected, no replacement route</span>
        </p>
      ) : (
        <p>{`${recommended} → ${ROUTE_LABELS[item.final_route]}`}</p>
      )}
      {item.selected_candidate_pn !== null && (
        <p className="break-words">{`Rework target: ${item.selected_candidate_pn}`}</p>
      )}
      {item.comment !== null && <p className="whitespace-pre-wrap break-words">{item.comment}</p>}
    </li>
  );
}
