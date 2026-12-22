import { formatDecimals, formatEur, NOT_AVAILABLE, type Outcome, type Route } from "../types";
import { Chip } from "./Chip";

interface OutcomeCardsProps {
  outcomes: Outcome[];
  activeRoute: Route;
  onSelect: (route: Route) => void;
}

/** What each route brings in money. A click on a card opens the analysis of its route. */
export function OutcomeCards({ outcomes, activeRoute, onSelect }: OutcomeCardsProps) {
  return (
    <section aria-labelledby="outcomes-title">
      <h2 id="outcomes-title" className="mb-2 text-base font-semibold">
        Outcome per route
      </h2>
      <div className="grid grid-cols-4 gap-3">
        {outcomes.map((outcome) => (
          <button
            key={outcome.route}
            type="button"
            aria-pressed={outcome.route === activeRoute}
            className={`flex flex-col items-start gap-1 rounded-xl border border-asm-line bg-white px-4 py-3 text-left hover:bg-asm-mist ${
              outcome.route === activeRoute
                ? "outline outline-2 outline-asm-blue focus-visible:outline-[3px]"
                : ""
            }`}
            onClick={() => onSelect(outcome.route)}
          >
            <span className="font-medium">{outcome.label}</span>
            {outcome.recommended && <Chip tone="ok">Recommended</Chip>}
            <Money outcome={outcome} />
            <span className="text-xs">
              {/* The note of the API is the same sentence with a capital letter. */}
              {outcome.route === "REWORK" && outcome.possible
                ? "minus rework cost: supplier quote needed"
                : outcome.note}
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}

function Money({ outcome }: { outcome: Outcome }) {
  const { amount, currency } = outcome;
  let text = NOT_AVAILABLE;
  let currencyNote = "";
  // The hidden price comes first, so that no later line can tell something about it.
  if (outcome.price_hidden) text = "Price hidden";
  else if (!outcome.possible) text = "Not possible";
  else if (amount !== null && currency === "EUR") text = formatEur(amount);
  else if (amount !== null) {
    text = formatDecimals(amount, 2);
    currencyNote = " (price-list currency not stated)";
  }
  return (
    <span>
      <span className="text-lg font-semibold">{text}</span>
      {currencyNote && <span className="text-xs">{currencyNote}</span>}
    </span>
  );
}
