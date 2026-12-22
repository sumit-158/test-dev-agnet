import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { ApiError, getJson } from "../api";
import type { WorklistItem, WorklistPage as WorklistAnswer, WorklistSummary } from "../types";
import { PAGE_SIZE, SEARCH_DEBOUNCE_MS, WorklistPage } from "./WorklistPage";

vi.mock("../api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api")>()),
  getJson: vi.fn(),
}));

const getJsonMock = vi.mocked(getJson);

const SUMMARY: WorklistSummary = {
  parts_total: 963,
  excess_eur_total: 43456747,
  reviewed_parts: 0,
  routes: [
    { route: "REWORK", parts: 16, excess_eur: 1877786 },
    { route: "SELL_BACK_CM", parts: 30, excess_eur: 1371405 },
    { route: "KEEP_FUTURE_DEMAND", parts: 369, excess_eur: 15832114 },
    { route: "SCRAP", parts: 548, excess_eur: 24375442 },
  ],
  sources: [{ name: "LE report", date: "2026-04-30" }],
};

const REWORK_ITEM: WorklistItem = {
  plant: "8200",
  material: "1300-337-01",
  material_desc: "INSTL-GP 2HCL/3ETCH/1DEP/2DOP",
  stock_qty: 7,
  excess_value_eur: 676411.45,
  recommended_route: "REWORK",
  rework_possible: true,
  sell_back_possible: false,
  keep_possible: true,
  scrap_possible: true,
  bu_disposition: "Rework",
  bu_agrees: true,
  review_status: "OPEN",
  has_data_gap: false,
};

const SCRAP_ITEM: WorklistItem = {
  ...REWORK_ITEM,
  material: "1239-158-01",
  material_desc: "ASSY-VALVE BLOCK",
  stock_qty: 12,
  excess_value_eur: 594145.62,
  recommended_route: "SCRAP",
  rework_possible: false,
  keep_possible: false,
  bu_disposition: "Sell to CM",
  bu_agrees: false,
};

const ERROR_TEXT = "The worklist could not be loaded. Try again.";
const EMPTY_TEXT = "No parts match these filters.";
const SUMMARY_PATH = "/api/worklist/summary";
const LIST_START = "/api/worklist?";
const DEFAULT_LIST_PATH = "/api/worklist?sort=excess&dir=desc&page=1&page_size=50";
const READ_ERROR = new ApiError(503, "The data could not be read. Try again.");

function listAnswer(items: WorklistItem[], total = items.length): WorklistAnswer {
  return { total, page: 1, page_size: 50, items };
}

/** Answer the summary with the fixture and every list request with `list`. */
function mockApi(list: (path: string) => unknown = () => listAnswer([REWORK_ITEM, SCRAP_ITEM])) {
  getJsonMock.mockImplementation(async (path) => (path === SUMMARY_PATH ? SUMMARY : list(path)));
}

function renderPage(address = "/") {
  window.history.replaceState(null, "", address);
  return render(
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <Routes>
        <Route path="/" element={<WorklistPage />} />
        <Route path="*" element={<p>Another page</p>} />
      </Routes>
    </BrowserRouter>,
  );
}

const listPaths = () =>
  getJsonMock.mock.calls.map(([path]) => path).filter((path) => path.startsWith(LIST_START));
const lastListPath = () => listPaths().at(-1);

const card = (label: string): HTMLElement =>
  screen.getByRole("button", { name: new RegExp(`^${label}.*parts`) });
const bar = (label: string): HTMLElement =>
  within(screen.getByRole("group", { name: "Excess value by recommended route" })).getByRole(
    "button",
    { name: new RegExp(`^${label}`) },
  );
const searchBox = (): HTMLInputElement => screen.getByLabelText("Search part or description");
const button = (name: string): HTMLButtonElement => screen.getByRole("button", { name });

/** The body row of a part, once it is on the screen. */
async function findRow(material: string): Promise<HTMLElement> {
  const link = await screen.findByRole("link", { name: material });
  return link.closest("tr")!;
}

beforeEach(() => {
  getJsonMock.mockReset();
  mockApi();
});

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
});

test("WorklistPage: summary cards", async () => {
  renderPage();

  expect(await screen.findByText("EUR 43,456,747")).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Risk inventory worklist" })).toBeTruthy();
  expect(screen.getByText("Excess value at risk")).toBeTruthy();
  expect(screen.getByText("963 parts")).toBeTruthy();
  expect(within(card("Rework")).getByText("16 parts")).toBeTruthy();
  expect(within(card("Rework")).getByText("EUR 1,877,786")).toBeTruthy();
  expect(screen.getByText("Reviewed")).toBeTruthy();
  expect(screen.getByText("0 of 963 parts")).toBeTruthy();
  const cards = screen.getAllByRole("button", { name: /\d parts/ });
  expect(cards.map((element) => element.textContent)).toEqual([
    expect.stringContaining("Rework"),
    expect.stringContaining("Sell back to CM"),
    expect.stringContaining("Keep for future demand"),
    expect.stringContaining("Scrap"),
  ]);
  expect(getJsonMock.mock.calls.map(([path]) => path)).toEqual([SUMMARY_PATH, DEFAULT_LIST_PATH]);
});

test("WorklistPage: route filter toggles", async () => {
  renderPage("/?page=3");
  await findRow("1300-337-01");
  expect(card("Rework").getAttribute("aria-pressed")).toBe("false");

  fireEvent.click(card("Rework"));
  await waitFor(() => expect(lastListPath()).toContain("route=REWORK"));
  expect(lastListPath()).toContain("page=1&");
  expect(window.location.search).toBe("?route=REWORK");
  expect(card("Rework").getAttribute("aria-pressed")).toBe("true");
  expect(card("Rework").className).toContain("outline-2 outline-asm-blue");
  expect(bar("Rework").getAttribute("aria-pressed")).toBe("true");
  expect(card("Scrap").getAttribute("aria-pressed")).toBe("false");

  fireEvent.click(card("Rework"));
  await waitFor(() => expect(lastListPath()).not.toContain("route="));
  expect(window.location.search).toBe("");
  expect(card("Rework").getAttribute("aria-pressed")).toBe("false");
});

test("WorklistPage: rows", async () => {
  renderPage();

  const first = within(await findRow("1300-337-01"));
  expect(first.getAllByRole("cell").map((cell) => cell.textContent)).toEqual([
    "8200",
    "1300-337-01",
    "INSTL-GP 2HCL/3ETCH/1DEP/2DOP",
    "7",
    "676,411",
    "Rework",
    expect.stringContaining("R"),
    "ReworkAgrees",
    "Open",
  ]);
  expect(first.getByText("Agrees")).toBeTruthy();
  expect(first.getByText("Open")).toBeTruthy();
  const second = within(await findRow("1239-158-01"));
  expect(second.getByText("Differs")).toBeTruthy();
  expect(second.getByText("Sell to CM")).toBeTruthy();
  expect(screen.getAllByRole("columnheader").map((header) => header.textContent)).toEqual([
    "Plant",
    "Part",
    "Description",
    "Stock",
    "Excess value (EUR)",
    "Recommended",
    "Possible routes",
    "BU label",
    "Status",
  ]);
});

test("WorklistPage: sort", async () => {
  renderPage();
  await findRow("1300-337-01");
  const header = (name: string) => screen.getByRole("columnheader", { name });
  expect(header("Excess value (EUR)").getAttribute("aria-sort")).toBe("descending");

  fireEvent.click(button("Stock"));
  await waitFor(() => expect(lastListPath()).toContain("sort=stock&dir=desc"));
  await findRow("1300-337-01");
  expect(header("Stock").getAttribute("aria-sort")).toBe("descending");
  expect(header("Excess value (EUR)").getAttribute("aria-sort")).toBe("none");

  fireEvent.click(button("Stock"));
  await waitFor(() => expect(lastListPath()).toContain("sort=stock&dir=asc"));
  await findRow("1300-337-01");
  expect(header("Stock").getAttribute("aria-sort")).toBe("ascending");

  fireEvent.click(button("Part"));
  await waitFor(() => expect(lastListPath()).toContain("sort=part&dir=asc"));
});

test("WorklistPage: empty", async () => {
  mockApi(() => listAnswer([]));
  renderPage();

  expect(await screen.findByText(EMPTY_TEXT)).toBeTruthy();
  expect(button("Clear filters")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
});

test("WorklistPage: row opens part", async () => {
  renderPage();

  fireEvent.click(within(await findRow("1300-337-01")).getByText("676,411"));

  await waitFor(() => expect(window.location.pathname).toBe("/parts/8200/1300-337-01"));
});

test("WorklistPage: error", async () => {
  getJsonMock.mockRejectedValue(READ_ERROR);
  renderPage();

  expect(await screen.findByText(ERROR_TEXT)).toBeTruthy();
  expect(button("Try again")).toBeTruthy();
});

test("edge: a part number with a slash stays one part of the address", async () => {
  mockApi(() => listAnswer([{ ...REWORK_ITEM, plant: "2900", material: "5TM0415/60" }]));
  renderPage();

  const row = await findRow("5TM0415/60");
  const link: HTMLElement = within(row).getByRole("link");
  expect(link.getAttribute("href")).toBe("/parts/2900/5TM0415%2F60");
  fireEvent.click(within(row).getByText("7"));
  await waitFor(() => expect(window.location.pathname).toBe("/parts/2900/5TM0415%2F60"));
});

test("edge: a part number that looks like an address stays inside the app", async () => {
  mockApi(() => listAnswer([{ ...REWORK_ITEM, plant: "..", material: "//example.com" }]));
  renderPage();

  const row = await findRow("//example.com");
  fireEvent.click(within(row).getByText("7"));
  await screen.findByText("Another page");
  expect(window.location.host).toBe("localhost:3000");
  expect(window.location.pathname).toContain("%2F%2Fexample.com");
});

test("edge: the back button returns to the list before the filter", async () => {
  renderPage();
  await findRow("1300-337-01");
  fireEvent.change(screen.getByLabelText("Status"), { target: { value: "OPEN" } });
  await waitFor(() => expect(window.location.search).toBe("?status=OPEN"));
  await findRow("1300-337-01");

  act(() => window.history.back());

  await waitFor(() => expect(window.location.search).toBe(""));
  await waitFor(() => expect(listPaths()).toHaveLength(3));
  expect(lastListPath()).toBe(DEFAULT_LIST_PATH);
  expect((screen.getByLabelText("Status") as HTMLSelectElement).value).toBe("");
});

test("edge: the back button also restores the search box", async () => {
  renderPage("/?q=valve");
  await findRow("1300-337-01");
  expect(searchBox().value).toBe("valve");
  fireEvent.click(button("Clear filters"));
  await waitFor(() => expect(window.location.search).toBe(""));
  expect(searchBox().value).toBe("");

  act(() => window.history.back());

  await waitFor(() => expect(searchBox().value).toBe("valve"));
  await waitFor(() => expect(lastListPath()).toContain("q=valve"));
});

test("edge: the plant and route filters reach the request and the address", async () => {
  renderPage();
  await findRow("1300-337-01");
  fireEvent.change(screen.getByLabelText("Plant"), { target: { value: "2900" } });
  await waitFor(() => expect(lastListPath()).toContain("plant=2900"));
  fireEvent.change(screen.getByLabelText("Route"), { target: { value: "SCRAP" } });
  await waitFor(() => expect(lastListPath()).toContain("plant=2900&route=SCRAP"));
  expect(window.location.search).toBe("?plant=2900&route=SCRAP");
  expect(card("Scrap").getAttribute("aria-pressed")).toBe("true");
});

test("edge: unknown values in the address count as not set", async () => {
  renderPage("/?plant=9999&route=constructor&status=open&sort=toString&dir=up&page=-2");
  await findRow("1300-337-01");

  expect(listPaths()).toEqual([DEFAULT_LIST_PATH]);
  expect((screen.getByLabelText("Plant") as HTMLSelectElement).value).toBe("");
  expect(screen.queryByRole("button", { name: "Clear filters" })).toBeNull();
});

test.each(["0", "1.5", "abc", "", "1e3", "99999999999999999999"])(
  "edge: the page number %j counts as page 1",
  async (page) => {
    renderPage(`/?page=${page}`);
    await findRow("1300-337-01");

    expect(listPaths()).toEqual([DEFAULT_LIST_PATH]);
  },
);

test("edge: a search text in the address is cut to 60 characters", async () => {
  renderPage(`/?q=${"a".repeat(70)}`);
  await findRow("1300-337-01");

  expect(new URLSearchParams(lastListPath()!.split("?")[1]).get("q")).toBe("a".repeat(60));
  expect(searchBox().maxLength).toBe(60);
});

test("edge: a page beyond the end goes to page 1 without a history entry", async () => {
  mockApi((path) => listAnswer(path.includes("page=99&") ? [] : [REWORK_ITEM], 963));
  renderPage("/?route=SCRAP&page=99");
  const entries = window.history.length;

  await findRow("1300-337-01");
  expect(lastListPath()).toContain("route=SCRAP&sort=excess&dir=desc&page=1&");
  expect(window.location.search).toBe("?route=SCRAP");
  expect(window.history.length).toBe(entries);
  expect(screen.queryByText(EMPTY_TEXT)).toBeNull();
});

test("edge: the search waits until the user stops typing and keeps the text", async () => {
  vi.useFakeTimers();
  renderPage("/?page=2");
  await act(() => vi.advanceTimersByTimeAsync(0));
  const entries = window.history.length;
  expect(SEARCH_DEBOUNCE_MS).toBe(300);

  fireEvent.change(searchBox(), { target: { value: "val" } });
  await act(() => vi.advanceTimersByTimeAsync(200));
  fireEvent.change(searchBox(), { target: { value: "valve " } });
  await act(() => vi.advanceTimersByTimeAsync(299));
  expect(listPaths()).toHaveLength(1);

  getJsonMock.mockReturnValue(new Promise(() => {}));
  await act(() => vi.advanceTimersByTimeAsync(1));
  expect(listPaths()).toHaveLength(2);
  expect(lastListPath()).toBe("/api/worklist?q=valve&sort=excess&dir=desc&page=1&page_size=50");
  expect(window.location.search).toBe("?q=valve");
  expect(window.history.length).toBe(entries);
  expect(searchBox().value).toBe("valve ");
});

test("edge: a filter click takes along the text that is still being typed", async () => {
  vi.useFakeTimers();
  renderPage();
  await act(() => vi.advanceTimersByTimeAsync(0));

  fireEvent.change(searchBox(), { target: { value: "valve" } });
  fireEvent.click(card("Scrap"));
  await act(() => vi.advanceTimersByTimeAsync(1000));

  expect(listPaths()).toHaveLength(2);
  expect(window.location.search).toBe("?route=SCRAP&q=valve");
  expect(searchBox().value).toBe("valve");
});

test("edge: an answer that comes too late is ignored", async () => {
  const answers = new Map<string, (answer: WorklistAnswer) => void>();
  mockApi((path) => new Promise((resolve) => answers.set(path, resolve)));
  renderPage();
  await waitFor(() => expect(answers.size).toBe(1));
  await screen.findByText("963 parts");
  fireEvent.click(card("Scrap"));
  await waitFor(() => expect(answers.size).toBe(2));

  await act(async () => answers.get(lastListPath()!)!(listAnswer([SCRAP_ITEM])));
  await act(async () => answers.get(DEFAULT_LIST_PATH)!(listAnswer([REWORK_ITEM])));

  expect(screen.getByText("1239-158-01")).toBeTruthy();
  expect(screen.queryByText("1300-337-01")).toBeNull();
});

test("edge: the summary stays and grey bars show while a new list loads", async () => {
  renderPage();
  await findRow("1300-337-01");
  mockApi(() => new Promise(() => {}));
  fireEvent.click(bar("Scrap"));

  const loading = await screen.findByRole("status", { name: "Loading" });
  expect(loading.children).toHaveLength(8);
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.getByText("EUR 43,456,747")).toBeTruthy();
  expect(getJsonMock.mock.calls.filter(([path]) => path === SUMMARY_PATH)).toHaveLength(1);
});

test("edge: clear filters keeps the sort and empties the box at once", async () => {
  mockApi(() => listAnswer([]));
  renderPage("/?plant=8200&route=SCRAP&status=OPEN&q=valve&sort=stock&dir=asc&page=2");
  await screen.findByText(EMPTY_TEXT);
  expect(screen.getAllByRole("button", { name: "Clear filters" })).toHaveLength(2);

  fireEvent.click(screen.getAllByRole("button", { name: "Clear filters" })[0]);

  expect(searchBox().value).toBe("");
  await waitFor(() => expect(window.location.search).toBe("?sort=stock&dir=asc"));
  expect(lastListPath()).toBe("/api/worklist?sort=stock&dir=asc&page=1&page_size=50");
});

test("edge: missing values, no BU decision and a data gap", async () => {
  mockApi(() =>
    listAnswer([
      {
        ...REWORK_ITEM,
        material_desc: null,
        bu_disposition: null,
        bu_agrees: null,
        has_data_gap: true,
      },
    ]),
  );
  renderPage();

  const row = await findRow("1300-337-01");
  const cells = within(row).getAllByRole("cell");
  expect(cells[2].textContent).toBe("–");
  expect(cells[5].textContent).toBe("ReworkDemand data missing");
  expect(cells[7].textContent).toBe("n/aNot decided");
  expect(row.textContent).not.toContain("null");
  expect(row.querySelector(".chip-warn")?.textContent).toBe("Demand data missing");
});

test("edge: each status has its own chip", async () => {
  mockApi(() =>
    listAnswer([
      { ...REWORK_ITEM, material: "A-1", review_status: "ACCEPTED" },
      { ...REWORK_ITEM, material: "A-2", review_status: "CHANGED" },
      { ...REWORK_ITEM, material: "A-3", review_status: "REJECTED" },
    ]),
  );
  renderPage();

  const statusChip = async (material: string) => {
    const chip = (await findRow(material)).lastElementChild!.firstElementChild!;
    return [chip.textContent, /chip-\w+/.exec(chip.className)?.[0]];
  };
  expect(await statusChip("A-1")).toEqual(["Accepted", "chip-ok"]);
  expect(await statusChip("A-2")).toEqual(["Changed", "chip-warn"]);
  expect(await statusChip("A-3")).toEqual(["Rejected", "chip-err"]);
});

test("edge: the possible routes are readable without the fill colour", async () => {
  renderPage();

  const marks = within(await findRow("1300-337-01")).getAllByRole("listitem");
  expect(marks.map((mark) => [mark.title, mark.textContent])).toEqual([
    ["Rework", "RRework: possible"],
    ["Sell back to CM", "SSell back to CM: not possible"],
    ["Keep for future demand", "KKeep for future demand: possible"],
    ["Scrap", "XScrap: possible"],
  ]);
  expect(marks[0].className).toContain("bg-asm-blue");
  expect(marks[1].className).not.toContain("bg-asm-blue");
});

test("edge: a long description is cut and keeps its full text in the title", async () => {
  const text = "D".repeat(60);
  mockApi(() => listAnswer([{ ...REWORK_ITEM, material_desc: text }]));
  renderPage();

  const cell: HTMLElement = await screen.findByText(text);
  expect(cell.title).toBe(text);
  expect(cell.className).toContain("truncate");
});

test("edge: the pager stops at the first and the last page", async () => {
  mockApi(() => listAnswer([REWORK_ITEM], 101));
  renderPage();
  expect(PAGE_SIZE).toBe(50);
  expect(await screen.findByText("Page 1 of 3")).toBeTruthy();
  expect(button("Previous").disabled).toBe(true);

  fireEvent.click(button("Next"));
  expect(await screen.findByText("Page 2 of 3")).toBeTruthy();
  expect(lastListPath()).toContain("page=2&page_size=50");
  expect(button("Previous").disabled).toBe(false);
  fireEvent.click(button("Next"));
  expect(await screen.findByText("Page 3 of 3")).toBeTruthy();
  expect(button("Next").disabled).toBe(true);
  expect(window.location.search).toBe("?page=3");

  fireEvent.click(button("Previous"));
  expect(await screen.findByText("Page 2 of 3")).toBeTruthy();
});

test("edge: exactly 50 parts are one page", async () => {
  mockApi(() => listAnswer([REWORK_ITEM], 50));
  renderPage();

  expect(await screen.findByText("Page 1 of 1")).toBeTruthy();
  expect(button("Next").disabled).toBe(true);
});

test.each([401, 403])("edge: a %i from the list shows the detail of the denial", async (status) => {
  mockApi(() => Promise.reject(new ApiError(status, "You do not have access to this app.")));
  renderPage();

  expect(await screen.findByText("No access")).toBeTruthy();
  expect(screen.getByText("You do not have access to this app.")).toBeTruthy();
  expect(screen.queryByText(ERROR_TEXT)).toBeNull();
});

test("edge: a 403 from the summary shows the detail of the denial", async () => {
  getJsonMock.mockImplementation(async (path) => {
    if (path === SUMMARY_PATH) throw new ApiError(403, "You do not have access to this app.");
    return listAnswer([REWORK_ITEM]);
  });
  renderPage();

  expect(await screen.findByText("No access")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
});

test("edge: try again repeats only the request that failed", async () => {
  mockApi(() => Promise.reject(READ_ERROR));
  renderPage();
  await screen.findByText(ERROR_TEXT);
  expect(screen.getByText("EUR 43,456,747")).toBeTruthy();

  mockApi();
  fireEvent.click(button("Try again"));

  await findRow("1300-337-01");
  expect(screen.queryByText(ERROR_TEXT)).toBeNull();
  expect(getJsonMock.mock.calls.map(([path]) => path)).toEqual([
    SUMMARY_PATH,
    DEFAULT_LIST_PATH,
    DEFAULT_LIST_PATH,
  ]);
});

test("edge: a failed summary shows the error once and can be repeated", async () => {
  getJsonMock.mockImplementation(async (path) => {
    if (path === SUMMARY_PATH) throw READ_ERROR;
    return listAnswer([REWORK_ITEM]);
  });
  renderPage();
  await screen.findByText(ERROR_TEXT);

  mockApi();
  fireEvent.click(button("Try again"));

  expect(await screen.findByText("EUR 43,456,747")).toBeTruthy();
  await findRow("1300-337-01");
  expect(listPaths()).toHaveLength(1);
});

test("edge: enter on the focused row opens the part, other keys do not", async () => {
  renderPage();
  const row = await findRow("1300-337-01");
  expect(row.tabIndex).toBe(0);
  expect(row.getAttribute("role")).toBeNull();

  fireEvent.keyDown(row, { key: "a" });
  expect(window.location.pathname).toBe("/");
  fireEvent.keyDown(row, { key: "Enter" });
  await waitFor(() => expect(window.location.pathname).toBe("/parts/8200/1300-337-01"));
});

test("edge: the part link adds one history entry, not two", async () => {
  renderPage();
  const row = await findRow("1300-337-01");
  const entries = window.history.length;

  const link = within(row).getByRole("link");
  fireEvent.keyDown(link, { key: "Enter" });
  fireEvent.click(link);
  await waitFor(() => expect(window.location.pathname).toBe("/parts/8200/1300-337-01"));
  expect(window.history.length).toBe(entries + 1);
});

test.each([{ ctrlKey: true }, { metaKey: true }, { shiftKey: true }])(
  "edge: a row click with %j stays on the page",
  async (modifier) => {
    renderPage();
    fireEvent.click(within(await findRow("1300-337-01")).getByText("676,411"), modifier);

    expect(window.location.pathname).toBe("/");
  },
);

test("edge: selecting text in a row does not open the part", async () => {
  renderPage();
  const cell = within(await findRow("1300-337-01")).getByText("676,411");
  window.getSelection()!.selectAllChildren(cell);
  fireEvent.click(cell);
  expect(window.location.pathname).toBe("/");

  window.getSelection()!.removeAllRanges();
  fireEvent.click(cell);
  await waitFor(() => expect(window.location.pathname).toBe("/parts/8200/1300-337-01"));
});

test("edge: bar lengths follow the value and an empty route stays clickable", async () => {
  const routes = SUMMARY.routes.map((entry) => ({ ...entry }));
  routes[0].excess_eur = 1;
  routes[1] = { route: "SELL_BACK_CM", parts: 0, excess_eur: 0 };
  getJsonMock.mockImplementation(async (path) =>
    path === SUMMARY_PATH ? { ...SUMMARY, routes } : listAnswer([]),
  );
  renderPage();
  await screen.findByText("EUR 43,456,747");

  const width = (label: string) => bar(label).querySelector<HTMLElement>("[style]")!.style.width;
  expect(width("Scrap")).toBe("100%");
  expect(parseFloat(width("Keep for future demand"))).toBeCloseTo(64.95, 2);
  expect(width("Rework")).toBe("2%");
  expect(width("Sell back to CM")).toBe("0%");
  expect(within(card("Sell back to CM")).getByText("0 parts")).toBeTruthy();
  expect(within(card("Sell back to CM")).getByText("EUR 0")).toBeTruthy();
  fireEvent.click(card("Sell back to CM"));
  await waitFor(() => expect(lastListPath()).toContain("route=SELL_BACK_CM"));
});

test("edge: the data dates are collapsed under the summary", async () => {
  renderPage();

  const section = (await screen.findByText("Data dates")).closest("details")!;
  expect(section.open).toBe(false);
  expect(within(section).getByText("LE report")).toBeTruthy();
  expect(within(section).getByText("30 Apr 2026")).toBeTruthy();
});
