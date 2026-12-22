"""One part: facts, recommendation, the outcome of each route in money, and the checks."""

from decimal import ROUND_HALF_UP, Decimal

from backend.models import PartFacts, PartResponse, Recommendation
from backend.repositories import part_repository
from backend.services.worklist_service import PLANTS, ROUTE_ORDER

MAX_MATERIAL_LENGTH = 40

OUTCOME_CURRENCY_EUR = "EUR"
# The CM price list does not state its currency.
OUTCOME_CURRENCY_PRICE = "price-list currency (not stated)"

ROUTE_LABELS = {
    "REWORK": "Rework",
    "SELL_BACK_CM": "Sell back to CM",
    "KEEP_FUTURE_DEMAND": "Keep for future demand",
    "SCRAP": "Scrap",
}


def get_part(plant: str, material: str, can_see_prices: bool) -> PartResponse:
    """Return everything the screen shows above the route analysis.

    Raises LookupError when the part is not in scope.
    """
    if plant not in PLANTS or not 1 <= len(material) <= MAX_MATERIAL_LENGTH:
        raise LookupError("The part is not in scope")
    row, checks, sources = part_repository.fetch_part(plant, material)
    if row is None:
        raise LookupError("The part is not in scope")
    # A stable sort, so the checks of one route keep their order by check number.
    checks = sorted(checks, key=lambda check: ROUTE_ORDER.index(check["route"]))
    return PartResponse(
        # Only the named columns: the row also holds sell_back_recovery, which stays in here.
        facts=PartFacts(**{name: row[name] for name in PartFacts.model_fields}),
        recommendation=Recommendation(
            route=row["recommended_route"],
            rule_id=row["rule_id"],
            reason=row["reason"],
            bu_disposition=row["bu_disposition"],
            bu_route=row["bu_route"],
            bu_agrees=row["bu_agrees"],
            review_status=row["review_status"],
            final_route=row["final_disposition"],
            decided_at=row["decided_at"],
            recommendation_changed_since_review=row["recommendation_changed_since_review"],
        ),
        outcomes=build_outcomes(row, checks, can_see_prices),
        checks=checks,
        sources=sources,
    )


def build_outcomes(row: dict, checks: list[dict], can_see_prices: bool) -> list[dict]:
    """Return four outcomes in the fixed route order (PRD A.8, TSD D-07).

    `row` is the part row of the repository; `checks` are its checks by check number.
    """
    rework_possible = row["rework_possible"]
    keep_possible = row["keep_possible"]
    outcomes = {
        "REWORK": {
            "possible": rework_possible,
            "amount": _round_eur(row["rework_value_kept_eur"]) if rework_possible else None,
            "note": "Minus rework cost: supplier quote needed"
            if rework_possible
            else _find_fail_detail(checks, "REWORK"),
        },
        "SELL_BACK_CM": _build_sell_back(row, can_see_prices),
        "KEEP_FUTURE_DEMAND": {
            "possible": keep_possible,
            "amount": _round_eur(row["keep_value_eur"]) if keep_possible else None,
            "note": "Excess value held"
            if keep_possible
            else _find_fail_detail(checks, "KEEP_FUTURE_DEMAND"),
        },
        "SCRAP": {
            "possible": True,
            "amount": _round_eur(row["scrap_writeoff_eur"]),
            "note": "Excess value written off",
        },
    }
    return [
        {
            "route": route,
            "label": ROUTE_LABELS[route],
            "recommended": route == row["recommended_route"],
            "currency": OUTCOME_CURRENCY_EUR,
            "price_hidden": False,
            **outcomes[route],
        }
        for route in ROUTE_ORDER
    ]


def _build_sell_back(row: dict, can_see_prices: bool) -> dict:
    """The only outcome with a contract price (BR-09)."""
    possible = row["sell_back_possible"]
    amount = None
    price_hidden = False
    if not possible:
        note = "Not on the price list"
    elif not can_see_prices:
        # Decided before the price is read, so the answer does not tell whether there is one.
        note = "On the CM price list. Price hidden."
        price_hidden = True
    elif row["sell_back_recovery"] is None:
        note = "On the CM price list. No usable price in the list."
    else:
        note = "Lowest price on the CM price list times stock"
        amount = row["sell_back_recovery"]
    return {
        "possible": possible,
        "amount": amount,
        "currency": OUTCOME_CURRENCY_PRICE,
        "price_hidden": price_hidden,
        "note": note,
    }


def _find_fail_detail(checks: list[dict], route: str) -> str | None:
    """Return the detail of the first failed check of the route: why it is not possible."""
    details = (c["detail"] for c in checks if c["route"] == route and c["result"] == "FAIL")
    return next(details, None)


def _round_eur(value: float | None) -> float | None:
    """Round to whole EUR, half away from zero as the frontend does; round() goes to even."""
    if value is None:
        return None
    # Adding 0.0 turns -0.0 into 0.0.
    return float(Decimal(value).quantize(Decimal(1), rounding=ROUND_HALF_UP)) + 0.0
