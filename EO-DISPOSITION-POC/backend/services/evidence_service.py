"""The data behind each route of one part, read when the user opens the route."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from backend.config import get_settings
from backend.models import KeepEvidence, ReworkEvidence, ScrapEvidence, SellBackEvidence
from backend.repositories import evidence_repository
from backend.services.part_service import MAX_MATERIAL_LENGTH, OUTCOME_CURRENCY_PRICE
from backend.services.worklist_service import PLANTS, ROUTE_ORDER

COMPONENT_LIMIT = 10
SCRAP_LIMIT = 50
WINDOW_MONTHS = (12, 24)

SCRAP_NOTE = "Request value is the total of the whole request."

# plant_scope of T-09 -> the quantity it counts for.
QTY_NAMES = {"THIS_PLANT": "this_plant_qty", "OTHER_PLANTS": "other_plants_qty"}


def month_window(end_month: str, window_months: int) -> list[str]:
    """end_month 'YYYY-MM-01'. Returns window_months month strings 'YYYY-MM-01', oldest first,
    last equals end_month."""
    end = date.fromisoformat(end_month)
    last = end.year * 12 + end.month - 1  # Months since year 0, so a year change needs no care.
    months = range(last - window_months + 1, last + 1)
    return [f"{month // 12:04}-{month % 12 + 1:02}-01" for month in months]


def get_evidence(
    plant: str,
    material: str,
    route: str,
    can_see_prices: bool,
    all_components: bool = False,
    all_targets: bool = False,
    window_months: int = 12,
) -> dict:
    """Return the evidence of one route; an option that does not belong to the route is ignored.

    A key that the user may not see is absent, not None. Raises ValueError('Invalid <name>') for a
    bad route or window, and LookupError when the part is not in scope.
    """
    if route not in ROUTE_ORDER:
        raise ValueError("Invalid route")
    if route == "KEEP_FUTURE_DEMAND" and window_months not in WINDOW_MONTHS:
        raise ValueError("Invalid window_months")
    if plant not in PLANTS or not 1 <= len(material) <= MAX_MATERIAL_LENGTH:
        raise LookupError("The part is not in scope")
    if route == "REWORK":
        limit = None if all_components else COMPONENT_LIMIT
        part, rework = evidence_repository.fetch_rework(plant, material, limit, all_targets)
        evidence = _build_rework(_require(part), rework)
    elif route == "SELL_BACK_CM":
        part, prices = evidence_repository.fetch_sell_back(plant, material)
        evidence = _build_sell_back(_require(part), prices, can_see_prices)
    elif route == "KEEP_FUTURE_DEMAND":
        part, movements = evidence_repository.fetch_keep(plant, material)
        evidence = _build_keep(_require(part), movements, window_months)
    else:
        part, requests = evidence_repository.fetch_scrap(plant, material, SCRAP_LIMIT)
        evidence = ScrapEvidence(
            requests=requests, writeoff_eur=_require(part)["scrap_writeoff_eur"], note=SCRAP_NOTE
        )
    return evidence.model_dump(exclude_unset=True)


def _require(part: dict | None) -> dict:
    if part is None:
        raise LookupError("The part is not in scope")
    return part


def _build_rework(part: dict, rework: dict) -> ReworkEvidence:
    share = part["significant_share"]
    return ReworkEvidence(
        significant_component_id=part["significant_component_id"],
        significant_share=share,
        part_price_local=part["standard_price_local"],
        currency=part["currency"],
        stock_qty=part["stock_qty"],
        # Possible when the price of the part is lower than its components (D-23).
        share_above_100=share is not None and share > 1.0,
        **rework,
    )


def _build_sell_back(part: dict, rows: list[dict], can_see_prices: bool) -> SellBackEvidence:
    """The only evidence with a contract price (BR-09)."""
    recovery = {}
    if can_see_prices:
        prices = [row["unit_price"] for row in rows if row["unit_price"] is not None]
        if prices:
            amount = _to_decimal(min(prices)) * _to_decimal(part["stock_qty"])
            recovery = {"estimated_recovery": _round_half_up(amount, "0.01")}
    else:
        # Named columns only. is_lowest_price is false for every part without a usable price, so
        # it would tell something about the hidden price.
        visible = ("cm_row_no", "cm_name", "lead_time_days")
        rows = [{name: row[name] for name in visible} for row in rows]
    return SellBackEvidence(
        on_list=bool(rows),
        price_hidden=bool(rows) and not can_see_prices,
        currency_note=OUTCOME_CURRENCY_PRICE,
        stock_qty=part["stock_qty"],
        rows=rows,
        **recovery,
    )


def _build_keep(part: dict, movements: list[dict], window_months: int) -> KeepEvidence:
    # From the month of the extract, not from today, because the extract is a snapshot (D-27).
    window = month_window(get_settings().mb51_window_end, window_months)
    sums = {month: dict.fromkeys(QTY_NAMES.values(), Decimal(0)) for month in window}
    for row in movements:
        if row["month"] in sums:
            sums[row["month"]][QTY_NAMES[row["plant_scope"]]] += _to_decimal(row["issued_qty"])
    months = [
        {"month": month, **{name: _round_qty(qty) for name, qty in quantities.items()}}
        for month, quantities in sums.items()
    ]
    return KeepEvidence(
        has_extract=bool(movements),
        window_months=window_months,
        months=months if movements else [],
        totals={
            "this_plant": _round_qty(sum(qty["this_plant_qty"] for qty in sums.values())),
            "other_plants": _round_qty(sum(qty["other_plants_qty"] for qty in sums.values())),
        },
        last_consumption_month=part["last_consumption_month"],
        demand_18m_plant=part["demand_18m_plant"],
        demand_18m_global=part["demand_18m_global"],
        months_of_cover=part["months_of_cover"],
        consumption_12m=part["consumption_12m"],
    )


def _to_decimal(value: float) -> Decimal:
    """The number as it is written, so that a sum or product has no float noise."""
    return Decimal(str(value))


def _round_qty(value: Decimal) -> float:
    return _round_half_up(value, "0.001")


def _round_half_up(value: Decimal, step: str) -> float:
    # Adding 0.0 turns -0.0 into 0.0.
    return float(value.quantize(Decimal(step), rounding=ROUND_HALF_UP)) + 0.0
