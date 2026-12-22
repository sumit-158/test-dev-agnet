"""API-08: the progress of the PoC."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from backend.models import Progress
from backend.routers.me import get_user_context
from backend.routers.worklist import READ_ERROR, _read_int
from backend.services import progress_service

router = APIRouter(prefix="/api/progress", dependencies=[Depends(get_user_context)])


# The limit is read as text, so that a bad number gets the same error shape as in the worklist.
@router.get("")
def get_progress(limit: str | None = None) -> Progress:
    """Return the progress. An empty limit, as in `limit=`, counts as not given."""
    try:
        return progress_service.get_progress(
            _read_int("limit", limit, progress_service.DEFAULT_LIMIT)
        )
    except ValidationError:
        # A ValueError too, but the data is wrong, not the request; its text holds the row.
        raise
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except ConnectionError as error:
        raise HTTPException(503, READ_ERROR) from error
