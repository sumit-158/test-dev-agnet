import { type KeyboardEvent, type MouseEvent, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { type ApiError, getJson } from "../api";
import { AccessDenied } from "../components/AccessDenied";
import { Chip } from "../components/Chip";
import { STATUS_TONES } from "../components/DecisionPanel";
import { PANEL, RetryMessage, SECONDARY_BUTTON } from "../components/RouteAnalysis";
import { Skeleton } from "../components/Skeleton";
import {
  type DifferenceItem,
  type DifferenceKind,
  formatEur,
  formatQty,
  NOT_AVAILABLE,
  type Progress,
  ROUTE_LABELS,
  STATUS_LABELS,
} from "../types";

const LIMIT_STEP = 50;
const LIMIT_MAX = 200;

const KIND_LABELS: Record<DifferenceKind, string> = {
  RECOMMENDATION_DIFFERS_FROM_BU: "Recommendation differs from BU",
  ME_CHANGED_OR_REJECTED: "ME changed or rejected",
  ME_DIFFERS_FROM_BU: "ME differs from BU",
};

// The description has no width: it takes the space that the other columns leave.
const COLUMNS = [
  { label: "Part", className: "w-36 text-left" },
  { label: "Description", className: "text-left" },
  { label: "Excess value (EUR)", className: "w-24 text-right" },
  { label: "Recommended", className: "w-[11.75rem] text-left" },
  { label: "BU label", className: "w-56 text-left" },
  { label: "ME decision", className: "w-40 text-left min-[1400px]:w-48" },
  { label: "Difference", className: "w-60 text-left" },
];

const CELL = "border-b border-asm-line px-2 py-2 first:pl-4 [tr:last-child>&]:border-b-0";

/** Length of a bar in percent of its maximum; a small value still gets a visible bar. */
function barWidth(value: number, max: number): string {
  return `${value > 0 ? Math.max(2, (value / max) * 100) : 0}%`;
}

/** SCR-03: how far the review is, and where the rules, the ME and the BU label differ. */
export function ProgressPage() {
  // A new object for every request, so that the same limit can be asked for again.
  const [request, setRequest] = useState({ limit: LIMIT_STEP });
  // The last good answer; it stays while a later request runs or when that one fails.
  const [shown, setShown] = useState<{ request: typeof request; progress: Progress } | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    let isCurrent = true;
    getJson<Progress>(`/api/progress?limit=${request.limit}`).then(
      (progress) => {
        if (isCurrent) setShown({ request, progress });
      },
      (reason: ApiError) => {
        if (isCurrent) setError(reason);
      },
    );
    return () => {
      isCurrent = false;
    };
  }, [request]);

  function load(limit: number) {
    setError(null);
    setRequest({ limit });
  }

  if (error?.status === 401 || error?.status === 403) {
    return <AccessDenied message={error.detail} />;
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Review progress</h1>
      {shown === null && error === null && <Skeleton rows={8} />}
      {shown === null && error !== null && <LoadError onRetry={() => load(LIMIT_STEP)} />}
      {shown !== null && (
        <>
          <ReviewCounts progress={shown.progress} />
          <div className="grid grid-cols-3 gap-3">
            <Agreement agreement={shown.progress.agreement} />
            <RouteChart routes={shown.progress.excess_by_route} />
          </div>
          <Differences
            progress={shown.progress}
            limit={shown.request.limit}
            isLoading={error === null && shown.request !== request}
            isFailed={error !== null}
            onLoad={load}
          />
        </>
      )}
    </div>
  );
}

function LoadError({ onRetry }: { onRetry: () => void }) {
  return <RetryMessage message="The progress could not be loaded. Try again." onRetry={onRetry} />;
}

function ReviewCounts({ progress }: { progress: Progress }) {
  const { reviewed, parts_total: partsTotal } = progress;
  const counts = [
    ["Open", progress.open],
    ["Accepted", progress.accepted],
    ["Changed", progress.changed],
    ["Rejected", progress.rejected],
  ] as const;
  const reviewedText = `${formatQty(reviewed)} of ${formatQty(partsTotal)} parts`;
  return (
    <dl className="grid grid-cols-6 gap-3">
      <div className={`col-span-2 ${PANEL}`}>
        <dt id="reviewed-label" className="text-xs">
          Reviewed
        </dt>
        <dd>
          <p className="text-lg font-semibold">{reviewedText}</p>
          <div
            role="progressbar"
            aria-labelledby="reviewed-label"
            aria-valuenow={reviewed}
            aria-valuemin={0}
            aria-valuemax={partsTotal}
            aria-valuetext={reviewedText}
            className="mt-1 h-2 overflow-hidden rounded-full bg-asm-line"
          >
            <div
              className="h-full bg-gradient-to-r from-asm-blue to-asm-cyan"
              style={{ width: barWidth(reviewed, partsTotal) }}
            />
          </div>
        </dd>
      </div>
      {counts.map(([label, count]) => (
        <div key={label} className={PANEL}>
          <dt className="text-xs">{label}</dt>
          <dd className="text-lg font-semibold">{formatQty(count)}</dd>
        </div>
      ))}
    </dl>
  );
}

function Agreement({ agreement }: { agreement: Progress["agreement"] }) {
  const { parts_agree: agree, parts_with_bu_label: labelled, share } = agreement;
  return (
    <section aria-labelledby="agreement-title" className={PANEL}>
      <h2 id="agreement-title" className="mb-2 text-base font-semibold">
        Agreement with the BU label
      </h2>
      <p className="mb-1 text-lg font-semibold">
        {share === null
          ? "No decided BU label"
          : `${formatQty(agree)} of ${formatQty(labelled)} parts (${(share * 100).toFixed(1)}%)`}
      </p>
      <p>Recommendation compared with the BU label, parts with a decided label only.</p>
    </section>
  );
}

function RouteChart({ routes }: { routes: Progress["excess_by_route"] }) {
  const maxExcess = Math.max(...routes.map((entry) => entry.excess_eur));
  return (
    <section aria-labelledby="chart-title" className={`col-span-2 ${PANEL}`}>
      <h2 id="chart-title" className="mb-2 text-base font-semibold">
        Excess value by recommended route
      </h2>
      <ul>
        {routes.map(({ route, excess_eur: excess, reviewed_parts: reviewed }) => (
          <li key={route} className="flex h-8 items-center">
            <span className="w-44 shrink-0">{ROUTE_LABELS[route]} </span>
            {/* The space on the right is for the text at the end of the longest bar. */}
            <span className="block grow pr-56">
              <span
                className="relative block h-4 rounded-r bg-asm-blue"
                style={{ width: barWidth(excess, maxExcess) }}
              >
                <span className="absolute left-full whitespace-nowrap pl-2 leading-4">
                  <span>{formatEur(excess)}</span>, <span>{formatQty(reviewed)} reviewed</span>
                </span>
              </span>
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

interface DifferencesProps {
  progress: Progress;
  /** The limit that `progress` was read with. */
  limit: number;
  isLoading: boolean;
  isFailed: boolean;
  onLoad: (limit: number) => void;
}

/** The parts that differ, and the button that asks for more of them. */
function Differences({ progress, limit, isLoading, isFailed, onLoad }: DifferencesProps) {
  const { differences, differences_total: total } = progress;
  const countLine = useRef<HTMLParagraphElement>(null);
  const moreButton = useRef<HTMLButtonElement>(null);

  function loadMore() {
    // A button that gets disabled or goes away loses the focus, so the line next to it takes it.
    countLine.current?.focus({ preventScroll: true });
    onLoad(limit + LIMIT_STEP);
  }

  useEffect(() => {
    // The new rows push the button down; the page must not follow it.
    if (!isLoading && document.activeElement === countLine.current) {
      moreButton.current?.focus({ preventScroll: true });
    }
  }, [isLoading]);

  return (
    <section aria-labelledby="differences-title">
      <h2 id="differences-title" className="mb-2 text-base font-semibold">
        Parts that differ
      </h2>
      {differences.length === 0 ? (
        <p>No part differs yet.</p>
      ) : (
        <div className="space-y-3">
          <DifferencesTable items={differences} />
          <div className="flex items-center justify-end gap-2">
            <p ref={countLine} tabIndex={-1} aria-live="polite" className="px-2">
              {`Showing ${formatQty(differences.length)} of ${formatQty(total)}`}
            </p>
            {differences.length < total && (
              <button
                ref={moreButton}
                type="button"
                className={SECONDARY_BUTTON}
                disabled={isLoading || limit >= LIMIT_MAX}
                onClick={loadMore}
              >
                Show 50 more
              </button>
            )}
          </div>
          {isFailed && <LoadError onRetry={loadMore} />}
        </div>
      )}
    </section>
  );
}

function DifferencesTable({ items }: { items: DifferenceItem[] }) {
  return (
    <table className="w-full table-fixed border-separate border-spacing-0 rounded-xl border border-asm-line bg-white">
      <thead>
        <tr>
          {COLUMNS.map(({ label, className }) => (
            <th
              key={label}
              scope="col"
              className={`sticky top-0 z-10 h-11 border-b border-asm-line bg-asm-paper px-2 text-xs font-semibold first:rounded-tl-xl first:pl-4 last:rounded-tr-xl ${className}`}
            >
              {label}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <DifferenceRow key={`${item.plant}|${item.material}`} item={item} />
        ))}
      </tbody>
    </table>
  );
}

function DifferenceRow({ item }: { item: DifferenceItem }) {
  const navigate = useNavigate();
  // Both parts are encoded: some part numbers contain a slash.
  const path = `/parts/${encodeURIComponent(item.plant)}/${encodeURIComponent(item.material)}`;
  const buLabel = item.bu_disposition ?? NOT_AVAILABLE;

  function handleClick(event: MouseEvent<HTMLTableRowElement>) {
    // The link opens the part itself, also in a new tab or window.
    if ((event.target as Element).closest("a")) return;
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    if (window.getSelection()?.isCollapsed === false) return;
    navigate(path);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTableRowElement>) {
    // Enter on the link inside the row arrives here too, and is not for the row.
    if (event.key === "Enter" && event.target === event.currentTarget) navigate(path);
  }

  return (
    <tr
      tabIndex={0}
      // The margin keeps a focused row out from under the sticky header.
      className="h-11 cursor-pointer scroll-mt-14 hover:bg-asm-mist focus-visible:-outline-offset-[3px]"
      onClick={handleClick}
      onKeyDown={handleKeyDown}
    >
      <td className={`${CELL} break-words font-mono`} title={`Plant ${item.plant}`}>
        <Link to={path} className="text-asm-blue hover:underline">
          {item.material}
        </Link>
      </td>
      <td className={`${CELL} truncate`} title={item.material_desc ?? undefined}>
        {item.material_desc ?? "–"}
      </td>
      <td className={`${CELL} text-right`}>{formatQty(Math.round(item.excess_value_eur))}</td>
      <td className={CELL}>
        <Chip tone="mute">{ROUTE_LABELS[item.recommended_route]}</Chip>
      </td>
      <td className={`${CELL} truncate`} title={buLabel}>
        {buLabel}
      </td>
      <td className={CELL}>
        <Chip tone={STATUS_TONES[item.review_status]}>{STATUS_LABELS[item.review_status]}</Chip>
        {item.final_route && (
          <>
            {" "}
            {/* One block, so that a line break comes before the arrow and not after it. */}
            <span className="inline-block">→ {ROUTE_LABELS[item.final_route]}</span>
          </>
        )}
      </td>
      <td className={CELL}>
        <div className="flex flex-col items-start gap-1">
          {item.kinds.map((kind) => (
            <Chip key={kind} tone="warn">
              {KIND_LABELS[kind]}
            </Chip>
          ))}
        </div>
      </td>
    </tr>
  );
}
