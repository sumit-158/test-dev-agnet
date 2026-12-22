"""Role and price visibility of the signed-in user (EXT-02, D-05, D-12)."""

import logging
import re
import time
from dataclasses import dataclass

from databricks.sdk import WorkspaceClient

from backend.config import Settings

logger = logging.getLogger(__name__)

GROUP_CACHE_SECONDS = 300

# The built-in group of all workspace users. The group lookup never lists it. As a role group it
# means every signed-in user: Databricks Apps lets only users with permission on the app through.
ALL_USERS_GROUP = "users"

# No quote, backslash or space, so the email is safe inside the SCIM filter.
_EMAIL_PATTERN = re.compile(r'^[^\s"\\]+@[^\s"\\]+$')

# email -> (time the entry expires, group names)
_group_cache: dict[str, tuple[float, frozenset[str]]] = {}


@dataclass(frozen=True)
class UserContext:
    email: str
    roles: tuple[str, ...]
    can_decide: bool
    can_see_prices: bool


def list_user_groups(email: str) -> set[str]:
    """Return the group display names of the user; cached 300 seconds per email.

    A user that is not found has no groups. Raises ValueError for an invalid email and
    ConnectionError when the lookup fails; a failure is not cached.
    """
    if not _EMAIL_PATTERN.fullmatch(email):
        raise ValueError("Invalid email")
    cached = _group_cache.get(email)
    if cached and time.time() < cached[0]:
        return set(cached[1])
    try:
        users = WorkspaceClient().users.list(
            filter=f'userName eq "{email}"', attributes="userName,groups"
        )
        groups = frozenset(
            group.display for user in users for group in user.groups or [] if group.display
        )
    except Exception as error:
        # Only the type is logged: the message can hold the email.
        logger.error("Group lookup failed: %s", type(error).__name__)
        raise ConnectionError("The data could not be read. Try again.") from error
    _group_cache[email] = (time.time() + GROUP_CACHE_SECONDS, groups)
    return set(groups)


def build_user_context(email: str, groups: set[str], settings: Settings) -> UserContext:
    """Derive roles (ME, then IC) and price visibility from the groups.

    A role group ALL_USERS_GROUP is given to everybody; as price group it opens no price.
    Raises PermissionError when the user has no role. The price group alone gives no access.
    """
    role_groups = (("ME", settings.me_group), ("IC", settings.ic_group))
    roles = tuple(
        role for role, group in role_groups if group == ALL_USERS_GROUP or group in groups
    )
    if not roles:
        raise PermissionError("The user is in no role group")
    price_group = settings.price_viewer_group
    return UserContext(
        email=email,
        roles=roles,
        can_decide="ME" in roles,
        can_see_prices=price_group != ALL_USERS_GROUP and price_group in groups,
    )
