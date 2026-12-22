import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import type { KeyboardEvent, MouseEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import {
  formatQty,
  type ReviewStatus,
  type Route,
  ROUTE_LABELS,
  STATUS_LABELS,
  type WorklistItem,
} from "../types";
import { Chip } from "./Chip";

export type SortColumn = "part" | "stock" | "excess";
export type SortDirection = "asc" | "desc";

interface WorklistTableProps {
  items: WorklistItem[];
  sort: SortColumn;
  dir: SortDirection;
  onSort: (sort: SortColumn, dir: SortDirection) => void;
}

interface Column {
  label: string;
  width: string;
  isNumber?: boolean;
  /** Set when the column can be sorted: its key and the direction of the first click. */
  sort?: { key: SortColumn; firstDir: SortDirection };
}

// The description has no width: it takes the space that the other columns leave.
// On a wide screen the BU label gets the room for "Opportunity for Future Demand" and its chip.
const COLUMNS: Column[] = [
  { label: "Plant", width: "w-16" },
  { label: "Part", width: "w-[8.5rem]", sort: { key: "part", firstDir: "asc" } },
  { label: "Description", width: "" },
  { label: "Stock", width: "w-[4.75rem]", isNumber: true, sort: { key: "stock", firstDir: "desc" } },
  {
    label: "Excess value (EUR)",
    width: "w-[9.5rem]",
    isNumber: true,
    sort: { key: "excess", firstDir: "desc" },
  },
  { label: "Recommended", width: "w-[11.75rem]" },
  { label: "Possible routes", width: "w-28" },
  { label: "BU label", width: "w-56 min-[1400px]:w-[19.5rem]" },
  { label: "Status", width: "w-[6.75rem]" },
];

const ROUTE_MARKS: { letter: string; route: Route; isPossible: (item: WorklistItem) => boolean }[] =
  [
    { letter: "R", route: "REWORK", isPossible: (item) => item.rework_possible },
    { letter: "S", route: "SELL_BACK_CM", isPossible: (item) => item.sell_back_possible },
    { letter: "K", route: "KEEP_FUTURE_DEMAND", isPossible: (item) => item.keep_possible },
    { letter: "X", route: "SCRAP", isPossible: (item) => item.scrap_possible },
  ];

const STATUS_TONES = {
  OPEN: "mute",
  ACCEPTED: "ok",
  CHANGED: "warn",
  REJECTED: "err",
} as const satisfies Record<ReviewStatus, string>;

const CELL = "border-b border-asm-line px-2 py-2 first:pl-4 [tr:last-child>&]:border-b-0";

/** Both parts are encoded: some part numbers contain a slash. */
function partPath({ plant, material }: WorklistItem): string {
  return `/parts/${encodeURIComponent(plant)}/${encodeURIComponent(material)}`;
}

/** One page of parts. A click on a sortable header asks for the next sort. */
export function WorklistTable({ items, sort, dir, onSort }: WorklistTableProps) {
  return (
    <table className="w-full table-fixed border-separate border-spacing-0 rounded-xl border border-asm-line bg-white">
      <thead>
        <tr>
          {COLUMNS.map((column) => (
            <HeaderCell key={column.label} column={column} sort={sort} dir={dir} onSort={onSort} />
          ))}
        </tr>
      </thead>
      <tbody>
        {items.map((item) => (
          <PartRow key={`${item.plant}|${item.material}`} item={item} />
        ))}
      </tbody>
    </table>
  );
}

type HeaderCellProps = Omit<WorklistTableProps, "items"> & { column: Column };

function HeaderCell({ column, sort, dir, onSort }: HeaderCellProps) {
  const { label, width, isNumber, sort: columnSort } = column;
  const className = `sticky top-0 z-10 h-11 border-b border-asm-line bg-asm-paper px-2 text-left text-xs font-semibold first:rounded-tl-xl first:pl-4 last:rounded-tr-xl ${width}`;
  if (!columnSort) {
    return (
      <th scope="col" className={className}>
        {label}
      </th>
    );
  }

  const isActive = columnSort.key === sort;
  const nextDir = isActive ? (dir === "asc" ? "desc" : "asc") : columnSort.firstDir;
  const Icon = isActive ? (dir === "asc" ? ArrowUp : ArrowDown) : ArrowUpDown;
  return (
    <th
      scope="col"
      aria-sort={isActive ? (dir === "asc" ? "ascending" : "descending") : "none"}
      className={className}
    >
      <button
        type="button"
        className={`flex h-11 w-full items-center gap-1 whitespace-nowrap font-semibold hover:text-asm-blue ${
          isNumber ? "flex-row-reverse" : ""
        }`}
        onClick={() => onSort(columnSort.key, nextDir)}
      >
        {label}
        <Icon size={14} aria-hidden="true" className={isActive ? "" : "text-asm-muted"} />
      </button>
    </th>
  );
}

function PartRow({ item }: { item: WorklistItem }) {
  const navigate = useNavigate();
  const path = partPath(item);

  function handleClick(event: MouseEvent<HTMLTableRowElement>) {
    // The link opens the part itself, also in a new tab or window.
    if ((event.target as Element).closest("a")) return;
    if (event.ctrlKey || event.metaKey || event.shiftKey) return;
    if (window.getSelection()?.isCollapsed === false) return;
    navigate(path);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTableRowElement>) {
    // Enter on the link inside the row arrives here too, and is not for the row.
    if (event.key === "Enter" && event.target === event.currentTarget) navigate(path);
  }

  return (
    <tr
      tabIndex={0}
      // The margin keeps a focused row out from under the sticky header.
      className="h-11 cursor-pointer scroll-mt-14 hover:bg-asm-mist focus-visible:-outline-offset-[3px]"
      onClick={handleClick}
      onKeyDown={handleKeyDown}
    >
      <td className={CELL}>{item.plant}</td>
      <td className={`${CELL} truncate font-mono`} title={item.material}>
        <Link to={path} className="text-asm-blue hover:underline">
          {item.material}
        </Link>
      </td>
      <td className={`${CELL} truncate`} title={item.material_desc ?? undefined}>
        {item.material_desc ?? "–"}
      </td>
      <td className={`${CELL} text-right`}>{formatQty(item.stock_qty)}</td>
      <td className={`${CELL} text-right`}>{formatQty(Math.round(item.excess_value_eur))}</td>
      <td className={CELL}>
        <div className="flex flex-col items-start gap-1">
          <Chip tone="mute">{ROUTE_LABELS[item.recommended_route]}</Chip>
          {item.has_data_gap && <Chip tone="warn">Demand data missing</Chip>}
        </div>
      </td>
      <td className={CELL}>
        <RouteMarks item={item} />
      </td>
      <td className={CELL}>
        <BuLabel item={item} />
      </td>
      <td className={CELL}>
        <Chip tone={STATUS_TONES[item.review_status]}>{STATUS_LABELS[item.review_status]}</Chip>
      </td>
    </tr>
  );
}

/** Four letters in the fixed order; a possible route is filled, an impossible one outlined. */
function RouteMarks({ item }: { item: WorklistItem }) {
  return (
    <ul className="flex gap-1">
      {ROUTE_MARKS.map(({ letter, route, isPossible }) => (
        <li
          key={route}
          title={ROUTE_LABELS[route]}
          className={`relative flex h-5 w-5 items-center justify-center rounded border text-xs font-medium ${
            isPossible(item)
              ? "border-asm-blue bg-asm-blue text-white"
              : "border-asm-muted bg-white text-asm-muted"
          }`}
        >
          <span aria-hidden="true">{letter}</span>
          <span className="sr-only">
            {ROUTE_LABELS[route]}: {isPossible(item) ? "possible" : "not possible"}
          </span>
        </li>
      ))}
    </ul>
  );
}

function BuLabel({ item }: { item: WorklistItem }) {
  const label = item.bu_disposition ?? "n/a";
  return (
    <div className="flex items-center gap-2">
      <span className="truncate" title={label}>
        {label}
      </span>
      {item.bu_agrees === null && <Chip tone="mute">Not decided</Chip>}
      {item.bu_agrees === true && <Chip tone="ok">Agrees</Chip>}
      {item.bu_agrees === false && <Chip tone="warn">Differs</Chip>}
    </div>
  );
}
