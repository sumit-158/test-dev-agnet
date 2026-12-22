import { CheckCircle2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { type ApiError, getJson } from "../api";
import { AccessDenied } from "../components/AccessDenied";
import { Chip } from "../components/Chip";
import { DecisionPanel, STATUS_TONES } from "../components/DecisionPanel";
import { OutcomeCards } from "../components/OutcomeCards";
import {
  Fact,
  PANEL,
  RetryMessage,
  RouteAnalysis,
  useEvidenceStore,
} from "../components/RouteAnalysis";
import { Skeleton } from "../components/Skeleton";
import {
  type DecisionHistory,
  formatDate,
  formatDays,
  formatDecimals,
  formatEur,
  formatLastConsumption,
  formatQty,
  type Me,
  NOT_AVAILABLE,
  type PartFacts,
  type PartResponse,
  type Recommendation,
  type Route,
  ROUTE_LABELS,
  STATUS_LABELS,
} from "../types";

const TOAST_MS = 6000;

const LINK = "inline-flex h-11 items-center font-medium text-asm-blue hover:underline";

const PROCUREMENT_TYPES: Record<string, string> = { F: "F, bought in", E: "E, made in-house" };

/** SCR-02: one part, the money of each route, the data behind it, and the decision. */
export function PartReviewPage({ me }: { me: Me }) {
  const { plant = "", material = "" } = useParams();
  // Some part numbers contain a slash.
  const partPath = `/api/parts/${encodeURIComponent(plant)}/${encodeURIComponent(material)}`;
  // The key gives every part its own state: nothing of the last part can show here.
  return <PartReview key={partPath} partPath={partPath} me={me} />;
}

interface Resource<T> {
  /** The last good answer; it stays when a later read fails. */
  data: T | null;
  error: ApiError | null;
  /** True when this read put its answer into `data`. */
  read: () => Promise<boolean>;
}

/** Read `path` now, and again on every call of `read`. */
function useResource<T>(path: string): Resource<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const lastRequest = useRef(0);

  async function read(): Promise<boolean> {
    lastRequest.current += 1;
    const request = lastRequest.current;
    setError(null);
    try {
      const answer = await getJson<T>(path);
      // An answer that a newer request has overtaken is dropped.
      if (request !== lastRequest.current) return false;
      setData(answer);
      return true;
    } catch (reason) {
      if (request === lastRequest.current) setError(reason as ApiError);
      return false;
    }
  }

  useEffect(() => void read(), [path]);
  return { data, error, read };
}

function PartReview({ partPath, me }: { partPath: string; me: Me }) {
  const part = useResource<PartResponse>(partPath);
  const history = useResource<DecisionHistory>(`${partPath}/decisions`);
  const evidence = useEvidenceStore(partPath);
  const [pickedRoute, setPickedRoute] = useState<Route | null>(null);
  const [savedCount, setSavedCount] = useState(0);

  if (part.data === null) {
    if (part.error === null) return <Skeleton rows={8} />;
    return <LoadError error={part.error} onRetry={() => void part.read()} />;
  }

  const { facts, recommendation, outcomes, checks, sources } = part.data;
  const activeRoute = pickedRoute ?? recommendation.route;

  function handleSaved() {
    setSavedCount(savedCount + 1);
    void part.read();
    void history.read();
  }

  async function reload(): Promise<boolean> {
    void history.read();
    const isRead = await part.read();
    if (isRead) {
      evidence.clear();
      // The review starts again, at the tab of the recommended route.
      setPickedRoute(null);
    }
    return isRead;
  }

  return (
    <div className="space-y-4">
      {part.error && (
        <RetryMessage
          message="The part could not be read again. You see the earlier data."
          onRetry={() => void part.read()}
        />
      )}
      <PageHeader facts={facts} recommendation={recommendation} />
      <div className="grid grid-cols-[minmax(0,2fr)_minmax(0,1fr)] items-start gap-6">
        <div className="space-y-4">
          <RecommendationCard recommendation={recommendation} />
          <OutcomeCards outcomes={outcomes} activeRoute={activeRoute} onSelect={setPickedRoute} />
          <KeyFacts facts={facts} sources={sources} />
          <RouteAnalysis
            checks={checks}
            evidence={evidence}
            activeRoute={activeRoute}
            onSelect={setPickedRoute}
          />
        </div>
        <DecisionPanel
          canDecide={me.can_decide}
          history={history.data}
          isHistoryFailed={history.error !== null}
          partPath={partPath}
          recommendedRoute={recommendation.route}
          evidence={evidence}
          onSaved={handleSaved}
          onCheckHistory={history.read}
          onReload={reload}
        />
      </div>
      <Toast count={savedCount} />
    </div>
  );
}

function LoadError({ error, onRetry }: { error: ApiError; onRetry: () => void }) {
  if (error.status === 401 || error.status === 403) return <AccessDenied message={error.detail} />;
  if (error.status === 404) {
    return (
      <>
        <h1 className="mb-2 text-2xl font-semibold">This part is not in the PoC scope.</h1>
        <Link to="/" className={LINK}>
          Back to worklist
        </Link>
      </>
    );
  }
  return <RetryMessage message="The part could not be loaded. Try again." onRetry={onRetry} />;
}

interface PageHeaderProps {
  facts: PartFacts;
  recommendation: Recommendation;
}

function PageHeader({ facts, recommendation }: PageHeaderProps) {
  const { review_status: status } = recommendation;
  return (
    <div>
      <nav aria-label="Breadcrumb" className="-mt-3 flex items-center gap-2">
        <Link to="/" className={LINK}>
          Worklist
        </Link>
        <span aria-hidden="true">/</span>
        <span>{`${facts.plant} ${facts.material}`}</span>
      </nav>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <h1 className="min-w-0 break-words text-2xl font-semibold">
          <span className="font-mono font-normal">{facts.material}</span> {facts.material_desc}
        </h1>
        <Chip tone={STATUS_TONES[status]}>{STATUS_LABELS[status]}</Chip>
        {facts.has_data_gap && <Chip tone="warn">Demand data missing</Chip>}
      </div>
    </div>
  );
}

function RecommendationCard({ recommendation }: { recommendation: Recommendation }) {
  const { route, rule_id: ruleId, reason, bu_agrees: buAgrees } = recommendation;
  return (
    <section
      aria-labelledby="recommendation-title"
      className={`space-y-2 border-l-4 border-l-asm-blue ${PANEL}`}
    >
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <h2 id="recommendation-title" className="text-lg font-semibold">
          {`Recommendation: ${ROUTE_LABELS[route]}`}
        </h2>
        <span>{`Rule ${ruleId}`}</span>
        {recommendation.recommendation_changed_since_review && (
          <Chip tone="warn">Recommendation changed since the review</Chip>
        )}
      </div>
      <p className="break-words">{reason}</p>
      <div>
        <p className="flex flex-wrap items-center gap-2">
          <span>{`BU label: ${recommendation.bu_disposition ?? NOT_AVAILABLE}`}</span>
          {buAgrees === null && <Chip tone="mute">Not decided</Chip>}
          {buAgrees === true && <Chip tone="ok">Agrees</Chip>}
          {buAgrees === false && <Chip tone="warn">Differs</Chip>}
        </p>
        <p className="text-xs">Comparison only. The BU label is not used by the rules.</p>
      </div>
    </section>
  );
}

function formatLocalPrice({ standard_price_local: price, currency }: PartFacts): string {
  if (price === null) return NOT_AVAILABLE;
  return `${formatDecimals(price, 2)} ${currency ?? "(currency not stated)"}`;
}

interface KeyFactsProps {
  facts: PartFacts;
  sources: PartResponse["sources"];
}

function KeyFacts({ facts, sources }: KeyFactsProps) {
  const type = facts.procurement_type;
  return (
    <section aria-labelledby="facts-title" className={PANEL}>
      <h2 id="facts-title" className="mb-2 text-base font-semibold">
        Key facts
      </h2>
      <dl className="grid grid-cols-3 gap-x-4 gap-y-3">
        <Fact label="Stock">{formatQty(facts.stock_qty)}</Fact>
        <Fact label="Excess value">{formatEur(facts.excess_value_eur)}</Fact>
        <div>
          <dt className="text-xs text-asm-muted">Standard price</dt>
          <dd>{formatLocalPrice(facts)}</dd>
          <dd>{formatEur(facts.standard_price_eur)}</dd>
        </div>
        <Fact label="Procurement type">
          {type === null ? NOT_AVAILABLE : (PROCUREMENT_TYPES[type] ?? type)}
        </Fact>
        <Fact label="Demand, this plant (18 months)">{formatQty(facts.demand_18m_plant)}</Fact>
        <Fact label="Demand, all plants (18 months)">{formatQty(facts.demand_18m_global)}</Fact>
        <Fact label="Last consumption">{formatLastConsumption(facts.last_consumption_month)}</Fact>
        <Fact label="Cross-plant status">{facts.x_plant_material_status ?? NOT_AVAILABLE}</Fact>
        <Fact label="End-of-life">{facts.is_eol ? "Yes" : "No"}</Fact>
        <Fact label="KPU">{facts.kpu_description ?? NOT_AVAILABLE}</Fact>
        <Fact label="Supplier">{facts.vendor_desc ?? NOT_AVAILABLE}</Fact>
        <Fact label="Lead time">{formatDays(facts.lead_time_days)}</Fact>
      </dl>
      <details className="-mb-3 mt-1">
        <summary className="w-fit cursor-pointer py-3 font-medium leading-5 text-asm-blue">
          Data dates
        </summary>
        <dl className="grid w-fit grid-cols-[auto_auto] gap-x-6 gap-y-1 pb-3">
          {sources.map(({ name, date }) => (
            <div key={name} className="contents">
              <dt>{name}</dt>
              <dd>{formatDate(date)}</dd>
            </div>
          ))}
        </dl>
      </details>
    </section>
  );
}

/** Tells for some seconds that a decision was saved; every new save shows it again. */
function Toast({ count }: { count: number }) {
  const [hiddenCount, setHiddenCount] = useState(0);
  useEffect(() => {
    const timer = setTimeout(() => setHiddenCount(count), TOAST_MS);
    return () => clearTimeout(timer);
  }, [count]);

  return (
    // The region is always there: a screen reader only reads what changes inside it.
    <div role="status" className="fixed bottom-6 left-1/2 z-20 -translate-x-1/2">
      {count > hiddenCount && (
        <p className="chip-ok flex items-center gap-2 rounded-lg border px-4 py-3 font-medium shadow-lg">
          <CheckCircle2 size={16} aria-hidden="true" />
          Decision saved
        </p>
      )}
    </div>
  );
}
