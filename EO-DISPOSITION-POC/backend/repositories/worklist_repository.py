"""SQL of the worklist: T-08 fact_worklist, T-01 scope_part and T-07 dim_source_date."""

from backend.config import get_settings
from backend.repositories import sql_client

# The only texts that can reach ORDER BY.
SORT_COLUMNS = {"part": "w.material", "stock": "w.stock_qty", "excess": "w.excess_value_eur"}
SORT_DIRECTIONS = {"asc": "ASC", "desc": "DESC"}


def fetch_summary() -> dict:
    """Return parts_total, excess_eur_total, reviewed_parts, and the rows `routes` and `sources`.

    A route without parts has no row. A sum over no parts is None.
    """
    settings = get_settings()
    worklist = settings.table("gold", "fact_worklist")
    totals = sql_client.run_query(f"""
        SELECT COUNT(*) AS parts_total, SUM(excess_value_eur) AS excess_eur_total,
               COUNT_IF(review_status <> 'OPEN') AS reviewed_parts
        FROM {worklist}""")
    routes = sql_client.run_query(f"""
        SELECT recommended_route AS route, COUNT(*) AS parts, SUM(excess_value_eur) AS excess_eur
        FROM {worklist} GROUP BY recommended_route""")
    sources = sql_client.run_query(f"""
        SELECT source_name AS name, CAST(source_date AS STRING) AS date
        FROM {settings.table("gold", "dim_source_date")} ORDER BY source_name""")
    return {**totals[0], "routes": routes, "sources": sources}


def fetch_page(
    plant: str | None,
    route: str | None,
    status: str | None,
    q: str | None,
    sort: str,
    direction: str,
    limit: int,
    offset: int,
) -> tuple[int, list[dict]]:
    """Return the number of parts that match the filters, and one page of them.

    A filter that is None is not applied. In `q` the characters %, _ and backslash are already
    escaped with a backslash. `sort` is a key of SORT_COLUMNS, `direction` of SORT_DIRECTIONS.
    """
    # Some part numbers exist in both plants, so the plant makes the order, and the pages, stable.
    order_by = f"{SORT_COLUMNS[sort]} {SORT_DIRECTIONS[direction]}, w.material ASC, w.plant ASC"
    settings = get_settings()
    # A backslash is written twice in a SQL text: ESCAPE '\\' names one backslash.
    source = rf"""
        FROM {settings.table("gold", "fact_worklist")} w
        JOIN {settings.table("silver", "scope_part")} s
          ON s.plant = w.plant AND s.material = w.material
        WHERE (:plant IS NULL OR w.plant = :plant)
          AND (:route IS NULL OR w.recommended_route = :route)
          AND (:status IS NULL OR w.review_status = :status)
          AND (:q IS NULL
               OR lower(w.material) LIKE concat('%', lower(:q), '%') ESCAPE '\\'
               OR lower(w.material_desc) LIKE concat('%', lower(:q), '%') ESCAPE '\\')"""
    filters = {"plant": plant, "route": route, "status": status, "q": q}
    count = sql_client.run_query(f"SELECT COUNT(*) AS total {source}", filters)
    rows = sql_client.run_query(
        f"""
        SELECT w.plant, w.material, w.material_desc, w.stock_qty, w.excess_value_eur,
               w.recommended_route, w.rework_possible, w.sell_back_possible, w.keep_possible,
               w.scrap_possible, w.bu_disposition, w.bu_agrees, w.review_status,
               (NOT s.has_sd_row) AS has_data_gap
        {source}
        ORDER BY {order_by}
        LIMIT :limit OFFSET :offset""",
        {**filters, "limit": limit, "offset": offset},
    )
    return count[0]["total"], rows
