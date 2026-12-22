"""Progress of the PoC: review counts, agreement with the BU label, and the parts that differ."""

from backend.models import Agreement, DifferenceItem, Progress, RouteProgress
from backend.repositories import progress_repository
from backend.services.worklist_service import ROUTE_ORDER

DEFAULT_LIMIT = 50
MAX_LIMIT = 200

# The flags of a difference row, in the order of `kinds`.
KINDS = {
    "k1": "RECOMMENDATION_DIFFERS_FROM_BU",
    "k2": "ME_CHANGED_OR_REJECTED",
    "k3": "ME_DIFFERS_FROM_BU",
}


def get_progress(limit: int) -> Progress:
    """Return the counts, the four routes in the fixed order, and at most `limit` differences.

    Raises ValueError('Invalid limit') for a limit outside 1..200.
    """
    if not 1 <= limit <= MAX_LIMIT:
        raise ValueError("Invalid limit")
    progress = progress_repository.fetch_progress(limit)
    differences = progress["differences"]
    return Progress(
        parts_total=progress["parts_total"],
        reviewed=progress["accepted"] + progress["changed"] + progress["rejected"],
        open=progress["open"],
        accepted=progress["accepted"],
        changed=progress["changed"],
        rejected=progress["rejected"],
        agreement=_build_agreement(progress["agreement"]),
        excess_by_route=_build_routes(progress["routes"]),
        differences_total=differences[0]["differences_total"] if differences else 0,
        differences=[_build_difference(row) for row in differences],
    )


def _build_agreement(row: dict) -> Agreement:
    with_label = row["parts_with_bu_label"] or 0
    agree = row["parts_agree"] or 0
    return Agreement(
        parts_with_bu_label=with_label,
        parts_agree=agree,
        share=round(agree / with_label, 3) if with_label else None,
    )


def _build_routes(rows: list[dict]) -> list[RouteProgress]:
    by_route = {row["route"]: row for row in rows}
    routes = []
    for route in ROUTE_ORDER:
        row = by_route.get(route, {"parts": 0, "excess_eur": 0.0, "reviewed_parts": 0})
        routes.append(
            RouteProgress(
                route=route,
                parts=row["parts"],
                excess_eur=row["excess_eur"] or 0.0,
                reviewed_parts=row["reviewed_parts"],
            )
        )
    return routes


def _build_difference(row: dict) -> DifferenceItem:
    """Turn the flags into `kinds`. A flag that is None counts as false."""
    return DifferenceItem(**row, kinds=[kind for flag, kind in KINDS.items() if row[flag]])
