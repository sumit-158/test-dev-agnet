// Shared types, labels and formatters of the three screens.

export type Route = "REWORK" | "SELL_BACK_CM" | "KEEP_FUTURE_DEMAND" | "SCRAP";
export type ChoiceRoute = Route | "SELL_BACK_VENDOR";

/** The fixed order of the routes in every list. */
export const ROUTES: Route[] = ["REWORK", "SELL_BACK_CM", "KEEP_FUTURE_DEMAND", "SCRAP"];

export const ROUTE_LABELS: Record<ChoiceRoute, string> = {
  REWORK: "Rework",
  SELL_BACK_CM: "Sell back to CM",
  KEEP_FUTURE_DEMAND: "Keep for future demand",
  SCRAP: "Scrap",
  SELL_BACK_VENDOR: "Sell back to vendor",
};

export type ReviewStatus = "OPEN" | "ACCEPTED" | "CHANGED" | "REJECTED";

export const STATUS_LABELS: Record<ReviewStatus, string> = {
  OPEN: "Open",
  ACCEPTED: "Accepted",
  CHANGED: "Changed",
  REJECTED: "Rejected",
};

/** Answer of API-01, the signed-in user. */
export interface Me {
  email: string;
  roles: ("ME" | "IC")[];
  can_decide: boolean;
  can_see_prices: boolean;
}

/** Answer of API-02, the totals of the whole worklist. The four routes come in the fixed order. */
export interface WorklistSummary {
  parts_total: number;
  excess_eur_total: number;
  reviewed_parts: number;
  routes: { route: Route; parts: number; excess_eur: number }[];
  sources: { name: string; date: string }[];
}

/** One part of API-03. `bu_agrees` is null when the BU label is not decided. */
export interface WorklistItem {
  plant: string;
  material: string;
  material_desc: string | null;
  stock_qty: number;
  excess_value_eur: number;
  recommended_route: Route;
  rework_possible: boolean;
  sell_back_possible: boolean;
  keep_possible: boolean;
  scrap_possible: boolean;
  bu_disposition: string | null;
  bu_agrees: boolean | null;
  review_status: ReviewStatus;
  has_data_gap: boolean;
}

/** Answer of API-03. `total` counts all parts that match the filters, not only this page. */
export interface WorklistPage {
  total: number;
  page: number;
  page_size: number;
  items: WorklistItem[];
}

const NOT_AVAILABLE = "n/a";
const MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ");

function formatNumber(value: number, maximumFractionDigits: number): string {
  // Intl rounds half away from zero, but writes a small negative number as "-0".
  const text = new Intl.NumberFormat("en-US", { maximumFractionDigits }).format(value);
  return text === "-0" ? "0" : text;
}

export function formatEur(value: number | null): string {
  return value === null ? NOT_AVAILABLE : `EUR ${formatNumber(value, 0)}`;
}

export function formatQty(value: number | null): string {
  return value === null ? NOT_AVAILABLE : formatNumber(value, 3);
}

/** Read the parts from the text: a local-time Date would move the day in some time zones. */
function parseIsoDate(iso: string): { year: string; month: string; day: number } | null {
  const match = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  const month = match && MONTHS[Number(match[2]) - 1];
  return match && month ? { year: match[1], month, day: Number(match[3]) } : null;
}

export function formatDate(iso: string | null): string {
  if (iso === null) return NOT_AVAILABLE;
  const date = parseIsoDate(iso);
  return date ? `${date.day} ${date.month} ${date.year}` : iso;
}

export function formatMonth(iso: string | null): string {
  if (iso === null) return NOT_AVAILABLE;
  const date = parseIsoDate(iso);
  return date ? `${date.month} ${date.year}` : iso;
}
