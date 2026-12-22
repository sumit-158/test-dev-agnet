"""Pydantic request and response models, one group per API of TSD section 6.1."""

from typing import Literal

from pydantic import BaseModel


class Me(BaseModel):
    """API-01: the signed-in user."""

    email: str
    roles: list[Literal["ME", "IC"]]
    can_decide: bool
    can_see_prices: bool
