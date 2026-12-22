"""SQL of the progress: T-08 fact_worklist and T-11 agg_bu_agreement."""

from backend.config import get_settings
from backend.repositories import sql_client


def fetch_progress(limit: int) -> dict:
    """Return parts_total and the count per review status, the row `agreement`, and the rows
    `routes` and `differences`.

    A route without parts has no row. A sum over no rows is None. A difference has the flags k1,
    k2 and k3, which can be None, and differences_total: the number of all differences.
    """
    settings = get_settings()
    worklist = settings.table("gold", "fact_worklist")
    # OPEN is a keyword of the warehouse, so this name is quoted. The key of the row is open.
    counts = sql_client.run_query(f"""
        SELECT COUNT(*) AS parts_total, COUNT_IF(review_status = 'OPEN') AS `open`,
               COUNT_IF(review_status = 'ACCEPTED') AS accepted,
               COUNT_IF(review_status = 'CHANGED') AS changed,
               COUNT_IF(review_status = 'REJECTED') AS rejected
        FROM {worklist}""")
    agreement = sql_client.run_query(f"""
        SELECT SUM(parts_with_bu_label) AS parts_with_bu_label, SUM(parts_agree) AS parts_agree
        FROM {settings.table("gold", "agg_bu_agreement")}""")
    routes = sql_client.run_query(f"""
        SELECT recommended_route AS route, COUNT(*) AS parts, SUM(excess_value_eur) AS excess_eur,
               COUNT_IF(review_status <> 'OPEN') AS reviewed_parts
        FROM {worklist} GROUP BY recommended_route""")
    # Some part numbers exist in both plants, so the plant makes the order stable.
    differences = sql_client.run_query(
        f"""
        WITH d AS (
          SELECT plant, material, material_desc, excess_value_eur, recommended_route,
                 bu_disposition, review_status, final_disposition AS final_route,
                 COALESCE(bu_agrees = false, false) AS k1,
                 review_status IN ('CHANGED', 'REJECTED') AS k2,
                 (review_status IN ('ACCEPTED', 'CHANGED') AND bu_route IS NOT NULL AND
                  CASE WHEN final_disposition IN ('SELL_BACK_CM', 'SELL_BACK_VENDOR')
                       THEN 'SELL_BACK' ELSE final_disposition END <> bu_route) AS k3
          FROM {worklist})
        SELECT plant, material, material_desc, excess_value_eur, recommended_route,
               bu_disposition, review_status, final_route, k1, k2, k3,
               COUNT(*) OVER () AS differences_total
        FROM d WHERE k1 OR k2 OR k3
        ORDER BY excess_value_eur DESC, material, plant
        LIMIT :limit""",
        {"limit": limit},
    )
    return {**counts[0], "agreement": agreement[0], "routes": routes, "differences": differences}
