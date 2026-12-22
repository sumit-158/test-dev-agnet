import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { type ReactNode, StrictMode } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { beforeEach, expect, test, vi } from "vitest";

import { ApiError, getJson } from "../api";
import type { DifferenceItem, Progress } from "../types";
import { ProgressPage } from "./ProgressPage";

vi.mock("../api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../api")>()),
  getJson: vi.fn(),
}));

const getJsonMock = vi.mocked(getJson);

const DIFFERENCE: DifferenceItem = {
  plant: "8200",
  material: "1089-829-06",
  material_desc: "ASSY-EMERALD G0 V6.0",
  excess_value_eur: 1004814.28,
  recommended_route: "SCRAP",
  bu_disposition: "Opportunity for Future Demand",
  review_status: "OPEN",
  final_route: null,
  kinds: ["RECOMMENDATION_DIFFERS_FROM_BU"],
};

const PROGRESS: Progress = {
  parts_total: 963,
  reviewed: 0,
  open: 963,
  accepted: 0,
  changed: 0,
  rejected: 0,
  agreement: { parts_with_bu_label: 610, parts_agree: 283, share: 0.464 },
  excess_by_route: [{ route: "REWORK", parts: 16, excess_eur: 1877786, reviewed_parts: 0 }],
  differences_total: 1,
  differences: [DIFFERENCE],
};

const ERROR_TEXT = "The progress could not be loaded. Try again.";
const EMPTY_TEXT = "No part differs yet.";
const READ_ERROR = new ApiError(503, "The data could not be read. Try again.");

const progressPath = (limit: number) => `/api/progress?limit=${limit}`;
const requests = () => getJsonMock.mock.calls.map(([path]) => path);

/** An answer with `count` made-up parts of `total`. */
function manyParts(count: number, total: number): Progress {
  const differences = Array.from({ length: count }, (_, index) => ({
    ...DIFFERENCE,
    material: `PART-${index + 1}`,
  }));
  return { ...PROGRESS, differences, differences_total: total };
}

/** Answer as the API does: as many of `total` parts as the limit allows. */
function mockParts(total: number) {
  getJsonMock.mockImplementation(async (path) =>
    manyParts(Math.min(Number(path.split("=")[1]), total), total),
  );
}

function mockProgress(patch: Partial<Progress>) {
  getJsonMock.mockResolvedValue({ ...PROGRESS, ...patch });
}

function mockDifference(patch: Partial<DifferenceItem>) {
  mockProgress({ differences: [{ ...DIFFERENCE, ...patch }] });
}

/** A request whose answer the test gives by hand. */
function deferNext() {
  let resolve!: (answer: Progress) => void;
  let reject!: (error: ApiError) => void;
  getJsonMock.mockReturnValueOnce(
    new Promise((onResolve, onReject) => {
      resolve = onResolve;
      reject = onReject;
    }),
  );
  return {
    resolve: (answer: Progress) => act(async () => resolve(answer)),
    reject: (error: ApiError) => act(async () => reject(error)),
  };
}

function renderPage(wrapper?: (props: { children: ReactNode }) => ReactNode) {
  return render(
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <Routes>
        <Route path="/progress" element={<ProgressPage />} />
        <Route path="*" element={<p>Another page</p>} />
      </Routes>
    </BrowserRouter>,
    { wrapper },
  );
}

/** The card with this label. */
const card = (label: string) =>
  within(screen.getByText(label, { selector: "dt" }).parentElement!);
const button = (name: string): HTMLButtonElement => screen.getByRole("button", { name });
const showMore = () => button("Show 50 more");
const partRows = () => screen.getAllByRole("row").slice(1);

/** The body row of a part, once it is on the screen. */
async function findRow(material: string): Promise<HTMLElement> {
  const link = await screen.findByRole("link", { name: material });
  return link.closest("tr")!;
}

async function findCells(material = DIFFERENCE.material): Promise<HTMLElement[]> {
  return within(await findRow(material)).getAllByRole("cell");
}

beforeEach(() => {
  getJsonMock.mockReset();
  getJsonMock.mockResolvedValue(PROGRESS);
  window.history.replaceState(null, "", "/progress");
});

test("ProgressPage: cards", async () => {
  renderPage();

  expect(await screen.findByText("0 of 963 parts")).toBeTruthy();
  expect(card("Reviewed").getByText("0 of 963 parts")).toBeTruthy();
  expect(card("Open").getByText("963")).toBeTruthy();
  expect(card("Accepted").getByText("0")).toBeTruthy();
  expect(card("Changed").getByText("0")).toBeTruthy();
  expect(card("Rejected").getByText("0")).toBeTruthy();
  expect(requests()).toEqual([progressPath(50)]);
});

test("ProgressPage: agreement", async () => {
  renderPage();

  expect(await screen.findByText("283 of 610 parts (46.4%)")).toBeTruthy();
  expect(
    screen.getByText(
      "Recommendation compared with the BU label, parts with a decided label only.",
    ),
  ).toBeTruthy();
  expect(screen.queryByText("No decided BU label")).toBeNull();
});

test("ProgressPage: no bu label", async () => {
  mockProgress({ agreement: { parts_with_bu_label: 0, parts_agree: 0, share: null } });
  renderPage();

  expect(await screen.findByText("No decided BU label")).toBeTruthy();
  expect(screen.queryByText(/0 of 0/)).toBeNull();
});

test("ProgressPage: difference row", async () => {
  renderPage();

  const cells = await findCells();
  expect(cells.map((cell) => cell.textContent)).toEqual([
    "1089-829-06",
    "ASSY-EMERALD G0 V6.0",
    "1,004,814",
    "Scrap",
    "Opportunity for Future Demand",
    "Open",
    "Recommendation differs from BU",
  ]);
  expect(cells[6].querySelectorAll(".chip-warn")).toHaveLength(1);
  expect(screen.getAllByRole("columnheader").map((header) => header.textContent)).toEqual([
    "Part",
    "Description",
    "Excess value (EUR)",
    "Recommended",
    "BU label",
    "ME decision",
    "Difference",
  ]);
});

test("ProgressPage: row opens part", async () => {
  renderPage();

  fireEvent.click(within(await findRow("1089-829-06")).getByText("1,004,814"));

  await waitFor(() => expect(window.location.pathname).toBe("/parts/8200/1089-829-06"));
});

test("ProgressPage: show more", async () => {
  mockParts(327);
  renderPage();
  expect(await screen.findByText("Showing 50 of 327")).toBeTruthy();

  fireEvent.click(showMore());

  expect(await screen.findByText("Showing 100 of 327")).toBeTruthy();
  expect(requests()).toEqual([progressPath(50), progressPath(100)]);
  expect(partRows()).toHaveLength(100);
});

test("ProgressPage: error", async () => {
  getJsonMock.mockRejectedValue(READ_ERROR);
  renderPage();

  expect(await screen.findByText(ERROR_TEXT)).toBeTruthy();
  expect(button("Try again")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
});

test("edge: grey bars show during the first load", async () => {
  const first = deferNext();
  renderPage();

  expect(screen.getByRole("status", { name: "Loading" })).toBeTruthy();
  expect(screen.queryByText(EMPTY_TEXT)).toBeNull();
  await first.resolve(PROGRESS);
  expect(screen.queryByRole("status", { name: "Loading" })).toBeNull();
});

test("edge: one page title, and a title for each section", async () => {
  renderPage();
  await findRow("1089-829-06");

  const titles = (level: number) =>
    screen.getAllByRole("heading", { level }).map((heading) => heading.textContent);
  expect(titles(1)).toEqual(["Review progress"]);
  expect(titles(2)).toEqual([
    "Agreement with the BU label",
    "Excess value by recommended route",
    "Parts that differ",
  ]);
});

test("edge: try again after a failed first load repeats the request", async () => {
  getJsonMock.mockRejectedValueOnce(READ_ERROR);
  renderPage();
  await screen.findByText(ERROR_TEXT);

  fireEvent.click(button("Try again"));

  await findRow("1089-829-06");
  expect(screen.queryByText(ERROR_TEXT)).toBeNull();
  expect(requests()).toEqual([progressPath(50), progressPath(50)]);
});

test.each([401, 403])("edge: a %i shows the detail of the denial", async (status) => {
  getJsonMock.mockRejectedValue(new ApiError(status, "You do not have access to this app."));
  renderPage();

  expect(await screen.findByText("No access")).toBeTruthy();
  expect(screen.getByText("You do not have access to this app.")).toBeTruthy();
  expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
  expect(screen.queryByText(ERROR_TEXT)).toBeNull();
});

test("edge: a 403 while more parts load also shows the denial", async () => {
  mockParts(327);
  renderPage();
  await screen.findByText("Showing 50 of 327");
  getJsonMock.mockRejectedValue(new ApiError(403, "You do not have access to this app."));

  fireEvent.click(showMore());

  expect(await screen.findByText("No access")).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
});

test("edge: the progress bar is empty when nothing is reviewed", async () => {
  renderPage();

  const bar = await screen.findByRole("progressbar", { name: "Reviewed" });
  expect(["now", "min", "max"].map((key) => bar.getAttribute(`aria-value${key}`))).toEqual([
    "0",
    "0",
    "963",
  ]);
  expect((bar.firstElementChild as HTMLElement).style.width).toBe("0%");
});

test("edge: the cards and the progress bar follow the reviewed parts", async () => {
  mockProgress({
    parts_total: 4000,
    reviewed: 1000,
    open: 3000,
    accepted: 700,
    changed: 200,
    rejected: 100,
  });
  renderPage();

  const bar = await screen.findByRole("progressbar", { name: "Reviewed" });
  expect(bar.getAttribute("aria-valuenow")).toBe("1000");
  expect(bar.getAttribute("aria-valuemax")).toBe("4000");
  const fill = bar.firstElementChild as HTMLElement;
  expect(fill.style.width).toBe("25%");
  expect(fill.className).toContain("from-asm-blue to-asm-cyan");
  expect(card("Reviewed").getByText("1,000 of 4,000 parts")).toBeTruthy();
  expect(card("Open").getByText("3,000")).toBeTruthy();
  expect(card("Accepted").getByText("700")).toBeTruthy();
  expect(card("Changed").getByText("200")).toBeTruthy();
  expect(card("Rejected").getByText("100")).toBeTruthy();
});

test("edge: a worklist without parts divides nothing by zero", async () => {
  mockProgress({
    parts_total: 0,
    open: 0,
    excess_by_route: [{ route: "REWORK", parts: 0, excess_eur: 0, reviewed_parts: 0 }],
    differences_total: 0,
    differences: [],
  });
  const { container } = renderPage();

  expect(await screen.findByText("0 of 0 parts")).toBeTruthy();
  const bar = screen.getByRole("progressbar", { name: "Reviewed" });
  expect((bar.firstElementChild as HTMLElement).style.width).toBe("0%");
  expect(container.innerHTML).not.toMatch(/NaN|Infinity/);
});

test.each([
  [1, "100.0%"],
  [0, "0.0%"],
  [0.333, "33.3%"],
])("edge: the share %d is written as %s", async (share, text) => {
  mockProgress({ agreement: { parts_with_bu_label: 1500, parts_agree: 1200, share } });
  renderPage();

  expect(await screen.findByText(`1,200 of 1,500 parts (${text})`)).toBeTruthy();
});

test("edge: bar lengths follow the value, with the reviewed parts at the end", async () => {
  mockProgress({
    excess_by_route: [
      { route: "REWORK", parts: 16, excess_eur: 1, reviewed_parts: 3 },
      { route: "SELL_BACK_CM", parts: 0, excess_eur: 0, reviewed_parts: 0 },
      { route: "KEEP_FUTURE_DEMAND", parts: 369, excess_eur: 15000000, reviewed_parts: 12 },
      { route: "SCRAP", parts: 1548, excess_eur: 20000000.4, reviewed_parts: 1234 },
    ],
  });
  renderPage();

  const chart = await screen.findByRole("region", { name: "Excess value by recommended route" });
  const bars = within(chart).getAllByRole("listitem");
  expect(bars.map((bar) => bar.textContent)).toEqual([
    "Rework EUR 1, 3 reviewed",
    "Sell back to CM EUR 0, 0 reviewed",
    "Keep for future demand EUR 15,000,000, 12 reviewed",
    "Scrap EUR 20,000,000, 1,234 reviewed",
  ]);
  const widths = bars.map((bar) => bar.querySelector<HTMLElement>("[style]")!.style.width);
  expect(widths[0]).toBe("2%");
  expect(widths[1]).toBe("0%");
  expect(parseFloat(widths[2])).toBeCloseTo(75, 3);
  expect(widths[3]).toBe("100%");
  expect(within(chart).queryByRole("button")).toBeNull();
});

test("edge: no difference shows only a sentence", async () => {
  mockProgress({ differences_total: 0, differences: [] });
  renderPage();

  expect(await screen.findByText(EMPTY_TEXT)).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
  expect(screen.queryByText(/^Showing/)).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});

test("edge: the button is not there when all parts are shown", async () => {
  mockParts(3);
  renderPage();

  expect(await screen.findByText("Showing 3 of 3")).toBeTruthy();
  expect(screen.queryByText(EMPTY_TEXT)).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
});

test("edge: the limit stops at 200 with the button disabled", async () => {
  mockParts(1327);
  renderPage();
  for (const count of [50, 100, 150]) {
    await screen.findByText(`Showing ${count} of 1,327`);
    expect(showMore().disabled).toBe(false);
    fireEvent.click(showMore());
  }

  await screen.findByText("Showing 200 of 1,327");
  expect(showMore().disabled).toBe(true);
  expect(requests()).toEqual([50, 100, 150, 200].map(progressPath));
});

test("edge: the rows and numbers stay while more parts load", async () => {
  mockParts(327);
  renderPage();
  await screen.findByText("Showing 50 of 327");
  const more = deferNext();

  fireEvent.click(showMore());

  expect(showMore().disabled).toBe(true);
  expect(partRows()).toHaveLength(50);
  expect(screen.getByText("Showing 50 of 327")).toBeTruthy();
  expect(screen.getByText("0 of 963 parts")).toBeTruthy();
  expect(screen.queryByRole("status", { name: "Loading" })).toBeNull();

  await more.resolve({ ...manyParts(100, 327), reviewed: 5 });
  expect(showMore().disabled).toBe(false);
  expect(partRows()).toHaveLength(100);
  expect(screen.getByText("5 of 963 parts")).toBeTruthy();
});

test("edge: the focus waits next to the button and then returns to it", async () => {
  mockParts(327);
  renderPage();
  await screen.findByText("Showing 50 of 327");
  const more = deferNext();
  showMore().focus();

  fireEvent.click(showMore());
  expect(document.activeElement?.textContent).toBe("Showing 50 of 327");

  await more.resolve(manyParts(100, 327));
  expect(document.activeElement).toBe(showMore());
});

test("edge: the focus stays at the end of the list when the button goes away", async () => {
  mockParts(80);
  renderPage();
  await screen.findByText("Showing 50 of 80");
  showMore().focus();

  fireEvent.click(showMore());

  await screen.findByText("Showing 80 of 80");
  expect(screen.queryByRole("button")).toBeNull();
  expect(document.activeElement?.textContent).toBe("Showing 80 of 80");
});

test("edge: the focus does not jump back when the user moved it while loading", async () => {
  mockParts(327);
  renderPage();
  const link = within(await findRow("PART-1")).getByRole("link");
  const more = deferNext();
  fireEvent.click(showMore());
  link.focus();

  await more.resolve(manyParts(100, 327));
  expect(document.activeElement).toBe(link);
});

test("edge: a failed show more keeps the rows and repeats the same limit", async () => {
  mockParts(327);
  renderPage();
  await screen.findByText("Showing 50 of 327");
  getJsonMock.mockRejectedValueOnce(READ_ERROR);
  fireEvent.click(showMore());

  expect(await screen.findByText(ERROR_TEXT)).toBeTruthy();
  expect(partRows()).toHaveLength(50);
  expect(screen.getByText("0 of 963 parts")).toBeTruthy();
  const isAfterTable =
    screen.getByRole("table").compareDocumentPosition(screen.getByText(ERROR_TEXT)) &
    Node.DOCUMENT_POSITION_FOLLOWING;
  expect(isAfterTable).toBeTruthy();

  button("Try again").focus();
  fireEvent.click(button("Try again"));
  expect(document.activeElement?.textContent).toBe("Showing 50 of 327");
  expect(await screen.findByText("Showing 100 of 327")).toBeTruthy();
  expect(screen.queryByText(ERROR_TEXT)).toBeNull();
  expect(document.activeElement).toBe(showMore());
  expect(requests()).toEqual([50, 100, 100].map(progressPath));
});

test("edge: show more after a failure does not skip a step", async () => {
  mockParts(327);
  renderPage();
  await screen.findByText("Showing 50 of 327");
  getJsonMock.mockRejectedValueOnce(READ_ERROR);
  fireEvent.click(showMore());
  await screen.findByText(ERROR_TEXT);

  fireEvent.click(showMore());

  expect(await screen.findByText("Showing 100 of 327")).toBeTruthy();
  expect(requests()).toEqual([50, 100, 100].map(progressPath));
});

test("edge: an answer that comes too late is ignored", async () => {
  // Strict mode starts the first request twice, so there is an older one.
  const older = deferNext();
  const newer = deferNext();
  renderPage(StrictMode as unknown as (props: { children: ReactNode }) => ReactNode);
  expect(requests()).toHaveLength(2);

  await newer.resolve(manyParts(2, 2));
  await older.resolve(manyParts(1, 1));
  expect(screen.getByText("Showing 2 of 2")).toBeTruthy();
});

test("edge: each kind of difference has its own chip", async () => {
  mockDifference({
    review_status: "CHANGED",
    final_route: "SELL_BACK_VENDOR",
    kinds: ["RECOMMENDATION_DIFFERS_FROM_BU", "ME_CHANGED_OR_REJECTED", "ME_DIFFERS_FROM_BU"],
  });
  renderPage();

  const cells = await findCells();
  const chips = [...cells[6].querySelectorAll(".chip-warn")];
  expect(chips.map((chip) => chip.textContent)).toEqual([
    "Recommendation differs from BU",
    "ME changed or rejected",
    "ME differs from BU",
  ]);
});

test.each([
  ["OPEN", null, "Open", "chip-mute"],
  ["ACCEPTED", "SCRAP", "Accepted → Scrap", "chip-ok"],
  ["CHANGED", "SELL_BACK_VENDOR", "Changed → Sell back to vendor", "chip-warn"],
  ["REJECTED", null, "Rejected", "chip-err"],
] as const)("edge: the decision %s with route %s", async (status, route, text, chip) => {
  mockDifference({ review_status: status, final_route: route });
  renderPage();

  const cell = (await findCells())[5];
  expect(cell.textContent).toBe(text);
  expect(cell.querySelector(`.${chip}`)).toBeTruthy();
});

test("edge: missing values in a row", async () => {
  mockDifference({ material_desc: null, bu_disposition: null, excess_value_eur: 0.4 });
  renderPage();

  const cells = await findCells();
  expect(cells[1].textContent).toBe("–");
  expect(cells[1].getAttribute("title")).toBeNull();
  expect(cells[2].textContent).toBe("0");
  expect(cells[2].className).toContain("text-right");
  expect(cells[4].textContent).toBe("n/a");
});

test("edge: a long description is cut and keeps its full text in the title", async () => {
  const text = "D".repeat(60);
  mockDifference({ material_desc: text });
  renderPage();

  const cell = (await findCells())[1];
  expect(cell.title).toBe(text);
  expect(cell.className).toContain("truncate");
});

test("edge: the same part number in two plants gives two rows", async () => {
  const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
  mockProgress({
    differences_total: 2,
    differences: [DIFFERENCE, { ...DIFFERENCE, plant: "2900" }],
  });
  renderPage();

  const links: HTMLElement[] = await screen.findAllByRole("link", { name: "1089-829-06" });
  expect(links.map((link) => link.getAttribute("href"))).toEqual([
    "/parts/8200/1089-829-06",
    "/parts/2900/1089-829-06",
  ]);
  expect(links.map((link) => link.closest("td")!.title)).toEqual(["Plant 8200", "Plant 2900"]);
  // React reports two rows with the same key.
  expect(consoleError).not.toHaveBeenCalled();
  consoleError.mockRestore();
});

test("edge: a part number with a slash stays one part of the address", async () => {
  mockDifference({ plant: "2900", material: "5TM0415/60" });
  renderPage();

  const row = await findRow("5TM0415/60");
  expect(within(row).getByRole("link").getAttribute("href")).toBe("/parts/2900/5TM0415%2F60");
  fireEvent.click(within(row).getByText("1,004,814"));
  await waitFor(() => expect(window.location.pathname).toBe("/parts/2900/5TM0415%2F60"));
});

test("edge: enter on the focused row opens the part, other keys do not", async () => {
  renderPage();
  const row = await findRow("1089-829-06");
  expect(row.tabIndex).toBe(0);

  fireEvent.keyDown(row, { key: "a" });
  expect(window.location.pathname).toBe("/progress");
  fireEvent.keyDown(row, { key: "Enter" });
  await waitFor(() => expect(window.location.pathname).toBe("/parts/8200/1089-829-06"));
});

test("edge: the part link adds one history entry, not two", async () => {
  renderPage();
  const link = within(await findRow("1089-829-06")).getByRole("link");
  const entries = window.history.length;

  // A browser follows Enter on a link with a click; only the click may open the part.
  fireEvent.keyDown(link, { key: "Enter" });
  expect(window.location.pathname).toBe("/progress");
  fireEvent.click(link);

  await waitFor(() => expect(window.location.pathname).toBe("/parts/8200/1089-829-06"));
  expect(window.history.length).toBe(entries + 1);
});

test.each([{ ctrlKey: true }, { metaKey: true }, { shiftKey: true }, { altKey: true }])(
  "edge: a row click with %j stays on the page",
  async (modifier) => {
    renderPage();
    fireEvent.click(within(await findRow("1089-829-06")).getByText("1,004,814"), modifier);

    expect(window.location.pathname).toBe("/progress");
  },
);

test("edge: selecting text in a row does not open the part", async () => {
  renderPage();
  const cell = within(await findRow("1089-829-06")).getByText("1,004,814");
  window.getSelection()!.selectAllChildren(cell);
  fireEvent.click(cell);
  expect(window.location.pathname).toBe("/progress");

  window.getSelection()!.removeAllRanges();
  fireEvent.click(cell);
  await waitFor(() => expect(window.location.pathname).toBe("/parts/8200/1089-829-06"));
});
