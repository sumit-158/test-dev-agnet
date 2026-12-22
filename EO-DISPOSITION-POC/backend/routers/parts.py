"""API-04: one part."""

from fastapi import APIRouter, Depends, HTTPException

from backend.models import PartResponse
from backend.routers.me import get_user_context
from backend.services import part_service
from backend.services.access_service import UserContext

router = APIRouter(prefix="/api/parts")


# `:path`, because some part numbers hold a slash (5TM0415/60) and the server decodes %2F before
# the route is matched. This route therefore takes every longer address as a part number too:
# a route such as /{plant}/{material:path}/evidence/{route} or /{plant}/{material:path}/decisions
# must be registered BEFORE it.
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
