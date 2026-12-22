"""SQL of one part: T-01 scope_part, T-05 fact_recommendation, T-06 fact_route_check,
T-07 dim_source_date and T-08 fact_worklist."""

from concurrent.futures import ThreadPoolExecutor

from backend.config import get_settings
from backend.repositories import sql_client


def fetch_part(plant: str, material: str) -> tuple[dict | None, list[dict], list[dict]]:
    """Return the row of the part, its checks by check number, and the source dates.

    The row is None when the part is not in scope. It holds the confidential sell_back_recovery.
    """
    settings = get_settings()
    part_sql = f"""
        SELECT s.plant, s.material, s.material_desc, s.stock_qty, s.excess_value_eur,
               s.standard_price_local, s.currency, s.standard_price_eur, s.procurement_type,
               s.demand_18m_plant, s.demand_18m_global,
               CAST(s.last_consumption_month AS STRING) AS last_consumption_month,
               s.x_plant_material_status, s.is_eol, s.kpu_description, s.vendor_desc,
               s.lead_time_days, s.is_assembly, (NOT s.has_sd_row) AS has_data_gap,
               s.bu_disposition, s.bu_route,
               r.recommended_route, r.rule_id, r.reason, r.rework_possible, r.sell_back_possible,
               r.keep_possible, r.rework_value_kept_eur, r.sell_back_recovery, r.keep_value_eur,
               r.scrap_writeoff_eur, r.bu_agrees,
               w.review_status, w.final_disposition, CAST(w.decided_at AS STRING) AS decided_at,
               w.recommendation_changed_since_review
        FROM {settings.table("silver", "scope_part")} s
        JOIN {settings.table("gold", "fact_recommendation")} r
          ON r.plant = s.plant AND r.material = s.material
        JOIN {settings.table("gold", "fact_worklist")} w
          ON w.plant = s.plant AND w.material = s.material
        WHERE s.plant = :plant AND s.material = :material"""
    checks_sql = f"""
        SELECT route, check_no, check_name, result, detail
        FROM {settings.table("gold", "fact_route_check")}
        WHERE plant = :plant AND material = :material ORDER BY check_no"""
    sources_sql = f"""
        SELECT source_name AS name, CAST(source_date AS STRING) AS date
        FROM {settings.table("gold", "dim_source_date")} ORDER BY source_name"""
    params = {"plant": plant, "material": material}
    # At the same time, because the user waits for all three. run_query opens its own connection
    # per call, so the threads share none; result() raises the error of a query here.
    with ThreadPoolExecutor(max_workers=3) as executor:
        part = executor.submit(sql_client.run_query, part_sql, params)
        checks = executor.submit(sql_client.run_query, checks_sql, params)
        sources = executor.submit(sql_client.run_query, sources_sql)
        rows = part.result()
        return rows[0] if rows else None, checks.result(), sources.result()
