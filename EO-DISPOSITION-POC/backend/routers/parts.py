"""API-04 and API-05: one part, and the evidence of one route."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from backend.models import Evidence, PartResponse
from backend.routers.me import get_user_context
from backend.services import evidence_service, part_service
from backend.services.access_service import UserContext

router = APIRouter(prefix="/api/parts")


# exclude_unset: a key that the user may not see is absent in the answer, not null.
# The query values are read as text, so that a bad one gets the same error shape as a bad route.
@router.get(
    "/{plant}/{material:path}/evidence/{route}",
    response_model=Evidence,
    response_model_exclude_unset=True,
)
def get_evidence(
    plant: str,
    material: str,
    route: str,
    all_components: str | None = None,
    all_targets: str | None = None,
    window_months: str | None = None,
    user: UserContext = Depends(get_user_context),
) -> dict:
    """Return the data behind one route. An empty query value counts as not given; a value that
    does not belong to the route is ignored."""
    try:
        options = {}
        if route == "REWORK":
            options["all_components"] = _read_bool("all_components", all_components)
            options["all_targets"] = _read_bool("all_targets", all_targets)
        elif route == "KEEP_FUTURE_DEMAND" and window_months:
            options["window_months"] = _read_int("window_months", window_months)
        return evidence_service.get_evidence(plant, material, route, user.can_see_prices, **options)
    except (KeyError, ValidationError):
        # A LookupError and a ValueError too, but the data is wrong, not the request.
        raise
    except LookupError as error:
        raise HTTPException(404, "This part is not in the PoC scope.") from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except ConnectionError as error:
        raise HTTPException(503, "The data could not be read. Try again.") from error


def _read_bool(name: str, text: str | None) -> bool:
    values = {"": False, "true": True, "1": True, "false": False, "0": False}
    value = values.get((text or "").lower())
    if value is None:
        raise ValueError(f"Invalid {name}")
    return value


def _read_int(name: str, text: str) -> int:
    try:
        return int(text)
    except ValueError as error:
        raise ValueError(f"Invalid {name}") from error


# `:path`, because some part numbers hold a slash (5TM0415/60) and the server decodes %2F before
# the route is matched. This route therefore takes every longer address as a part number too:
# a route such as the evidence route above or /{plant}/{material:path}/decisions must be registered
# BEFORE it.
@router.get("/{plant}/{material:path}")
def get_part(
    plant: str, material: str, user: UserContext = Depends(get_user_context)
) -> PartResponse:
    try:
        return part_service.get_part(plant, material, user.can_see_prices)
    except KeyError:
        # A LookupError too, but it means a column is missing, not the part.
        raise
    except LookupError as error:
        raise HTTPException(404, "This part is not in the PoC scope.") from error
    except ConnectionError as error:
        raise HTTPException(503, "The data could not be read. Try again.") from error
