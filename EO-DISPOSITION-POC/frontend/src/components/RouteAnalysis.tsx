import { AlertTriangle } from "lucide-react";
import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from "react";

import { getJson } from "../api";
import {
  type Check,
  type ComponentRow,
  type EvidenceByRoute,
  formatDate,
  formatDays,
  formatDecimals,
  formatEur,
  formatLastConsumption,
  formatMonth,
  formatQty,
  formatShare,
  type KeepEvidence,
  NOT_AVAILABLE,
  type ReworkEvidence,
  type Route,
  ROUTE_LABELS,
  ROUTES,
  type ScrapEvidence,
  type SellBackEvidence,
  type TargetRow,
} from "../types";
import { Chip } from "./Chip";
import { Skeleton } from "./Skeleton";

const COMPONENT_PREVIEW = 10;
const NO_VALUE = "–";

export const PANEL = "rounded-xl border border-asm-line bg-white p-4";
export const SECONDARY_BUTTON =
  "h-11 whitespace-nowrap rounded-lg border border-asm-blue bg-white px-4 font-medium text-asm-blue hover:bg-asm-mist disabled:cursor-not-allowed disabled:border-asm-muted disabled:text-asm-muted disabled:hover:bg-white";

interface RetryMessageProps {
  message: string;
  onRetry: () => void;
}

/** What could not be loaded, and the button that tries it again. */
export function RetryMessage({ message, onRetry }: RetryMessageProps) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-x-4 gap-y-2">
      <p className="flex items-start gap-2">
        <AlertTriangle size={16} aria-hidden="true" className="mt-0.5 shrink-0 text-asm-warn" />
        {message}
      </p>
      <button type="button" className={SECONDARY_BUTTON} onClick={onRetry}>
        Try again
      </button>
    </div>
  );
}

type EvidenceAnswer = { step: "loading" } | { step: "ready"; data: unknown } | { step: "failed" };

export interface EvidenceStore {
  /** The answers by `route|options`. */
  answers: ReadonlyMap<string, EvidenceAnswer>;
  /** Read an answer, unless it is there or on its way. A failed one is read again. */
  load: (key: string) => void;
  clear: () => void;
}

/** The evidence of one part. The tabs and the decision form share it, so each is read once. */
export function useEvidenceStore(partPath: string): EvidenceStore {
  const [answers, setAnswers] = useState<EvidenceStore["answers"]>(new Map());
  // The state of the last render is too old for two calls in one event.
  const latest = useRef(answers);

  function replace(next: EvidenceStore["answers"]) {
    latest.current = next;
    setAnswers(next);
  }

  function load(key: string) {
    const known = latest.current.get(key);
    if (known && known.step !== "failed") return;
    const started: EvidenceAnswer = { step: "loading" };
    const store = (answer: EvidenceAnswer) => replace(new Map(latest.current).set(key, answer));
    const finish = (answer: EvidenceAnswer) => {
      // After a `clear` the answer belongs to a request that nobody waits for.
      if (latest.current.get(key) === started) store(answer);
    };
    store(started);
    const [route, options] = key.split("|");
    getJson(`${partPath}/evidence/${route}${options && `?${options}`}`).then(
      (data) => finish({ step: "ready", data }),
      () => finish({ step: "failed" }),
    );
  }

  return { answers, load, clear: () => replace(new Map()) };
}

/** One answer of the store, which is read when it is not there. */
export function useEvidence<R extends Route>(store: EvidenceStore, route: R, options = "") {
  const key = `${route}|${options}`;
  const answer = store.answers.get(key);
  const isMissing = answer === undefined;
  useEffect(() => store.load(key), [key, isMissing]);
  return {
    data: answer?.step === "ready" ? (answer.data as EvidenceByRoute[R]) : null,
    isFailed: answer?.step === "failed",
    retry: () => store.load(key),
  };
}

interface EvidenceProps<R extends Route> {
  store: EvidenceStore;
  route: R;
  options?: string;
  children: (data: EvidenceByRoute[R]) => ReactNode;
}

/** Shows one answer of the store, or that it is loading or failed. */
function Evidence<R extends Route>({ store, route, options, children }: EvidenceProps<R>) {
  const { data, isFailed, retry } = useEvidence(store, route, options);
  if (isFailed) {
    return <RetryMessage message="This analysis could not be loaded. Try again." onRetry={retry} />;
  }
  return data ? children(data) : <Skeleton rows={6} />;
}

interface RouteAnalysisProps {
  checks: Check[];
  evidence: EvidenceStore;
  activeRoute: Route;
  onSelect: (route: Route) => void;
}

const tabId = (route: Route) => `tab-${route}`;
const PANEL_ID = "route-analysis-panel";

/** One tab per route: its checks, and the data behind it. */
export function RouteAnalysis({ checks, evidence, activeRoute, onSelect }: RouteAnalysisProps) {
  function handleKeyDown(event: KeyboardEvent) {
    const index = ROUTES.indexOf(activeRoute);
    const last = ROUTES.length - 1;
    const targets: Record<string, number> = {
      ArrowLeft: index === 0 ? last : index - 1,
      ArrowRight: index === last ? 0 : index + 1,
      Home: 0,
      End: last,
    };
    if (!(event.key in targets)) return;
    event.preventDefault();
    const route = ROUTES[targets[event.key]];
    onSelect(route);
    document.getElementById(tabId(route))?.focus();
  }

  return (
    <section aria-labelledby="analysis-title" className={PANEL}>
      <h2 id="analysis-title" className="mb-1 text-base font-semibold">
        Route analysis
      </h2>
      <div
        role="tablist"
        aria-labelledby="analysis-title"
        className="mb-3 flex gap-2 border-b border-asm-line"
        onKeyDown={handleKeyDown}
      >
        {ROUTES.map((route) => (
          <button
            key={route}
            id={tabId(route)}
            type="button"
            role="tab"
            aria-selected={route === activeRoute}
            aria-controls={PANEL_ID}
            tabIndex={route === activeRoute ? 0 : -1}
            className="h-11 whitespace-nowrap border-y-[3px] border-transparent px-3 font-medium hover:border-b-asm-line aria-selected:border-b-asm-blue aria-selected:text-asm-blue"
            onClick={() => onSelect(route)}
          >
            {ROUTE_LABELS[route]}
          </button>
        ))}
      </div>
      <div
        id={PANEL_ID}
        role="tabpanel"
        aria-labelledby={tabId(activeRoute)}
        tabIndex={0}
        className="space-y-4"
      >
        <CheckList checks={checks.filter((check) => check.route === activeRoute)} />
        {activeRoute === "REWORK" && <Rework store={evidence} />}
        {activeRoute === "SELL_BACK_CM" && (
          <Evidence store={evidence} route="SELL_BACK_CM">
            {(data) => <SellBack evidence={data} />}
          </Evidence>
        )}
        {activeRoute === "KEEP_FUTURE_DEMAND" && <Keep store={evidence} />}
        {activeRoute === "SCRAP" && (
          <Evidence store={evidence} route="SCRAP">
            {(data) => <Scrap evidence={data} />}
          </Evidence>
        )}
      </div>
    </section>
  );
}

const CHECK_RESULTS = {
  PASS: { tone: "ok", word: "Passed" },
  FAIL: { tone: "err", word: "Failed" },
  NOT_REACHED: { tone: "mute", word: "Not reached" },
} as const satisfies Record<Check["result"], unknown>;

function CheckList({ checks }: { checks: Check[] }) {
  return (
    <ul aria-label="Checks">
      {checks.map(({ check_no: checkNo, check_name: name, result, detail }) => (
        <li key={checkNo} className="flex gap-3 border-b border-asm-line py-2">
          <span className="w-28 shrink-0">
            <Chip tone={CHECK_RESULTS[result].tone}>{CHECK_RESULTS[result].word}</Chip>
          </span>
          <div className="min-w-0 break-words">
            <p className="font-medium">{name}</p>
            {detail && <p>{detail}</p>}
          </div>
        </li>
      ))}
    </ul>
  );
}

function Rework({ store }: { store: EvidenceStore }) {
  const [allComponents, setAllComponents] = useState(false);
  const [allTargets, setAllTargets] = useState(false);

  // The default answer holds the totals. Each table has its own option, so the other one stays
  // on the screen while an option loads.
  return (
    <Evidence store={store} route="REWORK">
      {(totals) =>
        totals.components_total === 0 ? (
          <p>No components found for this part.</p>
        ) : (
          <>
            <div className="space-y-2">
              <h3 className="font-semibold">Direct components (BOM level 1)</h3>
              <Evidence
                store={store}
                route="REWORK"
                options={allComponents ? "all_components=true" : ""}
              >
                {(data) => <ComponentTable evidence={data} isScrolled={allComponents} />}
              </Evidence>
              {totals.share_above_100 && (
                <p>Above 100%: the part price is lower than its components.</p>
              )}
              {totals.components_total > COMPONENT_PREVIEW && (
                <button
                  type="button"
                  className={SECONDARY_BUTTON}
                  onClick={() => setAllComponents(!allComponents)}
                >
                  {allComponents
                    ? `Show top ${COMPONENT_PREVIEW}`
                    : `Show all ${formatQty(totals.components_total)} components`}
                </button>
              )}
            </div>
            {totals.significant_component_id !== null && (
              <div className="space-y-2">
                <h3 className="font-semibold">{targetTitle(totals)}</h3>
                <div className="flex items-center gap-4">
                  <Switch
                    label="Parts to list"
                    options={[
                      [false, "With demand"],
                      [true, "All"],
                    ]}
                    value={allTargets}
                    onChange={setAllTargets}
                  />
                  <p>
                    {formatQty(totals.targets_with_demand)} of {formatQty(totals.targets_total)}{" "}
                    parts have demand
                  </p>
                </div>
                <Evidence
                  store={store}
                  route="REWORK"
                  options={allTargets ? "all_targets=true" : ""}
                >
                  {(data) => data.targets.length > 0 && <TargetTable evidence={data} />}
                </Evidence>
              </div>
            )}
          </>
        )
      }
    </Evidence>
  );
}

function targetTitle(evidence: ReworkEvidence): string {
  return `Other parts that use ${evidence.significant_component_id}`;
}

function ComponentTable({
  evidence,
  isScrolled,
}: {
  evidence: ReworkEvidence;
  isScrolled: boolean;
}) {
  return (
    <Table
      title="Direct components (BOM level 1)"
      columns={[
        { label: "Component" },
        { label: "Quantity", width: "w-24", isNumber: true },
        { label: `Price (${evidence.currency ?? NOT_AVAILABLE})`, width: "w-32", isNumber: true },
        { label: "Value", width: "w-32", isNumber: true },
        { label: "Share of part price", width: "w-40", isNumber: true },
      ]}
      isScrolled={isScrolled}
    >
      {evidence.components.map((component) => (
        <ComponentCells key={component.component_id} component={component} />
      ))}
    </Table>
  );
}

function ComponentCells({ component }: { component: ComponentRow }) {
  const { component_id: id, has_price: hasPrice } = component;
  return (
    <tr className={component.is_significant ? "bg-asm-mist" : ""}>
      <Cell>
        <span className="mr-2 break-all font-mono">{id}</span>
        {component.is_significant && <Chip tone="mute">Significant</Chip>}
      </Cell>
      <Cell isNumber>{formatQty(component.component_qty)}</Cell>
      <Cell isNumber>{formatDecimals(hasPrice ? component.component_price_local : null, 2)}</Cell>
      <Cell isNumber>{formatDecimals(hasPrice ? component.component_value_local : null, 2)}</Cell>
      <Cell isNumber>{formatShare(component.price_share)}</Cell>
    </tr>
  );
}

function TargetTable({ evidence }: { evidence: ReworkEvidence }) {
  return (
    <Table
      title={targetTitle(evidence)}
      columns={[
        { label: "Part", width: "w-[7.5rem]" },
        { label: "Description" },
        { label: "Demand 18 months", width: "w-24", isNumber: true },
        { label: "Covers our stock", width: "w-[7.5rem]" },
        { label: "Share of its price", width: "w-24", isNumber: true },
        { label: "Reviewed before", width: "w-[9.5rem]" },
      ]}
      isScrolled
    >
      {evidence.targets.map((target) => (
        <tr key={target.target_id}>
          <Cell>
            <span className="break-all font-mono">{target.target_id}</span>
          </Cell>
          <Cell>{target.target_desc ?? NOT_AVAILABLE}</Cell>
          <Cell isNumber>{formatQty(target.target_demand_18m)}</Cell>
          <Cell>{describeCover(target, evidence.stock_qty)}</Cell>
          <Cell isNumber>{formatShare(target.target_share)}</Cell>
          <Cell>{target.reviewed_before ? <Chip tone="ok">Reviewed before</Chip> : NO_VALUE}</Cell>
        </tr>
      ))}
    </Table>
  );
}

function describeCover(target: TargetRow, stockQty: number): string {
  if (target.covers_stock_all) return `All ${formatQty(stockQty)}`;
  if (target.target_demand_18m <= 0) return "No demand";
  return `${formatQty(target.covered_units)} of ${formatQty(stockQty)} units`;
}

function SellBack({ evidence }: { evidence: SellBackEvidence }) {
  if (!evidence.on_list) return <p>Not on the CM price list.</p>;
  const { price_hidden: isHidden, estimated_recovery: recovery } = evidence;
  const hasRecovery = !isHidden && recovery !== undefined;
  const title = "Master pricing list rows";
  return (
    <div className="space-y-2">
      <h3 className="font-semibold">{title}</h3>
      <Table
        title={title}
        columns={[
          { label: "CM" },
          { label: "Lead time", width: "w-32", isNumber: true },
          ...(isHidden ? [] : [{ label: "Unit price", width: "w-40", isNumber: true }]),
          ...(hasRecovery ? [{ label: "Estimated recovery", width: "w-44", isNumber: true }] : []),
        ]}
      >
        {evidence.rows.map((row) => (
          <tr key={row.cm_row_no}>
            <Cell>{row.cm_name ?? NOT_AVAILABLE}</Cell>
            <Cell isNumber>{formatDays(row.lead_time_days)}</Cell>
            {!isHidden && <Cell isNumber>{formatDecimals(row.unit_price ?? null, 2)}</Cell>}
            {hasRecovery && (
              // One value for the whole part, reached with the lowest price.
              <Cell isNumber>{row.is_lowest_price ? formatDecimals(recovery, 2) : NO_VALUE}</Cell>
            )}
          </tr>
        ))}
      </Table>
      {isHidden && (
        <p>
          On the CM price list. Price hidden: contract prices are visible to Procurement and
          approved users.
        </p>
      )}
      <p>Amounts are in the price-list currency (not stated).</p>
    </div>
  );
}

const DEFAULT_WINDOW = 12;

function Keep({ store }: { store: EvidenceStore }) {
  const [windowMonths, setWindowMonths] = useState(DEFAULT_WINDOW);
  return (
    <Evidence store={store} route="KEEP_FUTURE_DEMAND" options={`window_months=${DEFAULT_WINDOW}`}>
      {({ has_extract: hasExtract }) =>
        hasExtract ? (
          <>
            <Switch
              label="Months to list"
              options={[
                [12, "12 months"],
                [24, "24 months"],
              ]}
              value={windowMonths}
              onChange={setWindowMonths}
            />
            <Evidence
              store={store}
              route="KEEP_FUTURE_DEMAND"
              options={`window_months=${windowMonths}`}
            >
              {(data) => <Movements evidence={data} />}
            </Evidence>
          </>
        ) : (
          <p>No goods-movement extract for this part.</p>
        )
      }
    </Evidence>
  );
}

function Movements({ evidence }: { evidence: KeepEvidence }) {
  const { months, totals, months_of_cover: cover } = evidence;
  return (
    <>
      <Table
        title="Goods issues per month"
        columns={[
          { label: "Month" },
          { label: "This plant", width: "w-40", isNumber: true },
          { label: "Other plants", width: "w-40", isNumber: true },
        ]}
      >
        {months.map(({ month, this_plant_qty: thisPlant, other_plants_qty: otherPlants }) => (
          <tr key={month}>
            <Cell>{formatMonth(month)}</Cell>
            <Cell isNumber>{formatQty(thisPlant)}</Cell>
            <Cell isNumber>{formatQty(otherPlants)}</Cell>
          </tr>
        ))}
        <tr className="bg-asm-paper font-semibold">
          <Cell>Total</Cell>
          <Cell isNumber>{formatQty(totals.this_plant)}</Cell>
          <Cell isNumber>{formatQty(totals.other_plants)}</Cell>
        </tr>
      </Table>
      <dl className="grid grid-cols-3 gap-4">
        <Fact label="Last consumption">
          {formatLastConsumption(evidence.last_consumption_month)}
        </Fact>
        <Fact label="Demand this plant">{formatQty(evidence.demand_18m_plant)}</Fact>
        <Fact label="Demand all plants">{formatQty(evidence.demand_18m_global)}</Fact>
      </dl>
      <p>
        {cover === null
          ? "Stock cover is not available: no consumption in the last 12 months."
          : `Stock lasts ${formatDecimals(cover, 1)} months at the recent rate`}
      </p>
    </>
  );
}

function Scrap({ evidence }: { evidence: ScrapEvidence }) {
  const { requests } = evidence;
  const title = "Earlier scrap requests";
  return (
    <div className="space-y-2">
      <h3 className="font-semibold">{title}</h3>
      {requests.length === 0 ? (
        <p>No earlier scrap request for this part.</p>
      ) : (
        <Table
          title={title}
          columns={[
            { label: "Request" },
            { label: "Plant", width: "w-20" },
            { label: "Date", width: "w-28" },
            { label: "Quantity", width: "w-24", isNumber: true },
            { label: "Status", width: "w-36" },
            { label: "Request value (EUR)", width: "w-40", isNumber: true },
          ]}
          isScrolled
        >
          {requests.map((request, index) => (
            // The list never changes its order, and a request can have several rows.
            <tr key={index}>
              <Cell>
                <span className="break-all font-mono">{request.request_id}</span>
              </Cell>
              <Cell>{request.request_plant}</Cell>
              <Cell>{formatDate(request.created_date)}</Cell>
              <Cell isNumber>{formatQty(request.quantity)}</Cell>
              <Cell>{request.status}</Cell>
              <Cell isNumber>{formatDecimals(request.request_total_eur, 0)}</Cell>
            </tr>
          ))}
        </Table>
      )}
      <p>Value written off if scrapped: {formatEur(evidence.writeoff_eur)}.</p>
      <p>{evidence.note}</p>
    </div>
  );
}

/** One label with its value or values, inside a `dl`. */
export function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="min-w-0 break-words">
      <dt className="text-xs text-asm-muted">{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

interface SwitchProps<T> {
  label: string;
  options: [value: T, label: string][];
  value: T;
  onChange: (value: T) => void;
}

function Switch<T>({ label, options, value, onChange }: SwitchProps<T>) {
  return (
    <div role="group" aria-label={label} className="flex">
      {options.map(([option, text]) => (
        <button
          key={text}
          type="button"
          aria-pressed={option === value}
          className="h-11 whitespace-nowrap border border-asm-blue bg-white px-4 font-medium text-asm-blue first:rounded-l-lg last:rounded-r-lg hover:bg-asm-mist focus-visible:z-10 aria-pressed:bg-asm-blue aria-pressed:text-white"
          onClick={() => onChange(option)}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

interface TableProps {
  title: string;
  /** A column without a width takes the space that the others leave. */
  columns: { label: string; width?: string; isNumber?: boolean }[];
  /** For a long list: the table gets its own scroll area, and its header stays in view. */
  isScrolled?: boolean;
  children: ReactNode;
}

function Table({ title, columns, isScrolled = false, children }: TableProps) {
  return (
    <div
      // A scroll area must take the focus, so that the arrow keys can move it.
      tabIndex={isScrolled ? 0 : undefined}
      className={`rounded-lg border border-asm-line ${isScrolled ? "max-h-96 overflow-y-auto" : ""}`}
    >
      <table aria-label={title} className="w-full table-fixed border-separate border-spacing-0">
        <thead>
          <tr>
            {columns.map(({ label, width = "", isNumber }) => (
              <th
                key={label}
                scope="col"
                className={`sticky top-0 border-b border-asm-line bg-asm-paper px-3 py-2 text-xs font-semibold first:rounded-tl-lg last:rounded-tr-lg ${
                  isNumber ? "text-right" : "text-left"
                } ${width}`}
              >
                {label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

function Cell({ isNumber = false, children }: { isNumber?: boolean; children: ReactNode }) {
  return (
    <td
      className={`break-words border-b border-asm-line px-3 py-2 [tr:last-child>&]:border-b-0 ${
        isNumber ? "text-right" : ""
      }`}
    >
      {children}
    </td>
  );
}
