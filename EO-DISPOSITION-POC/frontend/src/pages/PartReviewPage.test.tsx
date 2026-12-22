import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { BrowserRouter, Route as PageRoute, Routes, useNavigate } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { ApiError, getJson, postJson } from "../api";
import {
  type Check,
  type DecisionHistoryItem,
  formatSingaporeTime,
  type KeepEvidence,
  type Me,
  type Outcome,
  type PartResponse,
  type ReworkEvidence,
  type Route,
  type ScrapEvidence,
  type SellBackEvidence,
} from "../types";
import { PartReviewPage } from "./PartReviewPage";

vi.mock("../api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api")>()),
  getJson: vi.fn(),
  postJson: vi.fn(),
}));

const getJsonMock = vi.mocked(getJson);
const postJsonMock = vi.mocked(postJson);

const USER_ME: Me = {
  email: "me.test@example.com",
  roles: ["ME"],
  can_decide: true,
  can_see_prices: false,
};
const USER_IC: Me = { ...USER_ME, email: "ic.test@example.com", roles: ["IC"], can_decide: false };

const PART_PATH = "/api/parts/8200/1300-337-01";
const HISTORY_PATH = `${PART_PATH}/decisions`;
const REWORK_PATH = `${PART_PATH}/evidence/REWORK`;
const SELL_PATH = `${PART_PATH}/evidence/SELL_BACK_CM`;
const KEEP_PATH = `${PART_PATH}/evidence/KEEP_FUTURE_DEMAND`;
const SCRAP_PATH = `${PART_PATH}/evidence/SCRAP`;

const READ_ERROR = new ApiError(503, "The data could not be read. Try again.");
const STALE_DETAIL =
  "The recommendation changed since you opened this part. Reload the part and review it again.";
const PART_ERROR_TEXT = "The part could not be loaded. Try again.";
const HISTORY_ERROR_TEXT = "The decision history could not be loaded. Try again.";
const EVIDENCE_ERROR_TEXT = "This analysis could not be loaded. Try again.";
const UNKNOWN_TEXT =
  "The decision may not have been saved. Check the decision history before you save again.";
const PRICE_HIDDEN_TEXT =
  "On the CM price list. Price hidden: contract prices are visible to Procurement and approved users.";

const eurOutcome = (route: Route, label: string, note: string): Outcome => ({
  route,
  label,
  possible: true,
  recommended: route === "REWORK",
  amount: 676411,
  currency: "EUR",
  price_hidden: false,
  note,
});

const passed = (route: Route, checkNo: number, name: string, detail: string): Check => ({
  route,
  check_no: checkNo,
  check_name: name,
  result: "PASS",
  detail,
});

const PART: PartResponse = {
  facts: {
    plant: "8200",
    material: "1300-337-01",
    material_desc: "INSTL-GP 2HCL/3ETCH/1DEP/2DOP",
    stock_qty: 7,
    excess_value_eur: 676411.45,
    standard_price_local: 144308.19,
    currency: "SGD",
    standard_price_eur: 96643,
    procurement_type: "F",
    demand_18m_plant: 0,
    demand_18m_global: 0,
    last_consumption_month: "2025-01-01",
    x_plant_material_status: "Eval (design)",
    is_eol: false,
    kpu_description: "EPI",
    vendor_desc: "ICHOR SYSTEMS SINGAPORE PTE LTD",
    lead_time_days: 56,
    is_assembly: true,
    has_data_gap: false,
  },
  recommendation: {
    route: "REWORK",
    rule_id: "R1",
    reason:
      "Rework: component 1213-418-01 is 55% of the part's standard price; used in 9 other parts that have demand (5 reviewed before by engineers).",
    bu_disposition: "Rework",
    bu_route: "REWORK",
    bu_agrees: true,
    review_status: "OPEN",
    final_route: null,
    decided_at: null,
    recommendation_changed_since_review: false,
  },
  outcomes: [
    eurOutcome("REWORK", "Rework", "Minus rework cost: supplier quote needed"),
    {
      ...eurOutcome("SELL_BACK_CM", "Sell back to CM", "Not on the price list"),
      possible: false,
      amount: null,
      currency: "price-list currency (not stated)",
    },
    eurOutcome("KEEP_FUTURE_DEMAND", "Keep for future demand", "Excess value held"),
    eurOutcome("SCRAP", "Scrap", "Excess value written off"),
  ],
  checks: [
    passed("REWORK", 1, "Description contains ASSY or INSTL", "Description: INSTL-GP"),
    passed("REWORK", 2, "Direct components are known", "47 direct components (BOM level 1)"),
    passed(
      "REWORK",
      3,
      "One component clearly dominates",
      "Component 1213-418-01 is 55% of the part's standard price",
    ),
    passed("REWORK", 4, "Another part has demand", "9 other parts use it and have demand"),
    {
      ...passed("SELL_BACK_CM", 1, "The part is on the CM price list", "Not on the price list"),
      result: "FAIL",
    },
    passed("KEEP_FUTURE_DEMAND", 1, "Consumed at this plant", "Last consumption Jan 2025"),
    passed("KEEP_FUTURE_DEMAND", 2, "Not end-of-life in Teamcenter", "Not on the list"),
    {
      ...passed("SCRAP", 1, "No other route applies", "Route Rework applies first"),
      result: "FAIL",
    },
  ],
  sources: [{ name: "LE report", date: "2026-04-30" }],
};

const component = (id: string, rank: number, price: number, qty: number, share: number) => ({
  component_id: id,
  component_qty: qty,
  component_price_local: price,
  component_value_local: price * qty,
  price_share: share,
  has_price: true,
  share_rank: rank,
  is_significant: rank === 1,
});

const target = (id: string, demand: number, rank: number | null, reviewed = false) => ({
  target_id: id,
  target_desc: `INSTL ${id}`,
  target_demand_18m: demand,
  has_demand: demand > 0,
  covered_units: Math.min(demand, 7),
  covers_stock_all: demand >= 7,
  target_share: 0.5,
  reviewed_before: reviewed,
  target_rank: rank,
});

const REWORK: ReworkEvidence = {
  significant_component_id: "1213-418-01",
  significant_share: 0.551,
  part_price_local: 144308.19,
  currency: "SGD",
  stock_qty: 7,
  components_total: 47,
  components: [
    component("1213-418-01", 1, 80000, 1, 0.551),
    component("1183-709-01", 2, 6000, 5, 0.209),
    ...Array.from({ length: 8 }, (_, index) =>
      component(`1143-809-0${index}`, index + 3, 1000, 1, 0.01),
    ),
  ],
  targets_total: 44,
  targets_with_demand: 9,
  targets: [
    target("1210-288-01", 9, 1, true),
    target("1223-482-01", 5, 2),
    ...Array.from({ length: 7 }, (_, index) => target(`1265-550-0${index}`, 11, index + 3)),
  ],
  share_above_100: false,
};

const NOT_ON_LIST: SellBackEvidence = {
  on_list: false,
  price_hidden: false,
  currency_note: "price-list currency (not stated)",
  stock_qty: 7,
  rows: [],
};

const KEEP: KeepEvidence = {
  has_extract: true,
  window_months: 12,
  months: [
    { month: "2026-04-01", this_plant_qty: 3, other_plants_qty: 0 },
    { month: "2026-05-01", this_plant_qty: 2.5, other_plants_qty: 1 },
  ],
  totals: { this_plant: 5.5, other_plants: 1 },
  last_consumption_month: "2026-05-01",
  demand_18m_plant: 4,
  demand_18m_global: 6,
  months_of_cover: 15.27,
  consumption_12m: 5.5,
};
const NO_EXTRACT: KeepEvidence = {
  ...KEEP,
  has_extract: false,
  months: [],
  totals: { this_plant: 0, other_plants: 0 },
  months_of_cover: null,
};

const SCRAP: ScrapEvidence = {
  requests: [],
  writeoff_eur: 676411.45,
  note: "Request value is the total of the whole request.",
};

const ACCEPTED: DecisionHistoryItem = {
  decision_id: "d-1",
  decided_at: "2026-12-10T01:30:00",
  decided_by: "me.test@example.com",
  me_decision: "ACCEPTED",
  recommended_route: "REWORK",
  final_route: "REWORK",
  selected_candidate_pn: null,
  comment: "Matches the rework list",
};

type Answers = Record<string, unknown>;

/** The answer of each GET address. An ApiError is thrown, a function is called. */
let answers: Answers;

const never = () => new Promise(() => {});

/** An answer that arrives when the test says so. */
function later<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => (resolve = done));
  return { promise, resolve };
}

function copyPart(change: (part: PartResponse) => void): PartResponse {
  const part = structuredClone(PART);
  change(part);
  return part;
}

let goTo: (address: string) => void;

function Navigator() {
  goTo = useNavigate();
  return null;
}

function renderPage({ me = USER_ME, address = "/parts/8200/1300-337-01" } = {}) {
  window.history.replaceState(null, "", address);
  return render(
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <Navigator />
      <Routes>
        <PageRoute path="/" element={<p>The worklist</p>} />
        <PageRoute path="/parts/:plant/:material" element={<PartReviewPage me={me} />} />
      </Routes>
    </BrowserRouter>,
  );
}

/** Render the page and wait until the part and the evidence of the first tab are there. */
async function openPage(options?: Parameters<typeof renderPage>[0]) {
  renderPage(options);
  await screen.findByRole("tablist");
  await waitFor(() => expect(screen.queryByRole("status", { name: "Loading" })).toBeNull());
}

const paths = () => getJsonMock.mock.calls.map(([path]) => path);
const countOf = (path: string) => paths().filter((entry) => entry === path).length;

const button = (name: string | RegExp): HTMLButtonElement => screen.getByRole("button", { name });
const saveButton = () => button("Save decision");
const radio = (name: string): HTMLInputElement => screen.getByRole("radio", { name });
const comment = (): HTMLTextAreaElement => screen.getByRole("textbox", { name: "Comment" });
const select = (name: string): HTMLSelectElement => screen.getByRole("combobox", { name });
const optionsOf = (name: string) => [...select(name).options].map((option) => option.text);
const historySection = (): HTMLElement => screen.getByRole("region", { name: "Decision history" });
const analysis = (): HTMLElement => screen.getByRole("tabpanel");
const card = (label: string): HTMLElement =>
  screen.getByRole("button", { name: new RegExp(`^${label}`) });

const click = (element: HTMLElement) => fireEvent.click(element);
const openTab = (name: string) => click(screen.getByRole("tab", { name }));
const type = (text: string) => fireEvent.change(comment(), { target: { value: text } });
const choose = (name: string, value: string) =>
  fireEvent.change(select(name), { target: { value } });
const body = () => postJsonMock.mock.calls.at(-1)?.[1];

/** Fill in a valid change of the route to Scrap. */
function fillChange() {
  click(radio("Change route"));
  choose("New route", "SCRAP");
  type("Supplier quote too high");
}

beforeEach(() => {
  answers = {
    [PART_PATH]: PART,
    [HISTORY_PATH]: { items: [] },
    [REWORK_PATH]: REWORK,
    [SELL_PATH]: NOT_ON_LIST,
    [`${KEEP_PATH}?window_months=12`]: KEEP,
    [SCRAP_PATH]: SCRAP,
  };
  getJsonMock.mockReset();
  getJsonMock.mockImplementation(async (path) => {
    if (!(path in answers)) throw new Error(`No answer for ${path}`);
    const answer = answers[path];
    if (answer instanceof ApiError) throw answer;
    return typeof answer === "function" ? answer() : answer;
  });
  postJsonMock.mockReset();
  postJsonMock.mockResolvedValue({
    decision_id: "d-9",
    review_status: "CHANGED",
    decided_at: "2026-12-10T02:00:00",
  });
});

afterEach(() => {
  vi.useRealTimers();
});

// The acceptance criteria of the feature.

test("PartReviewPage: header and outcomes", async () => {
  await openPage();

  expect(
    screen.getByRole("heading", { level: 1, name: "1300-337-01 INSTL-GP 2HCL/3ETCH/1DEP/2DOP" }),
  ).toBeTruthy();
  expect(screen.getByText("1300-337-01")).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Recommendation: Rework" })).toBeTruthy();
  expect(screen.getByText("Rule R1")).toBeTruthy();
  expect(within(card("Rework")).getByText("EUR 676,411")).toBeTruthy();
  expect(within(card("Sell back to CM")).getByText("Not possible")).toBeTruthy();
  expect(within(card("Sell back to CM")).getByText("Not on the price list")).toBeTruthy();
  expect(within(card("Keep for future demand")).getByText("EUR 676,411")).toBeTruthy();
  expect(within(card("Scrap")).getByText("EUR 676,411")).toBeTruthy();
  expect(screen.getAllByText("Recommended")).toHaveLength(1);
  expect(within(card("Rework")).getByText("Recommended")).toBeTruthy();
});

test("PartReviewPage: rework analysis", async () => {
  await openPage();

  expect(screen.getByRole("tab", { name: "Rework" }).getAttribute("aria-selected")).toBe("true");
  expect(within(analysis()).getAllByText("Passed")).toHaveLength(4);
  const table = screen.getByRole("table", { name: "Direct components (BOM level 1)" });
  const row = within(table).getByText("1213-418-01").closest("tr")!;
  expect(within(row).getByText("Significant")).toBeTruthy();
  expect(within(row).getByText("55.1%")).toBeTruthy();
  expect(row.className).toContain("bg-asm-mist");
  expect(within(table).getAllByText("Significant")).toHaveLength(1);
});

test("PartReviewPage: show all components", async () => {
  const all = {
    ...REWORK,
    components: Array.from({ length: 47 }, (_, i) => component(`C-${i}`, i + 1, 1, 1, 0.01)),
  };
  answers[`${REWORK_PATH}?all_components=true`] = all;
  await openPage();
  click(button("Show all 47 components"));

  expect(await screen.findByText("C-46")).toBeTruthy();
  expect(paths().filter((path) => path.includes("all_components=true"))).toHaveLength(1);
  click(button("Show top 10"));
  expect(screen.queryByText("C-46")).toBeNull();
  expect(screen.getByText("1183-709-01")).toBeTruthy();
});

test("PartReviewPage: keep without extract", async () => {
  answers[`${KEEP_PATH}?window_months=12`] = NO_EXTRACT;
  await openPage();
  openTab("Keep for future demand");

  expect(await screen.findByText("No goods-movement extract for this part.")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByRole("button", { name: "24 months" })).toBeNull();
});

test("DecisionPanel: validation", async () => {
  await openPage();
  expect(saveButton().disabled).toBe(true);
  click(radio("Accept recommendation"));
  expect(saveButton().disabled).toBe(false);
  click(radio("Reject recommendation"));
  expect(saveButton().disabled).toBe(true);
  expect(screen.getByText("Required for change and reject.")).toBeTruthy();
});

test("DecisionPanel: change saved", async () => {
  await openPage();
  fillChange();
  click(saveButton());

  expect(await screen.findByText("Decision saved")).toBeTruthy();
  expect(postJsonMock).toHaveBeenCalledTimes(1);
  expect(postJsonMock).toHaveBeenCalledWith(`${PART_PATH}/decisions`, {
    me_decision: "MODIFIED",
    final_route: "SCRAP",
    selected_candidate_pn: null,
    comment: "Supplier quote too high",
    seen_recommended_route: "REWORK",
  });
});

test("DecisionPanel: stale", async () => {
  postJsonMock.mockRejectedValue(new ApiError(409, STALE_DETAIL));
  await openPage();
  fillChange();
  click(saveButton());

  expect(await screen.findByText(STALE_DETAIL)).toBeTruthy();
  expect(button("Reload part")).toBeTruthy();
  expect(screen.queryByText("Decision saved")).toBeNull();
});

test("DecisionPanel: read only", async () => {
  answers[HISTORY_PATH] = { items: [ACCEPTED] };
  await openPage({ me: USER_IC });

  expect(screen.getByText("Only Manufacturing Engineers can save a decision.")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Save decision" })).toBeNull();
  expect(screen.queryByRole("radio")).toBeNull();
  expect(await within(historySection()).findByText("Matches the rework list")).toBeTruthy();
});

test("PartReviewPage: not found", async () => {
  answers[PART_PATH] = new ApiError(404, "This part is not in the PoC scope.");
  renderPage();

  expect(await screen.findByText("This part is not in the PoC scope.")).toBeTruthy();
  const link = screen.getByRole("link", { name: "Back to worklist" });
  expect(link.getAttribute("href")).toBe("/");
  expect(screen.queryByRole("button", { name: "Try again" })).toBeNull();
});

// Addresses and page state.

test("edge: a part number with a slash is encoded in every request", async () => {
  const path = "/api/parts/2900/5TM0415%2F60";
  answers = {
    [path]: copyPart((part) =>
      Object.assign(part.facts, { plant: "2900", material: "5TM0415/60" }),
    ),
    [`${path}/decisions`]: { items: [] },
    [`${path}/evidence/REWORK`]: REWORK,
  };
  await openPage({ address: "/parts/2900/5TM0415%2F60" });

  expect(screen.getByText("5TM0415/60")).toBeTruthy();
  expect(new Set(paths())).toEqual(new Set(Object.keys(answers)));
  click(radio("Accept recommendation"));
  click(saveButton());
  await screen.findByText("Decision saved");
  expect(postJsonMock.mock.calls[0][0]).toBe(`${path}/decisions`);
});

test("edge: another part starts with a new page", async () => {
  const other = "/api/parts/8200/1173-999-01";
  const lateReload = later<PartResponse>();
  const otherPart = later<PartResponse>();
  answers[other] = () => otherPart.promise;
  answers[`${other}/decisions`] = { items: [] };
  answers[`${other}/evidence/REWORK`] = { ...REWORK, significant_component_id: "9999-999-01" };
  await openPage();
  click(radio("Accept recommendation"));
  click(saveButton());
  answers[PART_PATH] = () => lateReload.promise;
  await screen.findByText("Decision saved");
  fillChange();

  act(() => goTo("/parts/8200/1173-999-01"));
  expect(screen.queryByText("1300-337-01")).toBeNull();
  expect(screen.queryByText("Decision saved")).toBeNull();
  await act(async () => lateReload.resolve(PART));
  expect(screen.queryByText("1300-337-01")).toBeNull();

  await act(async () =>
    otherPart.resolve(copyPart((part) => Object.assign(part.facts, { material: "1173-999-01" }))),
  );
  expect(screen.getByText("1173-999-01")).toBeTruthy();
  expect(await screen.findByText("Other parts that use 9999-999-01")).toBeTruthy();
  expect(comment().value).toBe("");
  expect(radio("Change route").checked).toBe(false);
});

test("edge: the page loads the part and the history at once and shows grey bars", () => {
  answers = { [PART_PATH]: never, [HISTORY_PATH]: never };
  renderPage();
  expect(screen.getByRole("status", { name: "Loading" })).toBeTruthy();
  expect(paths()).toEqual([PART_PATH, HISTORY_PATH]);
});

test.each([401, 403])("edge: a %s for the part shows that there is no access", async (status) => {
  answers[PART_PATH] = new ApiError(status, "You do not have access to this app.");
  renderPage();
  expect(await screen.findByText("No access")).toBeTruthy();
  expect(screen.getByText("You do not have access to this app.")).toBeTruthy();
});

test.each([0, 500, 503])("edge: a %s for the part offers a retry", async (status) => {
  answers[PART_PATH] = new ApiError(status, "Another text");
  renderPage();
  expect(await screen.findByText(PART_ERROR_TEXT)).toBeTruthy();
  expect(screen.queryByText("Another text")).toBeNull();

  answers[PART_PATH] = PART;
  click(button("Try again"));
  expect(await screen.findByText("Rule R1")).toBeTruthy();
  expect(screen.queryByText(PART_ERROR_TEXT)).toBeNull();
});

test("edge: a failed history leaves the rest of the page working", async () => {
  answers[HISTORY_PATH] = new ApiError(403, "Another text");
  await openPage();
  expect(within(historySection()).getByText(HISTORY_ERROR_TEXT)).toBeTruthy();
  expect(screen.queryByText("No access")).toBeNull();
  click(radio("Accept recommendation"));
  expect(saveButton().disabled).toBe(false);

  answers[HISTORY_PATH] = { items: [] };
  click(within(historySection()).getByRole("button", { name: "Try again" }));
  expect(await screen.findByText("No decision saved for this part yet.")).toBeTruthy();
  expect(countOf(PART_PATH)).toBe(1);
});

// Recommendation, outcomes and facts.

test("edge: the recommendation card shows the BU label for comparison only", async () => {
  await openPage();
  expect(screen.getByText("BU label: Rework")).toBeTruthy();
  expect(screen.getByText("Agrees")).toBeTruthy();
  expect(screen.getByText("Comparison only. The BU label is not used by the rules.")).toBeTruthy();
  expect(screen.queryByText("Recommendation changed since the review")).toBeNull();
  expect(screen.queryByText("Demand data missing")).toBeNull();
  expect(screen.getByText("Open")).toBeTruthy();
});

test.each([
  [false, "Differs"],
  [null, "Not decided"],
])("edge: bu_agrees %s shows %s", async (agrees, text) => {
  answers[PART_PATH] = copyPart((part) => {
    part.recommendation.bu_agrees = agrees;
    part.recommendation.bu_disposition = null;
    part.recommendation.recommendation_changed_since_review = true;
    part.recommendation.review_status = "CHANGED";
    part.facts.has_data_gap = true;
  });
  await openPage();
  expect(screen.getByText("BU label: n/a")).toBeTruthy();
  expect(screen.getByText(text)).toBeTruthy();
  expect(screen.getByText("Recommendation changed since the review")).toBeTruthy();
  expect(screen.getByText("Demand data missing")).toBeTruthy();
  expect(screen.getByText("Changed")).toBeTruthy();
});

test("edge: the rework card says once that the cost is missing", async () => {
  await openPage();
  expect(screen.getAllByText(/minus rework cost: supplier quote needed/i)).toHaveLength(1);
});

test.each<[string, Partial<Outcome>, string]>([
  ["hidden", { price_hidden: true, amount: 98765.43 }, "Price hidden"],
  ["hidden and not possible", { price_hidden: true, possible: false }, "Price hidden"],
  ["not possible", { possible: false, amount: 98765.43 }, "Not possible"],
  ["without a price", { amount: null }, "n/a"],
  ["with a price", { amount: 98765.4 }, "98,765.40 (price-list currency not stated)"],
])("edge: the sell back card %s", async (_case, change, money) => {
  answers[PART_PATH] = copyPart((part) => {
    Object.assign(part.outcomes[1], { possible: true, note: "The note" }, change);
  });
  await openPage();
  const text = card("Sell back to CM").textContent;
  expect(text).toBe(`Sell back to CM${money}The note`);
});

test("edge: an outcome card opens its tab", async () => {
  await openPage();
  expect(card("Rework").getAttribute("aria-pressed")).toBe("true");
  click(card("Scrap"));
  expect(card("Scrap").getAttribute("aria-pressed")).toBe("true");
  expect(card("Rework").getAttribute("aria-pressed")).toBe("false");
  expect(screen.getByRole("tab", { name: "Scrap" }).getAttribute("aria-selected")).toBe("true");
  expect(await screen.findByText("No earlier scrap request for this part.")).toBeTruthy();
});

/** The facts as they are read: label and values. */
function readFacts(): Record<string, string> {
  const section = screen.getByRole("region", { name: "Key facts" });
  return Object.fromEntries(
    [...section.querySelectorAll("dt")].map((label) => [
      label.textContent,
      [...label.parentElement!.querySelectorAll("dd")]
        .map((value) => value.textContent)
        .join(" | "),
    ]),
  );
}

test("edge: key facts", async () => {
  await openPage();
  expect(readFacts()).toEqual({
    Stock: "7",
    "Excess value": "EUR 676,411",
    "Standard price": "144,308.19 SGD | EUR 96,643",
    "Procurement type": "F, bought in",
    "Demand, this plant (18 months)": "0",
    "Demand, all plants (18 months)": "0",
    "Last consumption": "Jan 2025",
    "Cross-plant status": "Eval (design)",
    "End-of-life": "No",
    KPU: "EPI",
    Supplier: "ICHOR SYSTEMS SINGAPORE PTE LTD",
    "Lead time": "56 days",
    "LE report": "30 Apr 2026",
  });
});

test("edge: a fact without a value shows n/a", async () => {
  answers[PART_PATH] = copyPart((part) =>
    Object.assign(part.facts, {
      material_desc: null,
      standard_price_local: null,
      currency: null,
      standard_price_eur: null,
      procurement_type: null,
      last_consumption_month: null,
      x_plant_material_status: null,
      kpu_description: null,
      vendor_desc: null,
      lead_time_days: null,
      is_eol: true,
    }),
  );
  await openPage();
  expect(readFacts()).toMatchObject({
    "Standard price": "n/a | n/a",
    "Procurement type": "n/a",
    "Last consumption": "No consumption recorded",
    "Cross-plant status": "n/a",
    "End-of-life": "Yes",
    KPU: "n/a",
    Supplier: "n/a",
    "Lead time": "n/a",
  });
  expect(screen.getByRole("heading", { level: 1, name: "1300-337-01" })).toBeTruthy();
});

// Route analysis.

test("edge: the tabs follow the arrow keys, Home and End", async () => {
  await openPage();
  const tabs = screen.getAllByRole("tab");
  expect(tabs.map((tab) => tab.textContent)).toEqual([
    "Rework",
    "Sell back to CM",
    "Keep for future demand",
    "Scrap",
  ]);
  const press = (key: string) => fireEvent.keyDown(document.activeElement!, { key });
  const selected = () => tabs.findIndex((tab) => tab.getAttribute("aria-selected") === "true");
  tabs[0].focus();
  for (const [key, expected] of [
    ["ArrowLeft", 3],
    ["ArrowRight", 0],
    ["ArrowRight", 1],
    ["End", 3],
    ["Home", 0],
  ] as const) {
    press(key);
    expect([key, selected()]).toEqual([key, expected]);
    expect(document.activeElement).toBe(tabs[expected]);
    expect(tabs.map((tab) => tab.tabIndex)).toEqual(tabs.map((_, i) => (i === expected ? 0 : -1)));
  }
  expect(analysis().getAttribute("aria-labelledby")).toBe(tabs[0].id);
  // The tabs on the way have asked for their evidence; wait until it is stored.
  await act(async () => {});
  press("End");
  expect(screen.getByText("No earlier scrap request for this part.")).toBeTruthy();
});

test("edge: each check has a word, and a check that was not reached has no detail", async () => {
  answers[PART_PATH] = copyPart((part) => {
    part.checks[2].result = "FAIL";
    part.checks[3].result = "NOT_REACHED";
    part.checks[3].detail = null;
  });
  await openPage();
  const items = within(within(analysis()).getByRole("list", { name: "Checks" })).getAllByRole(
    "listitem",
  );
  expect(items.map((item) => item.textContent)).toEqual([
    "PassedDescription contains ASSY or INSTLDescription: INSTL-GP",
    "PassedDirect components are known47 direct components (BOM level 1)",
    "FailedOne component clearly dominatesComponent 1213-418-01 is 55% of the part's standard price",
    "Not reachedAnother part has demand",
  ]);
  for (const item of items) expect(item.querySelectorAll("svg")).toHaveLength(1);
});

const cellsOf = (table: HTMLElement) =>
  within(table)
    .getAllByRole("row")
    .map((row) => [...row.children].map((cell) => cell.textContent));

test("edge: rework targets with demand, then all", async () => {
  answers[`${REWORK_PATH}?all_targets=true`] = {
    ...REWORK,
    targets: [
      ...REWORK.targets,
      { ...target("1272-083-01", 0, null), target_share: null, target_desc: null },
    ],
  };
  await openPage();
  const title = "Other parts that use 1213-418-01";
  expect(screen.getByText("9 of 44 parts have demand")).toBeTruthy();
  const rows = cellsOf(screen.getByRole("table", { name: title }));
  expect(rows).toHaveLength(10);
  expect(rows.slice(0, 3)).toEqual([
    [
      "Part",
      "Description",
      "Demand 18 months",
      "Covers our stock",
      "Share of its price",
      "Reviewed before",
    ],
    ["1210-288-01", "INSTL 1210-288-01", "9", "All 7", "50.0%", "Reviewed before"],
    ["1223-482-01", "INSTL 1223-482-01", "5", "5 of 7 units", "50.0%", "–"],
  ]);
  expect(button("With demand").getAttribute("aria-pressed")).toBe("true");

  click(button("All"));
  // The components do not depend on this switch and stay.
  expect(screen.getByText("1183-709-01")).toBeTruthy();
  expect(await screen.findByText("1272-083-01")).toBeTruthy();
  expect(cellsOf(screen.getByRole("table", { name: title })).at(-1)).toEqual([
    "1272-083-01",
    "n/a",
    "0",
    "No demand",
    "n/a",
    "–",
  ]);
  expect(button("All").getAttribute("aria-pressed")).toBe("true");
  expect(countOf(REWORK_PATH)).toBe(1);
});

test("edge: components with and without a price", async () => {
  answers[REWORK_PATH] = {
    ...REWORK,
    components_total: 2,
    share_above_100: true,
    components: [
      component("1183-709-01", 1, 6000.5, 5, 1.19),
      {
        ...component("5555-555-01", 2, 0, 1, 0),
        component_price_local: null,
        component_value_local: null,
        price_share: null,
        has_price: false,
        share_rank: null,
      },
    ],
  };
  await openPage();
  expect(cellsOf(screen.getByRole("table", { name: "Direct components (BOM level 1)" }))).toEqual([
    ["Component", "Quantity", "Price (SGD)", "Value", "Share of part price"],
    ["1183-709-01Significant", "5", "6,000.50", "30,002.50", "119.0%"],
    ["5555-555-01", "1", "n/a", "n/a", "n/a"],
  ]);
  expect(screen.getByText("Above 100%: the part price is lower than its components.")).toBeTruthy();
  expect(screen.queryByRole("button", { name: /^Show all/ })).toBeNull();
});

test("edge: rework without components has no target section", async () => {
  answers[REWORK_PATH] = {
    ...REWORK,
    significant_component_id: null,
    significant_share: null,
    components_total: 0,
    components: [],
    targets_total: 0,
    targets_with_demand: 0,
    targets: [],
  };
  await openPage();
  expect(screen.getByText("No components found for this part.")).toBeTruthy();
  expect(screen.queryByText(/Other parts that use/)).toBeNull();
  expect(screen.queryByRole("button", { name: "All" })).toBeNull();
  expect(paths().filter((path) => path.includes("/evidence/"))).toEqual([REWORK_PATH]);
});

test("edge: sell back without a price list row", async () => {
  await openPage();
  openTab("Sell back to CM");
  expect(await screen.findByText("Not on the CM price list.")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
});

test("edge: a hidden price shows nowhere", async () => {
  answers[PART_PATH] = copyPart((part) => {
    Object.assign(part.outcomes[1], {
      possible: true,
      price_hidden: true,
      note: "On the CM price list. Price hidden.",
    });
  });
  answers[SELL_PATH] = {
    ...NOT_ON_LIST,
    on_list: true,
    price_hidden: true,
    rows: [{ cm_row_no: 1, cm_name: null, lead_time_days: 11 }],
  };
  await openPage();
  openTab("Sell back to CM");
  expect(await screen.findByText(PRICE_HIDDEN_TEXT)).toBeTruthy();
  expect(cellsOf(screen.getByRole("table", { name: "Master pricing list rows" }))).toEqual([
    ["CM", "Lead time"],
    ["n/a", "11 days"],
  ]);
  expect(screen.queryByText(/unit price|estimated recovery|lowest/i)).toBeNull();
});

test("edge: sell back with prices shows the recovery at the lowest price", async () => {
  answers[SELL_PATH] = {
    ...NOT_ON_LIST,
    on_list: true,
    rows: [
      {
        cm_row_no: 1,
        cm_name: "CM One",
        lead_time_days: 11,
        is_lowest_price: false,
        unit_price: 1200,
      },
      {
        cm_row_no: 2,
        cm_name: "CM Two",
        lead_time_days: null,
        is_lowest_price: true,
        unit_price: 1000.5,
      },
      { cm_row_no: 3, cm_name: null, lead_time_days: 3, is_lowest_price: false, unit_price: null },
    ],
    estimated_recovery: 7003.5,
  };
  await openPage();
  openTab("Sell back to CM");
  expect(cellsOf(await screen.findByRole("table", { name: "Master pricing list rows" }))).toEqual([
    ["CM", "Lead time", "Unit price", "Estimated recovery"],
    ["CM One", "11 days", "1,200.00", "–"],
    ["CM Two", "n/a", "1,000.50", "7,003.50"],
    ["n/a", "3 days", "n/a", "–"],
  ]);
  expect(screen.getByText("Amounts are in the price-list currency (not stated).")).toBeTruthy();
  expect(screen.queryByText(PRICE_HIDDEN_TEXT)).toBeNull();
});

test("edge: sell back without a usable price has no recovery column", async () => {
  answers[SELL_PATH] = {
    ...NOT_ON_LIST,
    on_list: true,
    rows: [
      { cm_row_no: 1, cm_name: null, lead_time_days: 3, is_lowest_price: false, unit_price: null },
    ],
  };
  await openPage();
  openTab("Sell back to CM");
  expect(cellsOf(await screen.findByRole("table", { name: "Master pricing list rows" }))).toEqual([
    ["CM", "Lead time", "Unit price"],
    ["n/a", "3 days", "n/a"],
  ]);
});

test("edge: keep with movements for 12 and 24 months", async () => {
  answers[`${KEEP_PATH}?window_months=24`] = {
    ...KEEP,
    window_months: 24,
    months: [{ month: "2024-06-01", this_plant_qty: 8, other_plants_qty: 0 }],
    totals: { this_plant: 13.5, other_plants: 1 },
    months_of_cover: null,
    last_consumption_month: null,
  };
  await openPage();
  openTab("Keep for future demand");
  const readTable = async () => cellsOf(await within(analysis()).findByRole("table"));
  expect(await readTable()).toEqual([
    ["Month", "This plant", "Other plants"],
    ["Apr 2026", "3", "0"],
    ["May 2026", "2.5", "1"],
    ["Total", "5.5", "1"],
  ]);
  const facts = () => [...analysis().querySelectorAll("dl > div")].map((fact) => fact.textContent);
  expect(facts()).toEqual(["Last consumptionMay 2026", "Demand this plant4", "Demand all plants6"]);
  expect(screen.getByText("Stock lasts 15.3 months at the recent rate")).toBeTruthy();

  click(button("24 months"));
  expect((await readTable())[1]).toEqual(["Jun 2024", "8", "0"]);
  expect(facts()[0]).toBe("Last consumptionNo consumption recorded");
  expect(
    screen.getByText("Stock cover is not available: no consumption in the last 12 months."),
  ).toBeTruthy();
  expect(button("24 months").getAttribute("aria-pressed")).toBe("true");
});

test("edge: scrap with earlier requests", async () => {
  answers[SCRAP_PATH] = {
    ...SCRAP,
    requests: [
      {
        request_id: "4711",
        request_plant: "8200",
        created_date: "2025-11-03",
        posting_date: null,
        quantity: 2,
        status: "Posted",
        request_total_eur: 12345.67,
      },
    ],
  };
  await openPage();
  openTab("Scrap");
  expect(cellsOf(await screen.findByRole("table", { name: "Earlier scrap requests" }))).toEqual([
    ["Request", "Plant", "Date", "Quantity", "Status", "Request value (EUR)"],
    ["4711", "8200", "3 Nov 2025", "2", "Posted", "12,346"],
  ]);
  expect(screen.getByText("Value written off if scrapped: EUR 676,411.")).toBeTruthy();
  expect(screen.getByText("Request value is the total of the whole request.")).toBeTruthy();
});

test("edge: evidence is read once per route; the checks show while it loads", async () => {
  const sell = later<SellBackEvidence>();
  answers[SELL_PATH] = () => sell.promise;
  await openPage();
  openTab("Sell back to CM");
  expect(within(analysis()).getByText("Failed")).toBeTruthy();
  expect(within(analysis()).getByRole("status", { name: "Loading" })).toBeTruthy();

  openTab("Scrap");
  await screen.findByText("No earlier scrap request for this part.");
  await act(async () => sell.resolve(NOT_ON_LIST));
  expect(screen.queryByText("Not on the CM price list.")).toBeNull();
  openTab("Sell back to CM");
  expect(screen.getByText("Not on the CM price list.")).toBeTruthy();
  openTab("Rework");
  expect(screen.getByText("1183-709-01")).toBeTruthy();
  for (const path of [REWORK_PATH, SELL_PATH, SCRAP_PATH]) expect(countOf(path)).toBe(1);
});

test("edge: a failed analysis can be read again and is not kept", async () => {
  answers[SCRAP_PATH] = READ_ERROR;
  await openPage();
  openTab("Scrap");
  expect(await screen.findByText(EVIDENCE_ERROR_TEXT)).toBeTruthy();
  expect(within(analysis()).getByText("Failed")).toBeTruthy();
  click(button("Try again"));
  await waitFor(() => expect(countOf(SCRAP_PATH)).toBe(2));
  await screen.findByText(EVIDENCE_ERROR_TEXT);

  answers[SCRAP_PATH] = SCRAP;
  openTab("Rework");
  openTab("Scrap");
  expect(await screen.findByText("No earlier scrap request for this part.")).toBeTruthy();
  expect(countOf(SCRAP_PATH)).toBe(3);
});

test("edge: a failed option keeps its switch, so the user can go back", async () => {
  answers[`${REWORK_PATH}?all_targets=true`] = READ_ERROR;
  await openPage();
  click(button("All"));
  expect(await screen.findByText(EVIDENCE_ERROR_TEXT)).toBeTruthy();
  expect(screen.getByText("1183-709-01")).toBeTruthy();
  click(button("With demand"));
  expect(screen.queryByText(EVIDENCE_ERROR_TEXT)).toBeNull();
  expect(screen.getByRole("table", { name: "Other parts that use 1213-418-01" })).toBeTruthy();
});

// Decision form.

test("edge: the new route lists the other routes and starts empty", async () => {
  await openPage();
  expect(screen.queryByRole("combobox", { name: "New route" })).toBeNull();
  click(radio("Change route"));
  expect(optionsOf("New route")).toEqual([
    "Pick a route",
    "Sell back to CM",
    "Keep for future demand",
    "Scrap",
    "Sell back to vendor",
  ]);
  type("A good comment");
  expect(saveButton().disabled).toBe(true);
  choose("New route", "SELL_BACK_VENDOR");
  expect(saveButton().disabled).toBe(false);
  expect(screen.queryByRole("combobox", { name: "Rework target" })).toBeNull();
});

test("edge: the comment is trimmed, counted as typed, and checked for its length", async () => {
  await openPage();
  expect(comment().maxLength).toBe(1000);
  click(radio("Reject recommendation"));
  type("  no  ");
  expect(screen.getByText("6 / 1000")).toBeTruthy();
  expect(saveButton().disabled).toBe(true);
  type("  bad \n");
  expect(saveButton().disabled).toBe(false);
  type("x".repeat(1000));
  expect(screen.getByText("1000 / 1000")).toBeTruthy();
  expect(saveButton().disabled).toBe(false);
  type("  bad \n");
  click(saveButton());
  await screen.findByText("Decision saved");
  expect(body()).toEqual({
    me_decision: "REJECTED",
    final_route: null,
    selected_candidate_pn: null,
    comment: "bad",
    seen_recommended_route: "REWORK",
  });
});

test.each([
  ["  ", null],
  [" ok ", "ok"],
])("edge: accept with the comment '%s' sends %s", async (typed, sent) => {
  await openPage();
  click(radio("Accept recommendation"));
  type(typed);
  click(saveButton());
  await screen.findByText("Decision saved");
  expect(body()).toEqual({
    me_decision: "ACCEPTED",
    final_route: null,
    selected_candidate_pn: null,
    comment: sent,
    seen_recommended_route: "REWORK",
  });
});

test("edge: accepting a rework can name a target from the same evidence", async () => {
  await openPage();
  expect(screen.queryByRole("combobox", { name: "Rework target" })).toBeNull();
  click(radio("Accept recommendation"));
  expect(optionsOf("Rework target")).toHaveLength(10);
  expect(optionsOf("Rework target").slice(0, 2)).toEqual([
    "No target picked",
    "1210-288-01 INSTL 1210-288-01",
  ]);
  choose("Rework target", "1210-288-01");
  click(saveButton());
  await screen.findByText("Decision saved");
  expect(body()).toMatchObject({ me_decision: "ACCEPTED", selected_candidate_pn: "1210-288-01" });
  expect(countOf(REWORK_PATH)).toBe(1);
});

test("edge: a picked target is dropped when it no longer applies", async () => {
  await openPage();
  click(radio("Accept recommendation"));
  choose("Rework target", "1210-288-01");
  click(radio("Reject recommendation"));
  expect(screen.queryByRole("combobox", { name: "Rework target" })).toBeNull();
  click(radio("Accept recommendation"));
  expect(select("Rework target").value).toBe("");
});

test("edge: a change to rework loads the targets and lists only those with demand", async () => {
  answers[PART_PATH] = copyPart((part) => {
    part.recommendation.route = "SCRAP";
  });
  answers[REWORK_PATH] = READ_ERROR;
  await openPage();
  click(radio("Accept recommendation"));
  expect(screen.queryByRole("combobox", { name: "Rework target" })).toBeNull();
  click(radio("Change route"));
  expect(countOf(REWORK_PATH)).toBe(0);
  choose("New route", "REWORK");
  expect(optionsOf("Rework target")).toEqual(["No target picked"]);

  const retry = await screen.findByRole("button", { name: "Try again" });
  type("Rework is better");
  expect(saveButton().disabled).toBe(false);
  answers[REWORK_PATH] = {
    ...REWORK,
    targets: [target("1272-083-01", 0, null), target("1210-288-01", 9, 1)],
  };
  click(retry);
  await waitFor(() => expect(optionsOf("Rework target")).toHaveLength(2));
  choose("Rework target", "1210-288-01");
  click(saveButton());
  await screen.findByText("Decision saved");
  expect(body()).toMatchObject({
    me_decision: "MODIFIED",
    final_route: "REWORK",
    selected_candidate_pn: "1210-288-01",
    seen_recommended_route: "SCRAP",
  });
});

test("edge: another new route drops the picked target", async () => {
  answers[PART_PATH] = copyPart((part) => {
    part.recommendation.route = "SCRAP";
  });
  await openPage();
  click(radio("Change route"));
  choose("New route", "REWORK");
  await waitFor(() => expect(optionsOf("Rework target")).toHaveLength(10));
  choose("Rework target", "1210-288-01");
  expect(select("Rework target").value).toBe("1210-288-01");
  choose("New route", "SELL_BACK_CM");
  type("The CM takes it back");
  click(saveButton());
  await screen.findByText("Decision saved");
  expect(body()).toMatchObject({ final_route: "SELL_BACK_CM", selected_candidate_pn: null });
});

test.each([{ ctrlKey: true }, { metaKey: true }])(
  "edge: Enter with %o saves only a valid form",
  async (modifier) => {
    await openPage();
    const press = (init: object = {}) =>
      fireEvent.keyDown(comment(), { key: "Enter", ...modifier, ...init });
    press();
    click(radio("Accept recommendation"));
    fireEvent.keyDown(comment(), { key: "Enter" });
    // A key that is held down would save again after an error.
    press({ repeat: true });
    expect(postJsonMock).not.toHaveBeenCalled();
    press();
    expect(await screen.findByText("Decision saved")).toBeTruthy();
    expect(postJsonMock).toHaveBeenCalledTimes(1);
  },
);

test("edge: a running save cannot be started twice", async () => {
  const saved = later<unknown>();
  postJsonMock.mockReturnValue(saved.promise);
  await openPage();
  fillChange();
  // In one event batch, so that the page is not rendered in between.
  act(() => {
    fireEvent.keyDown(comment(), { key: "Enter", ctrlKey: true });
    fireEvent.keyDown(comment(), { key: "Enter", ctrlKey: true });
    fireEvent.click(saveButton());
  });
  expect(saveButton().disabled).toBe(true);
  fireEvent.keyDown(comment(), { key: "Enter", ctrlKey: true });
  expect(postJsonMock).toHaveBeenCalledTimes(1);
  await act(async () => saved.resolve({}));
  fireEvent.keyDown(comment(), { key: "Enter", ctrlKey: true });
  expect(postJsonMock).toHaveBeenCalledTimes(1);
});

test("edge: after a save the page stays, the form is empty and the history is new", async () => {
  await openPage();
  fillChange();
  const reload = later<PartResponse>();
  answers[PART_PATH] = () => reload.promise;
  answers[HISTORY_PATH] = { items: [{ ...ACCEPTED, comment: "From the second read" }] };
  click(saveButton());

  expect(await screen.findByText("From the second read")).toBeTruthy();
  expect(screen.getByText("Rule R1")).toBeTruthy();
  expect(screen.queryByRole("status", { name: "Loading" })).toBeNull();
  expect(comment().value).toBe("");
  expect(radio("Change route").checked).toBe(false);
  expect(saveButton().disabled).toBe(true);
  await act(async () =>
    reload.resolve(copyPart((part) => void (part.recommendation.review_status = "ACCEPTED"))),
  );
  expect(screen.queryByText("Open")).toBeNull();
  expect([countOf(PART_PATH), countOf(HISTORY_PATH), countOf(REWORK_PATH)]).toEqual([2, 2, 1]);
});

test("edge: the toast goes away by itself", async () => {
  await openPage();
  click(radio("Accept recommendation"));
  vi.useFakeTimers();
  await act(async () => click(saveButton()));
  const toast = screen.getByText("Decision saved");
  expect(toast.closest("[role=status]")).toBeTruthy();
  act(() => void vi.advanceTimersByTime(10_000));
  expect(screen.queryByText("Decision saved")).toBeNull();
});

test("edge: a failed second read keeps the data and the toast", async () => {
  await openPage();
  click(radio("Accept recommendation"));
  answers[PART_PATH] = READ_ERROR;
  answers[HISTORY_PATH] = READ_ERROR;
  click(saveButton());

  expect(await within(historySection()).findByText(HISTORY_ERROR_TEXT)).toBeTruthy();
  expect(screen.getByText("Decision saved")).toBeTruthy();
  expect(screen.getByText("Rule R1")).toBeTruthy();
  const line = screen.getByText("The part could not be read again. You see the earlier data.");
  answers[PART_PATH] = copyPart((part) => void (part.recommendation.rule_id = "R9"));
  click(
    within(line.closest<HTMLElement>("[role=alert]")!).getByRole("button", { name: "Try again" }),
  );
  expect(await screen.findByText("Rule R9")).toBeTruthy();
  expect(screen.queryByText(line.textContent!)).toBeNull();
  expect(postJsonMock).toHaveBeenCalledTimes(1);
});

test("edge: a read that a newer one has overtaken is dropped", async () => {
  const withRule = (rule: string) => copyPart((part) => void (part.recommendation.rule_id = rule));
  const first = later<PartResponse>();
  await openPage();
  answers[PART_PATH] = () => first.promise;
  click(radio("Accept recommendation"));
  click(saveButton());
  await waitFor(() => expect(countOf(PART_PATH)).toBe(2));
  answers[PART_PATH] = withRule("R3");
  click(radio("Accept recommendation"));
  click(saveButton());
  expect(await screen.findByText("Rule R3")).toBeTruthy();
  await act(async () => first.resolve(withRule("R2")));
  expect(screen.getByText("Rule R3")).toBeTruthy();
});

test("edge: evidence from before a reload is dropped", async () => {
  const old = later<ScrapEvidence>();
  postJsonMock.mockRejectedValueOnce(new ApiError(409, STALE_DETAIL));
  await openPage();
  answers[SCRAP_PATH] = () => old.promise;
  openTab("Scrap");
  click(radio("Accept recommendation"));
  click(saveButton());
  await screen.findByText(STALE_DETAIL);
  answers[SCRAP_PATH] = { ...SCRAP, note: "The new note" };
  click(button("Reload part"));
  await waitFor(() => expect(screen.queryByText(STALE_DETAIL)).toBeNull());
  openTab("Scrap");
  expect(await screen.findByText("The new note")).toBeTruthy();
  expect(countOf(SCRAP_PATH)).toBe(2);
  await act(async () => old.resolve({ ...SCRAP, note: "The old note" }));
  expect(screen.getByText("The new note")).toBeTruthy();
  expect(screen.queryByText("The old note")).toBeNull();
});

test("edge: Reload part opens the tab of the new recommendation", async () => {
  postJsonMock.mockRejectedValueOnce(new ApiError(409, STALE_DETAIL));
  await openPage();
  const isOpen = (label: string) => [
    screen.getByRole("tab", { name: label }).getAttribute("aria-selected"),
    card(label).getAttribute("aria-pressed"),
  ];
  openTab("Scrap");
  await screen.findByText("No earlier scrap request for this part.");
  click(radio("Accept recommendation"));
  click(saveButton());
  await screen.findByText(STALE_DETAIL);

  answers[PART_PATH] = READ_ERROR;
  click(button("Reload part"));
  await screen.findByText("The part could not be read again. You see the earlier data.");
  expect(isOpen("Scrap")).toEqual(["true", "true"]);

  answers[PART_PATH] = copyPart((part) => {
    part.recommendation.route = "SELL_BACK_CM";
  });
  click(button("Reload part"));
  expect(await screen.findByText("Recommendation: Sell back to CM")).toBeTruthy();
  expect(isOpen("Sell back to CM")).toEqual(["true", "true"]);
  expect(isOpen("Scrap")).toEqual(["false", "false"]);
  expect(await screen.findByText("Not on the CM price list.")).toBeTruthy();
});

test("edge: a choice does not move over to another recommendation", async () => {
  await openPage();
  click(radio("Accept recommendation"));
  const reload = later<PartResponse>();
  answers[PART_PATH] = () => reload.promise;
  click(saveButton());
  await screen.findByText("Decision saved");
  click(radio("Accept recommendation"));
  await act(async () =>
    reload.resolve(copyPart((part) => void (part.recommendation.route = "SCRAP"))),
  );
  expect(screen.getByText("Recommendation: Scrap")).toBeTruthy();
  expect(radio("Accept recommendation").checked).toBe(false);
  expect(saveButton().disabled).toBe(true);
});

test.each([0, 201, 500, 503])(
  "edge: after a %s it is unknown whether the row was stored",
  async (status) => {
    postJsonMock.mockRejectedValue(new ApiError(status, "Another text"));
    await openPage();
    fillChange();
    const reload = later<unknown>();
    answers[HISTORY_PATH] = () => reload.promise;
    click(saveButton());

    expect(await screen.findByText(UNKNOWN_TEXT)).toBeTruthy();
    // The old history would tell that nothing was stored, so the form waits for the new one.
    expect(saveButton().disabled).toBe(true);
    await act(async () => reload.resolve({ items: [{ ...ACCEPTED, comment: "It was stored" }] }));
    expect(screen.getByText("It was stored")).toBeTruthy();
    expect(screen.getByText(UNKNOWN_TEXT)).toBeTruthy();
    expect(comment().value).toBe("Supplier quote too high");
    expect(select("New route").value).toBe("SCRAP");
    expect(saveButton().disabled).toBe(false);
    expect(postJsonMock).toHaveBeenCalledTimes(1);
    expect(countOf(PART_PATH)).toBe(1);
    expect(screen.queryByText("Decision saved")).toBeNull();
  },
);

test.each([401, 403, 404, 422])(
  "edge: a %s shows its detail and keeps the form",
  async (status) => {
    postJsonMock.mockRejectedValueOnce(new ApiError(status, "The reason of the server."));
    await openPage();
    fillChange();
    click(saveButton());
    expect(await screen.findByText("The reason of the server.")).toBeTruthy();
    expect(comment().value).toBe("Supplier quote too high");
    expect(countOf(HISTORY_PATH)).toBe(1);

    click(saveButton());
    expect(await screen.findByText("Decision saved")).toBeTruthy();
    expect(screen.queryByText("The reason of the server.")).toBeNull();
  },
);

test("edge: Reload part reads everything again and keeps only the comment", async () => {
  postJsonMock.mockRejectedValueOnce(new ApiError(409, STALE_DETAIL));
  await openPage();
  fillChange();
  click(saveButton());
  await screen.findByText(STALE_DETAIL);
  expect(saveButton().disabled).toBe(true);

  answers[PART_PATH] = READ_ERROR;
  click(button("Reload part"));
  await screen.findByText("The part could not be read again. You see the earlier data.");
  expect(screen.getByText(STALE_DETAIL)).toBeTruthy();
  expect(saveButton().disabled).toBe(true);
  fireEvent.keyDown(comment(), { key: "Enter", ctrlKey: true });
  expect(postJsonMock).toHaveBeenCalledTimes(1);
  expect(countOf(REWORK_PATH)).toBe(1);

  // The same route again: the choice is cleared because of the reload, not of the route.
  answers[PART_PATH] = copyPart((part) => void (part.recommendation.rule_id = "R9"));
  answers[HISTORY_PATH] = { items: [ACCEPTED] };
  click(button("Reload part"));
  expect(await screen.findByText("Rule R9")).toBeTruthy();
  expect(await screen.findByText("Matches the rework list")).toBeTruthy();
  await waitFor(() => expect(screen.queryByText(STALE_DETAIL)).toBeNull());
  expect(comment().value).toBe("Supplier quote too high");
  expect(radio("Change route").checked).toBe(false);
  await waitFor(() => expect(countOf(REWORK_PATH)).toBe(2));
  click(radio("Change route"));
  expect(select("New route").value).toBe("");
  choose("New route", "SCRAP");
  expect(saveButton().disabled).toBe(false);
});

// Decision history.

test("edge: the history shows each kind of decision", async () => {
  answers[HISTORY_PATH] = {
    items: [
      {
        ...ACCEPTED,
        decision_id: "d-3",
        me_decision: "REJECTED",
        final_route: null,
        comment: "Line 1\nLine 2",
      },
      {
        ...ACCEPTED,
        decision_id: "d-2",
        me_decision: "MODIFIED",
        final_route: "SELL_BACK_VENDOR",
        comment: null,
      },
      { ...ACCEPTED, selected_candidate_pn: "1210-288-01" },
    ],
  };
  await openPage();
  const [rejected, changed, accepted] = within(historySection()).getAllByRole("listitem");
  expect(within(rejected).getByText("Rejected")).toBeTruthy();
  expect(within(rejected).getByText("Rejected, no replacement route")).toBeTruthy();
  expect(rejected.textContent).not.toContain("→");
  expect(within(rejected).getByText(/Line 1/).className).toContain("whitespace-pre-wrap");
  expect(within(changed).getByText("Changed")).toBeTruthy();
  expect(within(changed).getByText("Rework → Sell back to vendor")).toBeTruthy();
  expect(within(accepted).getByText("Accepted")).toBeTruthy();
  expect(within(accepted).getByText("Rework → Rework")).toBeTruthy();
  expect(within(accepted).getByText("Rework target: 1210-288-01")).toBeTruthy();
  expect(within(accepted).getByText("10 Dec 2026 09:30")).toBeTruthy();
  expect(within(accepted).getByText("me.test@example.com")).toBeTruthy();
  expect(screen.getAllByText(/^Rework target:/)).toHaveLength(1);
});

test.each([
  ["2026-12-31T16:05:00", "01 Jan 2027 00:05"],
  ["2026-12-31 15:59:59.123456", "31 Dec 2026 23:59"],
  ["2026-09-05 00:00:00", "05 Sep 2026 08:00"],
  ["2026-09-05T00:00:00.5", "05 Sep 2026 08:00"],
  ["unknown", "unknown"],
])("edge: the UTC time %s shows as %s in Singapore", (utc, expected) => {
  expect(formatSingaporeTime(utc)).toBe(expected);
});
