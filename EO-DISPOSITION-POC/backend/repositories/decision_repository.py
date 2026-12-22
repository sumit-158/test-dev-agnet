"""SQL of the decisions: T-12 disposition_decision, with T-05 fact_recommendation and
T-03 where_used_target for the checks. T-12 is append-only: a stored row is never changed."""

from backend.config import get_settings
from backend.repositories import sql_client


def get_recommendation(plant: str, material: str) -> dict | None:
    """Return recommended_route and reason, None when the part is not in scope."""
    rows = sql_client.run_query(
        f"""
        SELECT recommended_route, reason
        FROM {get_settings().table("gold", "fact_recommendation")}
        WHERE plant = :plant AND material = :material""",
        {"plant": plant, "material": material},
    )
    return rows[0] if rows else None


def is_target_with_demand(plant: str, material: str, target_id: str) -> bool:
    rows = sql_client.run_query(
        f"""
        SELECT COUNT(*) AS n
        FROM {get_settings().table("silver", "where_used_target")}
        WHERE plant = :plant AND material = :material AND target_id = :target_id AND has_demand""",
        {"plant": plant, "material": material, "target_id": target_id},
    )
    return rows[0]["n"] > 0


def insert_decision(row: dict) -> None:
    """Append one row. `row` holds every column except decided_at, which the warehouse sets."""
    sql_client.run_query(
        f"""
        INSERT INTO {get_settings().table("poc", "disposition_decision")}
          (decision_id, plant, material, recommended_disposition, recommendation_reason, me_decision,
           final_disposition, selected_candidate_pn, decision_comments, decided_by, decided_at)
        VALUES (:decision_id, :plant, :material, :recommended_disposition, :recommendation_reason,
                :me_decision, :final_disposition, :selected_candidate_pn, :decision_comments,
                :decided_by, current_timestamp())""",
        row,
    )


def read_decided_at(decision_id: str) -> str:
    """Return the time of a stored decision in UTC, as YYYY-MM-DD HH:MM:SS with a fraction."""
    rows = sql_client.run_query(
        f"""
        SELECT CAST(decided_at AS STRING) AS decided_at
        FROM {get_settings().table("poc", "disposition_decision")}
        WHERE decision_id = :decision_id""",
        {"decision_id": decision_id},
    )
    return rows[0]["decided_at"]


def list_rows(plant: str, material: str) -> list[dict]:
    """Return the newest decisions on one part. decided_by is personal data."""
    return sql_client.run_query(
        f"""
        SELECT decision_id, CAST(decided_at AS STRING) AS decided_at, decided_by, me_decision,
               recommended_disposition, final_disposition, selected_candidate_pn, decision_comments
        FROM {get_settings().table("poc", "disposition_decision")}
        WHERE plant = :plant AND material = :material
        ORDER BY decided_at DESC, decision_id DESC LIMIT 50""",
        {"plant": plant, "material": material},
    )
