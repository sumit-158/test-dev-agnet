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
