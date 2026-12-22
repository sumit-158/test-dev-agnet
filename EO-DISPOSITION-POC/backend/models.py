"""Pydantic request and response models, one group per API of TSD section 6.1."""

from typing import Literal

from pydantic import BaseModel


class Me(BaseModel):
    """API-01: the signed-in user."""

    email: str
    roles: list[Literal["ME", "IC"]]
    can_decide: bool
    can_see_prices: bool


# A route the app can recommend, and the review state of a part.
Route = Literal["KEEP_FUTURE_DEMAND", "REWORK", "SELL_BACK_CM", "SCRAP"]
ReviewStatus = Literal["OPEN", "ACCEPTED", "CHANGED", "REJECTED"]


class RouteSummary(BaseModel):
    """API-02: the parts with one recommended route."""

    route: Route
    parts: int
    excess_eur: float


class SourceDate(BaseModel):
    """API-02: the date of one data source, as YYYY-MM-DD."""

    name: str
    date: str


class WorklistSummary(BaseModel):
    """API-02: totals of the whole worklist."""

    parts_total: int
    excess_eur_total: float
    reviewed_parts: int
    routes: list[RouteSummary]
    sources: list[SourceDate]


class WorklistItem(BaseModel):
    """API-03: one part. bu_agrees is null when the BU label is not decided."""

    plant: str
    material: str
    material_desc: str | None
    stock_qty: float
    excess_value_eur: float
    recommended_route: Route
    rework_possible: bool
    sell_back_possible: bool
    keep_possible: bool
    scrap_possible: bool
    bu_disposition: str | None
    bu_agrees: bool | None
    review_status: ReviewStatus
    has_data_gap: bool


class WorklistPage(BaseModel):
    """API-03: one page of parts; total counts all parts that match the filters."""

    total: int
    page: int
    page_size: int
    items: list[WorklistItem]


# A route an ME can choose: one of the routes above, or back to the vendor.
FinalRoute = Route | Literal["SELL_BACK_VENDOR"]


class PartFacts(BaseModel):
    """API-04: the facts of one part. A fact is null when the source has no value."""

    plant: str
    material: str
    material_desc: str | None
    stock_qty: float
    excess_value_eur: float
    standard_price_local: float | None
    currency: str | None
    standard_price_eur: float | None
    procurement_type: str | None
    demand_18m_plant: float
    demand_18m_global: float
    last_consumption_month: str | None  # The first day of the month, as YYYY-MM-DD.
    x_plant_material_status: str | None
    is_eol: bool
    kpu_description: str | None
    vendor_desc: str | None
    lead_time_days: float | None
    is_assembly: bool
    has_data_gap: bool


class Recommendation(BaseModel):
    """API-04: the recommended route, and the current decision of the ME."""

    route: Route
    rule_id: str
    reason: str
    bu_disposition: str | None
    bu_route: str | None
    bu_agrees: bool | None
    review_status: ReviewStatus
    final_route: FinalRoute | None
    decided_at: str | None  # UTC, as YYYY-MM-DD HH:MM:SS with an optional fraction and no zone.
    recommendation_changed_since_review: bool


class Outcome(BaseModel):
    """API-04: what one route brings. price_hidden: the user may not see the amount."""

    route: Route
    label: str
    possible: bool
    recommended: bool
    amount: float | None
    currency: str
    price_hidden: bool
    note: str | None


class Check(BaseModel):
    """API-04: one check of a route. detail is null when the check was not reached."""

    route: Route
    check_no: int
    check_name: str
    result: Literal["PASS", "FAIL", "NOT_REACHED"]
    detail: str | None


class PartResponse(BaseModel):
    """API-04: everything above the route analysis. Outcomes and checks are in the route order."""

    facts: PartFacts
    recommendation: Recommendation
    outcomes: list[Outcome]
    checks: list[Check]
    sources: list[SourceDate]
