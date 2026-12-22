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

/** Answer of API-04. Outcomes and checks come in the fixed route order. */
export interface PartResponse {
  facts: PartFacts;
  recommendation: Recommendation;
  outcomes: Outcome[];
  checks: Check[];
  sources: { name: string; date: string }[];
}

/** A fact is null when the source has no value. */
export interface PartFacts {
  plant: string;
  material: string;
  material_desc: string | null;
  stock_qty: number;
  excess_value_eur: number;
  standard_price_local: number | null;
  currency: string | null;
  standard_price_eur: number | null;
  procurement_type: string | null;
  demand_18m_plant: number;
  demand_18m_global: number;
  last_consumption_month: string | null;
  x_plant_material_status: string | null;
  is_eol: boolean;
  kpu_description: string | null;
  vendor_desc: string | null;
  lead_time_days: number | null;
  is_assembly: boolean;
  has_data_gap: boolean;
}

export interface Recommendation {
  route: Route;
  rule_id: string;
  reason: string;
  bu_disposition: string | null;
  bu_route: string | null;
  bu_agrees: boolean | null;
  review_status: ReviewStatus;
  final_route: ChoiceRoute | null;
  decided_at: string | null;
  recommendation_changed_since_review: boolean;
}

/** What one route brings. `price_hidden`: the user may not see the amount. */
export interface Outcome {
  route: Route;
  label: string;
  possible: boolean;
  recommended: boolean;
  amount: number | null;
  currency: string;
  price_hidden: boolean;
  note: string | null;
}

export interface Check {
  route: Route;
  check_no: number;
  check_name: string;
  result: "PASS" | "FAIL" | "NOT_REACHED";
  detail: string | null;
}

/** Answer of API-05 for each route. */
export interface EvidenceByRoute {
  REWORK: ReworkEvidence;
  SELL_BACK_CM: SellBackEvidence;
  KEEP_FUTURE_DEMAND: KeepEvidence;
  SCRAP: ScrapEvidence;
}

/** The totals count all rows, also those that are not in the lists. */
export interface ReworkEvidence {
  significant_component_id: string | null;
  significant_share: number | null;
  part_price_local: number | null;
  currency: string | null;
  stock_qty: number;
  components_total: number;
  components: ComponentRow[];
  targets_total: number;
  targets_with_demand: number;
  targets: TargetRow[];
  share_above_100: boolean;
}

export interface ComponentRow {
  component_id: string;
  component_qty: number;
  component_price_local: number | null;
  component_value_local: number | null;
  price_share: number | null;
  has_price: boolean;
  share_rank: number | null;
  is_significant: boolean;
}

export interface TargetRow {
  target_id: string;
  target_desc: string | null;
  target_demand_18m: number;
  has_demand: boolean;
  covered_units: number;
  covers_stock_all: boolean;
  target_share: number | null;
  reviewed_before: boolean;
  target_rank: number | null;
}

/** The optional fields are absent for a user without price rights. */
export interface SellBackEvidence {
  on_list: boolean;
  price_hidden: boolean;
  currency_note: string;
  stock_qty: number;
  rows: PriceRow[];
  estimated_recovery?: number;
}

export interface PriceRow {
  cm_row_no: number;
  cm_name: string | null;
  lead_time_days: number | null;
  is_lowest_price?: boolean;
  unit_price?: number | null;
}

export interface KeepEvidence {
  has_extract: boolean;
  window_months: number;
  months: { month: string; this_plant_qty: number; other_plants_qty: number }[];
  totals: { this_plant: number; other_plants: number };
  last_consumption_month: string | null;
  demand_18m_plant: number;
  demand_18m_global: number;
  months_of_cover: number | null;
  consumption_12m: number | null;
}

export interface ScrapEvidence {
  requests: ScrapRequest[];
  writeoff_eur: number;
  note: string;
}

export interface ScrapRequest {
  request_id: string;
  request_plant: string;
  created_date: string;
  posting_date: string | null;
  quantity: number;
  status: string;
  request_total_eur: number;
}

export type MeDecision = "ACCEPTED" | "MODIFIED" | "REJECTED";

/** Body of API-06. */
export interface DecisionIn {
  me_decision: MeDecision;
  final_route: ChoiceRoute | null;
  selected_candidate_pn: string | null;
  comment: string | null;
  seen_recommended_route: Route;
}

/** One decision of API-07. `final_route` is null for a rejection; `decided_at` is UTC. */
export interface DecisionHistoryItem {
  decision_id: string;
  decided_at: string;
  decided_by: string;
  me_decision: MeDecision;
  recommended_route: Route;
  final_route: ChoiceRoute | null;
  selected_candidate_pn: string | null;
  comment: string | null;
}

/** Answer of API-07, newest first. */
export interface DecisionHistory {
  items: DecisionHistoryItem[];
}

/** Why a part is in the list of differences. */
export type DifferenceKind =
  | "RECOMMENDATION_DIFFERS_FROM_BU"
  | "ME_CHANGED_OR_REJECTED"
  | "ME_DIFFERS_FROM_BU";

/** One part of API-08 that differs. `final_route` is null for an open and for a rejected part. */
export interface DifferenceItem {
  plant: string;
  material: string;
  material_desc: string | null;
  excess_value_eur: number;
  recommended_route: Route;
  bu_disposition: string | null;
  review_status: ReviewStatus;
  final_route: ChoiceRoute | null;
  kinds: DifferenceKind[];
}

/** Answer of API-08. `differences_total` also counts the parts behind the limit. */
export interface Progress {
  parts_total: number;
  reviewed: number;
  open: number;
  accepted: number;
  changed: number;
  rejected: number;
  /** `share` is null when no part has a decided BU label. */
  agreement: { parts_with_bu_label: number; parts_agree: number; share: number | null };
  excess_by_route: { route: Route; parts: number; excess_eur: number; reviewed_parts: number }[];
  differences_total: number;
  differences: DifferenceItem[];
}

export const NOT_AVAILABLE = "n/a";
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

/** A number with a fixed count of decimals, such as a price. */
export function formatDecimals(value: number | null, digits: number): string {
  if (value === null) return NOT_AVAILABLE;
  return new Intl.NumberFormat("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(value);
}

/** A share as percent: 0.551 is 55.1%. */
export function formatShare(share: number | null): string {
  return share === null ? NOT_AVAILABLE : `${formatDecimals(share * 100, 1)}%`;
}

export function formatDays(days: number | null): string {
  return days === null ? NOT_AVAILABLE : `${formatQty(days)} days`;
}

export function formatLastConsumption(month: string | null): string {
  return month === null ? "No consumption recorded" : formatMonth(month);
}

// Singapore has no summer time, so its clock is always 8 hours ahead of UTC.
const SINGAPORE_OFFSET_MS = 8 * 60 * 60 * 1000;

/** A UTC time without a zone, with "T" or a space, as DD MMM YYYY HH:mm in Singapore. */
export function formatSingaporeTime(utc: string): string {
  const match = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})(\.\d+)?Z?$/.exec(utc);
  const time = match ? Date.parse(`${match[1]}T${match[2]}Z`) : NaN;
  if (Number.isNaN(time)) return utc;
  const local = new Date(time + SINGAPORE_OFFSET_MS).toISOString();
  const month = MONTHS[Number(local.slice(5, 7)) - 1];
  return `${local.slice(8, 10)} ${month} ${local.slice(0, 4)} ${local.slice(11, 16)}`;
}
