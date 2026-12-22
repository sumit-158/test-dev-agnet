"""API-01: who is the user, and the dependency every other route uses to find out."""

from fastapi import APIRouter, Depends, HTTPException, Request

from backend.config import get_settings
from backend.models import Me
from backend.services import access_service
from backend.services.access_service import UserContext

router = APIRouter()


def get_user_context(request: Request) -> UserContext:
    """Return the signed-in user, from the identity header that Databricks Apps sets."""
    email = request.headers.get("X-Forwarded-Email")
    if not email:
        raise HTTPException(401, "Sign in to open this app.")
    try:
        groups = access_service.list_user_groups(email)
        return access_service.build_user_context(email, groups, get_settings())
    except PermissionError as error:
        raise HTTPException(
            403,
            "You do not have access to this app. Ask the app owner to add you to a role group.",
        ) from error
    except ConnectionError as error:
        raise HTTPException(503, "The data could not be read. Try again.") from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@router.get("/api/me")
def get_me(user: UserContext = Depends(get_user_context)) -> Me:
    return Me(
        email=user.email,
        roles=list(user.roles),
        can_decide=user.can_decide,
        can_see_prices=user.can_see_prices,
    )
