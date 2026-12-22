"""The decision of an ME on a recommendation: checked, appended, and listed (D-13, D-14)."""

import logging
import uuid
from datetime import UTC, datetime

from backend.models import DecisionHistory, DecisionHistoryItem, DecisionIn, DecisionSaved
from backend.repositories import decision_repository
from backend.services.access_service import UserContext
from backend.services.part_service import MAX_MATERIAL_LENGTH
from backend.services.worklist_service import PLANTS

logger = logging.getLogger(__name__)

COMMENT_MIN = 3
COMMENT_MAX = 1000
HISTORY_LIMIT = 50

# me_decision -> review status, as the view fact_worklist maps it.
STATUS_OF = {"ACCEPTED": "ACCEPTED", "MODIFIED": "CHANGED", "REJECTED": "REJECTED"}


class StaleRecommendation(Exception):
    """The recommendation is no longer the one that the user saw."""


def save_decision(
    plant: str, material: str, payload: DecisionIn, user: UserContext
) -> DecisionSaved:
    """Append one decision; earlier decisions on the part stay.

    Nothing is written when a check fails: PermissionError, LookupError, StaleRecommendation or
    ValueError, in this order, each with the text for the user.
    """
    if not user.can_decide:
        raise PermissionError("Only Manufacturing Engineers can save a decision.")
    recommendation = None
    if _is_valid_part(plant, material):
        recommendation = decision_repository.get_recommendation(plant, material)
    if recommendation is None:
        raise LookupError("This part is not in the PoC scope.")
    recommended_route = recommendation["recommended_route"]
    if payload.seen_recommended_route != recommended_route:
        raise StaleRecommendation(
            "The recommendation changed since you opened this part. "
            "Reload the part and review it again."
        )
    comment = _strip_or_none(payload.comment)
    target_id = _strip_or_none(payload.selected_candidate_pn)
    _check_content(payload, recommended_route, comment)
    final_route = recommended_route if payload.me_decision == "ACCEPTED" else payload.final_route
    if target_id is not None:
        if final_route != "REWORK":
            raise ValueError("A rework target needs the route Rework.")
        if not decision_repository.is_target_with_demand(plant, material, target_id):
            raise ValueError("Pick a rework target that has demand.")

    decision_id = str(uuid.uuid4())
    decision_repository.insert_decision(
        {
            "decision_id": decision_id,
            "plant": plant,
            "material": material,
            "recommended_disposition": recommended_route,
            "recommendation_reason": recommendation["reason"],
            "me_decision": payload.me_decision,
            "final_disposition": final_route,
            "selected_candidate_pn": target_id,
            "decision_comments": comment,
            "decided_by": user.email,
        }
    )
    return DecisionSaved(
        decision_id=decision_id,
        review_status=STATUS_OF[payload.me_decision],
        decided_at=_read_decided_at(decision_id),
    )


def list_decisions(plant: str, material: str) -> DecisionHistory:
    """Return the decisions on one part, newest first; empty for a part that is not in scope."""
    if not _is_valid_part(plant, material):
        return DecisionHistory(items=[])
    rows = decision_repository.list_rows(plant, material)
    items = [
        DecisionHistoryItem(
            decision_id=row["decision_id"],
            decided_at=_to_iso(row["decided_at"]),
            decided_by=row["decided_by"],
            me_decision=row["me_decision"],
            recommended_route=row["recommended_disposition"],
            final_route=row["final_disposition"],
            selected_candidate_pn=row["selected_candidate_pn"],
            comment=row["decision_comments"],
        )
        for row in rows[:HISTORY_LIMIT]
    ]
    return DecisionHistory(items=items)


def _is_valid_part(plant: str, material: str) -> bool:
    return plant in PLANTS and 1 <= len(material) <= MAX_MATERIAL_LENGTH


def _strip_or_none(text: str | None) -> str | None:
    return (text or "").strip() or None


def _check_content(payload: DecisionIn, recommended_route: str, comment: str | None) -> None:
    """Check route and comment in the order of the feature's table. `comment` is trimmed."""
    decision = payload.me_decision
    final_route = payload.final_route
    if decision == "ACCEPTED" and final_route not in (None, recommended_route):
        raise ValueError("Accepting keeps the recommended route.")
    if decision == "MODIFIED" and final_route in (None, recommended_route):
        raise ValueError("Pick a route that differs from the recommendation.")
    # An acceptance needs no comment, so a short one is fine too.
    shortest = 0 if decision == "ACCEPTED" else COMMENT_MIN
    if not shortest <= len(comment or "") <= COMMENT_MAX:
        raise ValueError(f"Add a comment of {COMMENT_MIN} to {COMMENT_MAX:,} characters.")
    if decision == "REJECTED" and final_route is not None:
        raise ValueError("A rejection has no replacement route.")


def _read_decided_at(decision_id: str) -> str:
    """Return the time of the decision that was just stored, or the current time.

    The row is stored, so no error may leave this function: the user would save again and store
    the decision twice.
    """
    try:
        return _to_iso(decision_repository.read_decided_at(decision_id))
    except Exception as error:
        logger.warning("Decision stored, but its time was not read: %s", type(error).__name__)
        return datetime.now(UTC).replace(tzinfo=None).isoformat()


def _to_iso(timestamp: str) -> str:
    """The warehouse writes a space between date and time."""
    return timestamp.replace(" ", "T", 1)
