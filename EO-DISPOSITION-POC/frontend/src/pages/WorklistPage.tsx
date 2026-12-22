import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { type ApiError, getJson } from "../api";
import { AccessDenied } from "../components/AccessDenied";
import { RouteSummary } from "../components/RouteSummary";
import { Skeleton } from "../components/Skeleton";
import { type SortColumn, type SortDirection, WorklistTable } from "../components/WorklistTable";
import {
  formatDate,
  type ReviewStatus,
  type Route,
  ROUTE_LABELS,
  ROUTES,
  STATUS_LABELS,
  type WorklistPage as WorklistAnswer,
  type WorklistSummary,
} from "../types";

export const PAGE_SIZE = 50;
export const SEARCH_DEBOUNCE_MS = 300;

const MAX_SEARCH_LENGTH = 60;
const PLANTS = ["8200", "2900"];
const STATUSES: ReviewStatus[] = ["OPEN", "ACCEPTED", "CHANGED", "REJECTED"];
const SORT_COLUMNS: SortColumn[] = ["part", "stock", "excess"];
const SORT_DIRECTIONS: SortDirection[] = ["asc", "desc"];

const CONTROL = "h-11 rounded-lg border border-asm-muted bg-white px-3";
const GHOST_BUTTON = "h-11 rounded-lg px-4 font-medium text-asm-blue hover:bg-asm-mist";
const PAGER_BUTTON = `${GHOST_BUTTON} disabled:cursor-not-allowed disabled:text-asm-muted disabled:hover:bg-transparent`;

/** What the list shows. The address of the page holds it, so Back and a shared link work. */
interface ListQuery {
  plant: string | null;
  route: Route | null;
  status: ReviewStatus | null;
  q: string;
  sort: SortColumn;
  dir: SortDirection;
  page: number;
}

/** The value when it is one of the allowed ones; anything else counts as not set. */
function pick<T extends string>(allowed: T[], value: string | null): T | null {
  return allowed.find((entry) => entry === value) ?? null;
}

function readQuery(params: URLSearchParams): ListQuery {
  const page = params.get("page") ?? "";
  return {
    plant: pick(PLANTS, params.get("plant")),
    route: pick(ROUTES, params.get("route")),
    status: pick(STATUSES, params.get("status")),
    q: (params.get("q") ?? "").trim().slice(0, MAX_SEARCH_LENGTH),
    sort: pick(SORT_COLUMNS, params.get("sort")) ?? "excess",
    dir: pick(SORT_DIRECTIONS, params.get("dir")) ?? "desc",
    page: /^[1-9]\d*$/.test(page) && Number.isSafeInteger(Number(page)) ? Number(page) : 1,
  };
}

function filterParams({ plant, route, status, q }: ListQuery): URLSearchParams {
  const params = new URLSearchParams();
  if (plant) params.set("plant", plant);
  if (route) params.set("route", route);
  if (status) params.set("status", status);
  if (q) params.set("q", q);
  return params;
}

/** The query as page address, without the defaults. */
function toAddress(query: ListQuery): URLSearchParams {
  const params = filterParams(query);
  if (query.sort !== "excess") params.set("sort", query.sort);
  if (query.dir !== "desc") params.set("dir", query.dir);
  if (query.page !== 1) params.set("page", String(query.page));
  return params;
}

/** The query as API-03 request, with every default written out. */
function toRequestPath(query: ListQuery): string {
  const params = filterParams(query);
  params.set("sort", query.sort);
  params.set("dir", query.dir);
  params.set("page", String(query.page));
  params.set("page_size", String(PAGE_SIZE));
  return `/api/worklist?${params}`;
}

type Answer<T> =
  | { step: "loading" }
  | { step: "ready"; data: T }
  | { step: "failed"; error: ApiError };

/** Read `path` again whenever it changes. Returns the answer and a function that repeats it. */
function useAnswer<T>(path: string): [Answer<T>, () => void] {
  const [attempt, setAttempt] = useState(0);
  const [stored, setStored] = useState<{ path: string; answer: Answer<T> } | null>(null);
  const lastRequest = useRef(0);

  useEffect(() => {
    lastRequest.current += 1;
    const request = lastRequest.current;
    const store = (answer: Answer<T>) => {
      // An answer that a newer request has overtaken is dropped.
      if (request === lastRequest.current) setStored({ path, answer });
    };
    store({ step: "loading" });
    getJson<T>(path).then(
      (data) => store({ step: "ready", data }),
      (error: ApiError) => store({ step: "failed", error }),
    );
  }, [path, attempt]);

  // Right after a change of the path, the stored answer is still that of the old one.
  const answer: Answer<T> = stored?.path === path ? stored.answer : { step: "loading" };
  return [answer, () => setAttempt(attempt + 1)];
}

/** SCR-01: the value at risk, its split over the four routes, and the parts to review. */
export function WorklistPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const query = readQuery(searchParams);
  const [searchText, setSearchText] = useState(query.q);
  const writtenSearch = useRef(query.q);

  const [summary, retrySummary] = useAnswer<WorklistSummary>("/api/worklist/summary");
  const [list, retryList] = useAnswer<WorklistAnswer>(toRequestPath(query));

  function change(patch: Partial<ListQuery>, { replace = false } = {}) {
    const next = { ...query, ...patch };
    writtenSearch.current = next.q;
    setSearchParams(toAddress(next), { replace });
  }

  /** A new filter starts at page 1 and takes along the text that still waits for the debounce. */
  function changeFilter(patch: Partial<ListQuery>) {
    change({ q: searchText.trim(), page: 1, ...patch });
  }

  function clearFilters() {
    setSearchText("");
    changeFilter({ plant: null, route: null, status: null, q: "" });
  }

  useEffect(() => {
    const q = searchText.trim();
    if (q === query.q) return;
    const timer = setTimeout(() => change({ q, page: 1 }, { replace: true }), SEARCH_DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [searchText, searchParams]);

  // The box follows the address only when something else than this page changed it, such as Back.
  // Otherwise it would lose what the user typed since.
  useEffect(() => {
    if (query.q === writtenSearch.current) return;
    writtenSearch.current = query.q;
    setSearchText(query.q);
  }, [query.q]);

  const isBeyondEnd =
    list.step === "ready" &&
    list.data.items.length === 0 &&
    list.data.total > 0 &&
    query.page > 1;
  useEffect(() => {
    if (isBeyondEnd) change({ page: 1 }, { replace: true });
  }, [isBeyondEnd]);

  const errors = [summary, list].flatMap((answer) =>
    answer.step === "failed" ? [answer.error] : [],
  );
  const denial = errors.find(({ status }) => status === 401 || status === 403);
  if (denial) return <AccessDenied message={denial.detail} />;

  function retry() {
    if (summary.step === "failed") retrySummary();
    if (list.step === "failed") retryList();
  }

  function renderList() {
    if (errors.length > 0) {
      return (
        <div role="alert">
          <p className="mb-4">The worklist could not be loaded. Try again.</p>
          <button
            type="button"
            className="h-11 rounded-lg bg-asm-blue px-4 font-medium text-white hover:bg-asm-navy"
            onClick={retry}
          >
            Try again
          </button>
        </div>
      );
    }
    if (list.step !== "ready" || isBeyondEnd) return <Skeleton rows={8} />;
    if (list.data.items.length === 0) {
      return (
        <div>
          <p className="mb-2">No parts match these filters.</p>
          {/* Pulls the button text, not its invisible edge, under the sentence. */}
          <div className="-ml-4">
            <ClearButton onClick={clearFilters} />
          </div>
        </div>
      );
    }
    return (
      <>
        <WorklistTable
          items={list.data.items}
          sort={query.sort}
          dir={query.dir}
          onSort={(sort, dir) => change({ sort, dir, page: 1 })}
        />
        <Pager
          page={query.page}
          pageCount={Math.ceil(list.data.total / PAGE_SIZE)}
          onPage={(page) => change({ page })}
        />
      </>
    );
  }

  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Risk inventory worklist</h1>
      {summary.step === "loading" && <Skeleton rows={8} />}
      {summary.step === "ready" && (
        <div>
          <RouteSummary
            summary={summary.data}
            activeRoute={query.route}
            onSelect={(route) => changeFilter({ route: route === query.route ? null : route })}
          />
          <DataDates sources={summary.data.sources} />
        </div>
      )}

      <div className="flex items-end gap-3">
        <FilterSelect
          label="Plant"
          allLabel="All plants"
          options={PLANTS.map((plant) => [plant, plant])}
          value={query.plant}
          onChange={(value) => changeFilter({ plant: pick(PLANTS, value) })}
        />
        <FilterSelect
          label="Route"
          allLabel="All routes"
          options={ROUTES.map((route) => [route, ROUTE_LABELS[route]])}
          value={query.route}
          onChange={(value) => changeFilter({ route: pick(ROUTES, value) })}
        />
        <FilterSelect
          label="Status"
          allLabel="All statuses"
          options={STATUSES.map((status) => [status, STATUS_LABELS[status]])}
          value={query.status}
          onChange={(value) => changeFilter({ status: pick(STATUSES, value) })}
        />
        <label className="flex w-72 flex-col gap-1">
          <span className="text-xs font-medium">Search part or description</span>
          <input
            type="text"
            className={CONTROL}
            maxLength={MAX_SEARCH_LENGTH}
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
          />
        </label>
        {(query.plant || query.route || query.status || query.q) && (
          <ClearButton onClick={clearFilters} />
        )}
      </div>

      {renderList()}
    </div>
  );
}

function DataDates({ sources }: { sources: WorklistSummary["sources"] }) {
  return (
    <details>
      <summary className="w-fit cursor-pointer py-3 font-medium leading-5 text-asm-blue">
        Data dates
      </summary>
      <dl className="grid w-fit grid-cols-[auto_auto] gap-x-6 gap-y-1">
        {sources.map(({ name, date }) => (
          <div key={name} className="contents">
            <dt>{name}</dt>
            <dd>{formatDate(date)}</dd>
          </div>
        ))}
      </dl>
    </details>
  );
}

interface FilterSelectProps {
  label: string;
  allLabel: string;
  options: [value: string, label: string][];
  value: string | null;
  onChange: (value: string) => void;
}

function FilterSelect({ label, allLabel, options, value, onChange }: FilterSelectProps) {
  return (
    <label className="flex flex-col gap-1">
      <span className="text-xs font-medium">{label}</span>
      <select
        className={CONTROL}
        value={value ?? ""}
        onChange={(event) => onChange(event.target.value)}
      >
        <option value="">{allLabel}</option>
        {options.map(([option, text]) => (
          <option key={option} value={option}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

function ClearButton({ onClick }: { onClick: () => void }) {
  return (
    <button type="button" className={GHOST_BUTTON} onClick={onClick}>
      Clear filters
    </button>
  );
}

interface PagerProps {
  page: number;
  pageCount: number;
  onPage: (page: number) => void;
}

function Pager({ page, pageCount, onPage }: PagerProps) {
  return (
    <nav aria-label="Pages" className="flex items-center justify-end gap-2">
      <button
        type="button"
        className={PAGER_BUTTON}
        disabled={page <= 1}
        onClick={() => onPage(page - 1)}
      >
        Previous
      </button>
      <span>
        Page {page} of {pageCount}
      </span>
      <button
        type="button"
        className={PAGER_BUTTON}
        disabled={page >= pageCount}
        onClick={() => onPage(page + 1)}
      >
        Next
      </button>
    </nav>
  );
}
