"""Pydantic request and response models, one group per API of TSD section 6.1."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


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


class ComponentRow(BaseModel):
    """API-05: one direct component. Without a price it has no value, share and rank."""

    component_id: str
    component_qty: float
    component_price_local: float | None
    component_value_local: float | None
    price_share: float | None
    has_price: bool
    share_rank: int | None
    is_significant: bool


class TargetRow(BaseModel):
    """API-05: another part that uses the significant component. Without demand it has no rank."""

    target_id: str
    target_desc: str | None
    target_demand_18m: float
    has_demand: bool
    covered_units: float
    covers_stock_all: bool
    target_share: float | None
    reviewed_before: bool
    target_rank: int | None


class ReworkEvidence(BaseModel):
    """API-05, REWORK. The totals count all rows, also those that are not in the lists."""

    significant_component_id: str | None
    significant_share: float | None  # 1.0 is 100%; can be above it.
    part_price_local: float | None
    currency: str | None
    stock_qty: float
    components_total: int
    components: list[ComponentRow]
    targets_total: int
    targets_with_demand: int
    targets: list[TargetRow]
    share_above_100: bool


class PriceRow(BaseModel):
    """API-05: one row of the CM price list. The fields with a default are absent for a user
    without price rights."""

    cm_row_no: int
    cm_name: str | None
    lead_time_days: float | None
    is_lowest_price: bool | None = None
    unit_price: float | None = None  # None: the list has no usable price.


class SellBackEvidence(BaseModel):
    """API-05, SELL_BACK_CM. estimated_recovery is absent without price rights or usable price."""

    # The text of a validation error reaches the log, and its input can hold a price.
    model_config = ConfigDict(hide_input_in_errors=True)

    on_list: bool
    price_hidden: bool
    currency_note: str
    stock_qty: float
    rows: list[PriceRow]
    estimated_recovery: float | None = None


class MovementMonth(BaseModel):
    """API-05: the quantity issued in one month, as YYYY-MM-01."""

    month: str
    this_plant_qty: float
    other_plants_qty: float


class MovementTotals(BaseModel):
    """API-05: the quantity issued in the whole window."""

    this_plant: float
    other_plants: float


class KeepEvidence(BaseModel):
    """API-05, KEEP_FUTURE_DEMAND. months is empty when the part has no goods-movement extract."""

    has_extract: bool
    window_months: int
    months: list[MovementMonth]
    totals: MovementTotals
    last_consumption_month: str | None
    demand_18m_plant: float
    demand_18m_global: float
    months_of_cover: float | None
    consumption_12m: float | None


class ScrapRequest(BaseModel):
    """API-05: one earlier scrap request. posting_date is null when it was not posted."""

    # The source can hold the request and plant numbers as numbers.
    model_config = ConfigDict(coerce_numbers_to_str=True)

    request_id: str
    request_plant: str
    created_date: str
    posting_date: str | None
    quantity: float
    status: str
    request_total_eur: float


class ScrapEvidence(BaseModel):
    """API-05, SCRAP."""

    requests: list[ScrapRequest]
    writeoff_eur: float
    note: str


Evidence = ReworkEvidence | SellBackEvidence | KeepEvidence | ScrapEvidence


# What the ME does with a recommendation. The review status of MODIFIED is CHANGED.
MeDecision = Literal["ACCEPTED", "MODIFIED", "REJECTED"]


class DecisionIn(BaseModel):
    """API-06: what the ME decided. seen_recommended_route is the recommendation on the screen."""

    me_decision: MeDecision
    final_route: FinalRoute | None = None
    selected_candidate_pn: str | None = None
    comment: str | None = None
    seen_recommended_route: Route


class DecisionSaved(BaseModel):
    """API-06: the stored decision."""

    decision_id: str
    review_status: Literal["ACCEPTED", "CHANGED", "REJECTED"]
    decided_at: str  # UTC, as YYYY-MM-DDTHH:MM:SS with an optional fraction and no zone.


class DecisionHistoryItem(BaseModel):
    """API-07: one decision. final_route is null for a rejection."""

    # The text of a validation error reaches the log, and its input can hold a login or a comment.
    model_config = ConfigDict(hide_input_in_errors=True)

    decision_id: str
    decided_at: str  # UTC, in the form of DecisionSaved.
    decided_by: str
    me_decision: MeDecision
    recommended_route: Route
    final_route: FinalRoute | None
    selected_candidate_pn: str | None
    comment: str | None


class DecisionHistory(BaseModel):
    """API-07: the decisions on one part, newest first."""

    items: list[DecisionHistoryItem]


class Agreement(BaseModel):
    """API-08: the recommendation against the BU label. share is null when no part has a label."""

    parts_with_bu_label: int
    parts_agree: int
    share: float | None


class RouteProgress(RouteSummary):
    """API-08: the parts with one recommended route, and how many of them are reviewed."""

    reviewed_parts: int


# Why a part is in the list of differences.
DifferenceKind = Literal[
    "RECOMMENDATION_DIFFERS_FROM_BU", "ME_CHANGED_OR_REJECTED", "ME_DIFFERS_FROM_BU"
]


class DifferenceItem(BaseModel):
    """API-08: one part that differs. final_route is null for an open and for a rejected part."""

    plant: str
    material: str
    material_desc: str | None
    excess_value_eur: float
    recommended_route: Route
    bu_disposition: str | None
    review_status: ReviewStatus
    final_route: FinalRoute | None
    kinds: list[DifferenceKind]


class Progress(BaseModel):
    """API-08: the PoC progress. differences_total also counts the parts behind the limit."""

    parts_total: int
    reviewed: int
    open: int
    accepted: int
    changed: int
    rejected: int
    agreement: Agreement
    excess_by_route: list[RouteProgress]
    differences_total: int
    differences: list[DifferenceItem]
