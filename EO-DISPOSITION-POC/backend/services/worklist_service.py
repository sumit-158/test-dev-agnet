"""Worklist: totals per route, and one page of parts with filters, search and sort."""

from backend.models import RouteSummary, WorklistPage, WorklistSummary
from backend.repositories import worklist_repository
from backend.repositories.worklist_repository import SORT_COLUMNS, SORT_DIRECTIONS

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200
MAX_SEARCH_LENGTH = 60
# Far beyond the last part, and low enough for the INT that the warehouse needs in OFFSET.
MAX_OFFSET = 1_000_000_000

PLANTS = ["8200", "2900"]
ROUTE_ORDER = ["REWORK", "SELL_BACK_CM", "KEEP_FUTURE_DEMAND", "SCRAP"]
REVIEW_STATUSES = ["OPEN", "ACCEPTED", "CHANGED", "REJECTED"]


def get_summary() -> WorklistSummary:
    """Return the totals, the four routes in the fixed order and the source dates."""
    summary = worklist_repository.fetch_summary()
    rows = {row["route"]: row for row in summary["routes"]}
    routes = []
    for route in ROUTE_ORDER:
        row = rows.get(route, {"parts": 0, "excess_eur": 0.0})
        routes.append(
            RouteSummary(route=route, parts=row["parts"], excess_eur=row["excess_eur"] or 0.0)
        )
    return WorklistSummary(
        parts_total=summary["parts_total"],
        excess_eur_total=summary["excess_eur_total"] or 0.0,
        reviewed_parts=summary["reviewed_parts"],
        routes=routes,
        sources=summary["sources"],
    )


def get_page(
    plant: str | None,
    route: str | None,
    status: str | None,
    q: str | None,
    sort: str,
    direction: str,
    page: int,
    page_size: int,
) -> WorklistPage:
    """Validate, call the repository, shape items. Raises ValueError('Invalid <name>') for a bad
    argument; the name is that of the query parameter, so `dir` for direction."""
    checks = {
        "plant": plant is None or plant in PLANTS,
        "route": route is None or route in ROUTE_ORDER,
        "status": status is None or status in REVIEW_STATUSES,
        "q": q is None or 1 <= len(q) <= MAX_SEARCH_LENGTH,
        "sort": sort in SORT_COLUMNS,
        "dir": direction in SORT_DIRECTIONS,
        "page": page >= 1,
        "page_size": 1 <= page_size <= MAX_PAGE_SIZE,
    }
    for name, is_valid in checks.items():
        if not is_valid:
            raise ValueError(f"Invalid {name}")
    total, rows = worklist_repository.fetch_page(
        plant,
        route,
        status,
        None if q is None else _escape_like(q),
        sort,
        direction,
        limit=page_size,
        offset=min((page - 1) * page_size, MAX_OFFSET),
    )
    return WorklistPage(total=total, page=page, page_size=page_size, items=rows)


def _escape_like(text: str) -> str:
    """Make LIKE match the text literally. The backslash goes first: it is the escape character."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
