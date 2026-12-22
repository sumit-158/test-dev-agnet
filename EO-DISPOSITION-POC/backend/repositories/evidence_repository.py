"""SQL of the route evidence: T-01 scope_part with T-05 fact_recommendation, T-02 bom_component,
T-03 where_used_target, T-04 cm_price_match, T-09 fact_keep_movement_month and
T-10 fact_scrap_request.

Every function also returns the row of the part, None when the part is not in scope. The statements
of one route run at the same time, because the user waits for all of them. run_query opens its own
connection per call, so the threads share none; result() raises the error of a query here.
"""

from concurrent.futures import ThreadPoolExecutor

from backend.config import get_settings
from backend.repositories import sql_client


def fetch_rework(
    plant: str, material: str, component_limit: int | None, all_targets: bool
) -> tuple[dict | None, dict]:
    """Return the part row, and components, components_total, targets, targets_total and
    targets_with_demand.

    component_limit None returns every component. Without all_targets only the targets with demand
    are returned; the totals always count all of them.
    """
    settings = get_settings()
    components_table = settings.table("silver", "bom_component")
    targets_table = settings.table("silver", "where_used_target")
    components_sql = f"""
        SELECT component_id, component_qty, component_price_local, component_value_local,
               price_share, has_price, share_rank, is_significant
        FROM {components_table}
        WHERE plant = :plant AND material = :material
        ORDER BY share_rank ASC NULLS LAST, component_id
        LIMIT :limit"""
    component_count_sql = f"""
        SELECT COUNT(*) AS n FROM {components_table}
        WHERE plant = :plant AND material = :material"""
    targets_sql = f"""
        SELECT target_id, target_desc, target_demand_18m, has_demand, covered_units,
               covers_stock_all, target_share, reviewed_before, target_rank
        FROM {targets_table}
        WHERE plant = :plant AND material = :material AND (:all_targets OR has_demand)
        ORDER BY target_rank ASC NULLS LAST, target_share DESC NULLS LAST, target_id"""
    target_counts_sql = f"""
        SELECT COUNT(*) AS n, COUNT_IF(has_demand) AS n_with_demand
        FROM {targets_table}
        WHERE plant = :plant AND material = :material"""
    params = {"plant": plant, "material": material}
    with ThreadPoolExecutor(max_workers=5) as executor:
        run = sql_client.run_query
        part = executor.submit(_fetch_part, plant, material)
        component_count = executor.submit(run, component_count_sql, params)
        targets = executor.submit(run, targets_sql, {**params, "all_targets": all_targets})
        target_counts = executor.submit(run, target_counts_sql, params)
        if component_limit is None:
            component_limit = component_count.result()[0]["n"]
        components = executor.submit(run, components_sql, {**params, "limit": component_limit})
        return part.result(), {
            "components": components.result(),
            "components_total": component_count.result()[0]["n"],
            "targets": targets.result(),
            "targets_total": target_counts.result()[0]["n"],
            "targets_with_demand": target_counts.result()[0]["n_with_demand"],
        }


def fetch_sell_back(plant: str, material: str) -> tuple[dict | None, list[dict]]:
    """Return the part row and its rows of the CM price list. unit_price is confidential."""
    sql = f"""
        SELECT cm_row_no, cm_name, unit_price, lead_time_days, is_lowest_price
        FROM {get_settings().table("silver", "cm_price_match")}
        WHERE material = :material ORDER BY cm_row_no"""
    return _fetch_with_part(plant, material, sql, {"material": material})


def fetch_keep(plant: str, material: str) -> tuple[dict | None, list[dict]]:
    """Return the part row and the issued quantity per month and plant scope, in no order."""
    sql = f"""
        SELECT CAST(movement_month AS STRING) AS month, plant_scope, issued_qty
        FROM {get_settings().table("gold", "fact_keep_movement_month")}
        WHERE plant = :plant AND material = :material"""
    return _fetch_with_part(plant, material, sql, {"plant": plant, "material": material})


def fetch_scrap(plant: str, material: str, limit: int) -> tuple[dict | None, list[dict]]:
    """Return the part row and its newest scrap requests."""
    sql = f"""
        SELECT request_id, request_plant, CAST(created_date AS STRING) AS created_date,
               CAST(posting_date AS STRING) AS posting_date, quantity, status, request_total_eur
        FROM {get_settings().table("gold", "fact_scrap_request")}
        WHERE part_plant = :plant AND material = :material
        ORDER BY created_date DESC LIMIT :limit"""
    params = {"plant": plant, "material": material, "limit": limit}
    return _fetch_with_part(plant, material, sql, params)


def _fetch_with_part(
    plant: str, material: str, sql: str, params: dict
) -> tuple[dict | None, list[dict]]:
    with ThreadPoolExecutor(max_workers=2) as executor:
        part = executor.submit(_fetch_part, plant, material)
        rows = executor.submit(sql_client.run_query, sql, params)
        return part.result(), rows.result()


def _fetch_part(plant: str, material: str) -> dict | None:
    settings = get_settings()
    rows = sql_client.run_query(
        f"""
        SELECT s.stock_qty, s.standard_price_local, s.currency, s.demand_18m_plant,
               s.demand_18m_global,
               CAST(s.last_consumption_month AS STRING) AS last_consumption_month,
               s.consumption_12m, r.significant_component_id, r.significant_share,
               r.scrap_writeoff_eur, r.months_of_cover
        FROM {settings.table("silver", "scope_part")} s
        JOIN {settings.table("gold", "fact_recommendation")} r
          ON r.plant = s.plant AND r.material = s.material
        WHERE s.plant = :plant AND s.material = :material""",
        {"plant": plant, "material": material},
    )
    return rows[0] if rows else None
