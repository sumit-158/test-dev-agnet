"""API-02 and API-03: the worklist."""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import ValidationError

from backend.models import WorklistPage, WorklistSummary
from backend.routers.me import get_user_context
from backend.services import worklist_service

READ_ERROR = "The data could not be read. Try again."

router = APIRouter(prefix="/api/worklist", dependencies=[Depends(get_user_context)])


@router.get("/summary")
def get_worklist_summary() -> WorklistSummary:
    try:
        return worklist_service.get_summary()
    except ConnectionError as error:
        raise HTTPException(503, READ_ERROR) from error


# Every value is read as text, so that a bad number gets the same error shape as any other value.
@router.get("")
def get_worklist(
    plant: str | None = None,
    route: str | None = None,
    status: str | None = None,
    q: str | None = None,
    sort: str | None = None,
    direction: str | None = Query(None, alias="dir"),
    page: str | None = None,
    page_size: str | None = None,
) -> WorklistPage:
    """Return one page of parts. An empty value, as in `plant=`, counts as not given."""
    try:
        return worklist_service.get_page(
            plant=plant or None,
            route=route or None,
            status=status or None,
            q=q or None,
            sort=sort or "excess",
            direction=direction or "desc",
            page=_read_int("page", page, 1),
            page_size=_read_int("page_size", page_size, worklist_service.DEFAULT_PAGE_SIZE),
        )
    except ValidationError:
        # A ValueError too, but the data is wrong, not the request; its text holds the row.
        raise
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except ConnectionError as error:
        raise HTTPException(503, READ_ERROR) from error


def _read_int(name: str, text: str | None, default: int) -> int:
    if not text:
        return default
    try:
        return int(text)
    except ValueError as error:
        raise ValueError(f"Invalid {name}") from error
