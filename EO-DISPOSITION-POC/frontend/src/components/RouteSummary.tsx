import { formatEur, formatQty, type Route, ROUTE_LABELS, type WorklistSummary } from "../types";

interface RouteSummaryProps {
  summary: WorklistSummary;
  activeRoute: Route | null;
  onSelect: (route: Route) => void;
}

const CHART_TITLE_ID = "route-chart-title";
const PANEL = "rounded-xl border border-asm-line bg-white";
const CARD = `flex flex-col justify-start gap-1 px-4 py-3 text-left ${PANEL}`;
// The outline of the keyboard focus is wider, so it also shows on the active route.
const ACTIVE = "outline outline-2 outline-asm-blue focus-visible:outline-[3px]";

/** Bar length in percent of the longest bar; a small value still gets a visible bar. */
function barWidth(excess: number, maxExcess: number): number {
  return excess > 0 ? Math.max(2, (excess / maxExcess) * 100) : 0;
}

/** The totals, and one card and one bar per route. A click on a card or bar selects the route. */
export function RouteSummary({ summary, activeRoute, onSelect }: RouteSummaryProps) {
  const { routes, parts_total: partsTotal } = summary;
  const maxExcess = Math.max(...routes.map((entry) => entry.excess_eur));

  return (
    <div className="grid grid-cols-2 gap-4">
      <div className="grid grid-cols-3 gap-3">
        <div className={CARD}>
          <span className="text-xs">Excess value at risk</span>
          <span className="text-lg font-semibold">{formatEur(summary.excess_eur_total)}</span>
          <span>{formatQty(partsTotal)} parts</span>
        </div>
        {routes.map(({ route, parts, excess_eur: excess }) => (
          <button
            key={route}
            type="button"
            aria-pressed={route === activeRoute}
            className={`${CARD} hover:bg-asm-mist ${route === activeRoute ? ACTIVE : ""}`}
            onClick={() => onSelect(route)}
          >
            <span className="text-xs">{ROUTE_LABELS[route]}</span>
            <span className="text-lg font-semibold">{formatEur(excess)}</span>
            <span>{formatQty(parts)} parts</span>
          </button>
        ))}
        <div className={CARD}>
          <span className="text-xs">Reviewed</span>
          <span className="text-lg font-semibold">
            {formatQty(summary.reviewed_parts)} of {formatQty(partsTotal)} parts
          </span>
        </div>
      </div>

      <div role="group" aria-labelledby={CHART_TITLE_ID} className={`px-4 py-3 ${PANEL}`}>
        <h2 id={CHART_TITLE_ID} className="mb-1 font-semibold">
          Excess value by recommended route
        </h2>
        {routes.map(({ route, excess_eur: excess }) => (
          <button
            key={route}
            type="button"
            aria-pressed={route === activeRoute}
            className={`-mx-2 flex h-11 w-[calc(100%+1rem)] items-center rounded-lg px-2 text-left hover:bg-asm-mist ${
              route === activeRoute ? ACTIVE : ""
            }`}
            onClick={() => onSelect(route)}
          >
            <span className="w-44 shrink-0">{ROUTE_LABELS[route]}</span>
            {/* The space on the right is for the value at the end of the longest bar. */}
            <span className="block grow pr-32">
              <span
                className="relative block h-4 rounded-r bg-asm-blue"
                style={{ width: `${barWidth(excess, maxExcess)}%` }}
              >
                <span className="absolute left-full whitespace-nowrap pl-2 leading-4">
                  {formatEur(excess)}
                </span>
              </span>
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
