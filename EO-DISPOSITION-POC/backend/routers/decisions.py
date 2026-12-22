"""API-06 and API-07: save the decision of an ME, and list the decisions on a part."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from backend.models import DecisionHistory, DecisionIn, DecisionSaved
from backend.routers.me import get_user_context
from backend.services import decision_service
from backend.services.access_service import UserContext
from backend.services.decision_service import StaleRecommendation

READ_ERROR = "The data could not be read. Try again."

router = APIRouter(prefix="/api/parts")


# `:path`, because some part numbers hold a slash; see routers/parts.py.
@router.post("/{plant}/{material:path}/decisions", status_code=201)
def post_decision(
    plant: str,
    material: str,
    payload: DecisionIn,
    user: UserContext = Depends(get_user_context),
) -> DecisionSaved:
    try:
        return decision_service.save_decision(plant, material, payload, user)
    except (KeyError, IndexError, ValidationError):
        # A LookupError or a ValueError too, but the data is wrong, not the request.
        raise
    except PermissionError as error:
        raise HTTPException(403, str(error)) from error
    except LookupError as error:
        raise HTTPException(404, str(error)) from error
    except StaleRecommendation as error:
        raise HTTPException(409, str(error)) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except ConnectionError as error:
        raise HTTPException(503, READ_ERROR) from error


@router.get("/{plant}/{material:path}/decisions", dependencies=[Depends(get_user_context)])
def get_decisions(plant: str, material: str) -> DecisionHistory:
    try:
        return decision_service.list_decisions(plant, material)
    except ConnectionError as error:
        raise HTTPException(503, READ_ERROR) from error
