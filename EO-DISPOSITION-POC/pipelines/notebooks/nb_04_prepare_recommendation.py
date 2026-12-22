# Databricks notebook source
# MAGIC %md
# MAGIC # nb_04_prepare_recommendation
# MAGIC
# MAGIC | Field | Value |
# MAGIC |---|---|
# MAGIC | Title | Apply rules R1 to R4 and write checks |
# MAGIC | Project | EO-DISPOSITION-POC |
# MAGIC | Feature | v1/F-04 |
# MAGIC | Owner | Operations Intelligence |
# MAGIC
# MAGIC **Purpose.** The rule engine. It applies R1 (rework), R2 (sell back to CM), R3 (keep for future demand)
# MAGIC and R4 (scrap) in this order and writes three gold tables. T-05 `fact_recommendation` holds one
# MAGIC recommendation per part with its reason and the outcomes with money. T-06 `fact_route_check` holds the
# MAGIC eight checks per part (pass, fail, not reached). T-07 `dim_source_date` holds the date of each source.
# MAGIC The BU label is never an input to a rule; `bu_agrees` only compares it with the recommendation.
# MAGIC
# MAGIC **Write mode.** Full overwrite of the three tables (`INSERT OVERWRITE`; schema, comments and grants
# MAGIC stay). The tables are small (963, 7,704 and 9 rows) and every row depends on the current silver tables, so
# MAGIC an incremental load brings no gain. A second run on the same sources gives the same rows.
# MAGIC
# MAGIC **Confidential.** `cm_price_match` and two columns of `fact_recommendation` (`sell_back_unit_price`,
# MAGIC `sell_back_recovery`) hold contract prices (BR-09). They never enter `reason` or `detail`. This notebook
# MAGIC prints row counts only.
# MAGIC
# MAGIC **How to run.** Run `nb_02_prepare_scope` and `nb_03_prepare_bom` first. Set the widgets `catalog`,
# MAGIC `schema_poc`, `schema_silver` and `schema_gold`, then run all cells. Nothing is written when a target
# MAGIC table is missing or `scope_part`, `bom_component` or `where_used_target` is empty. Then run
# MAGIC `nb_01_test_data_contract`: all 31 must pass.

# COMMAND ----------

catalog = dbutils.widgets.get("catalog")
schema_poc = dbutils.widgets.get("schema_poc")
schema_silver = dbutils.widgets.get("schema_silver")
schema_gold = dbutils.widgets.get("schema_gold")

plants = ("8200", "2900")
keep_window_start = "2024-05-01"  # R3: 24 months before the supply-and-demand date
keep_window_end_excl = "2026-05-01"
sd_snapshot_date = "2026-05-01"  # supply and demand (D-16)
le_snapshot_date = "2026-04-30"  # LE report, month-end assumed (D-16)
ROUTE_LABELS = {
    "REWORK": "Rework",
    "SELL_BACK_CM": "Sell back to CM",
    "KEEP_FUTURE_DEMAND": "Keep for future demand",
    "SCRAP": "Scrap",
}

P = f"{catalog}.{schema_poc}"
S = f"{catalog}.{schema_silver}"
G = f"{catalog}.{schema_gold}"

plants_as_text = ",".join(f"'{plant}'" for plant in plants)
route_label_whens = " ".join(f"WHEN '{route}' THEN '{label}'" for route, label in ROUTE_LABELS.items())

# COMMAND ----------


def fx_check_tables_exist(tables: list[str]) -> None:
    """Raise AssertionError for the first table in `tables` that does not exist."""
    for table in tables:
        if not spark.catalog.tableExists(table):
            raise AssertionError(f"Table {table} not found")


def fx_check_not_empty(table_name: str, where: str = "1 = 1") -> int:
    """Return the row count of `table_name` under `where`. Raises ValueError when it is 0."""
    sql_count = f"SELECT COUNT(*) AS row_count FROM {table_name} WHERE {where}"
    rows = spark.sql(sql_count).first()[0]
    if rows == 0:
        short_name = table_name.split(".")[-1]
        scope = "" if where == "1 = 1" else " (scope)"
        raise ValueError(f"{short_name}{scope}: 0 rows")
    return rows


def fx_overwrite_table(table_name: str, select_sql: str) -> int:
    """Run `INSERT OVERWRITE TABLE table_name select_sql`; return the row count of the table afterwards."""
    sql_insert = f"INSERT OVERWRITE TABLE {table_name}\n{select_sql}"
    spark.sql(sql_insert)
    sql_count = f"SELECT COUNT(*) AS row_count FROM {table_name}"
    return spark.sql(sql_count).first()[0]


def fx_check_row_parity(table_name: str, expected_rows: int) -> None:
    """Raise ValueError when the row count of `table_name` differs from `expected_rows`."""
    sql_count = f"SELECT COUNT(*) AS row_count FROM {G}.{table_name}"  # gold table, short name
    if spark.sql(sql_count).first()[0] != expected_rows:
        raise ValueError(f"{table_name} must have {expected_rows} rows")


def fx_log_step(step: str, rows: int) -> None:
    """Print `step: rows`."""
    print(f"{step}: {rows}")


# COMMAND ----------

fx_check_tables_exist([f"{G}.fact_recommendation", f"{G}.fact_route_check", f"{G}.dim_source_date"])

n_scope = fx_check_not_empty(f"{S}.scope_part")
fx_check_not_empty(f"{S}.bom_component")
fx_check_not_empty(f"{S}.where_used_target")

# COMMAND ----------

# One row per part with the facts that the rules read. bu_route is carried for bu_agrees only.
# COALESCE keeps the flags true or false when the last consumption month or the standard price is missing.
SQL_PARTS = f"""
CREATE OR REPLACE TEMPORARY VIEW v_rule_input AS
WITH c AS (
  SELECT plant, material, COUNT(*) AS component_count,
         MAX(CASE WHEN is_significant THEN component_id END) AS sig_id,
         MAX(CASE WHEN is_significant THEN price_share END) AS sig_share,
         MAX(CASE WHEN share_rank = 1 THEN price_share END) AS top_share
  FROM {S}.bom_component GROUP BY plant, material),
t AS (
  SELECT plant, material,
         COUNT_IF(has_demand) AS target_count,
         SUM(CASE WHEN has_demand THEN target_demand_18m END) AS target_demand_sum,
         COUNT_IF(has_demand AND reviewed_before) AS reviewed_count
  FROM {S}.where_used_target GROUP BY plant, material),
m AS (
  SELECT material, MAX(CASE WHEN cm_row_no = 1 THEN unit_price END) AS cm_unit_price, COUNT(*) AS cm_rows
  FROM {S}.cm_price_match GROUP BY material)
SELECT s.plant, s.material, s.material_desc, s.stock_qty, s.excess_value_eur, s.bu_route, s.is_eol,
       s.last_consumption_month, s.consumption_12m,
       COALESCE(c.component_count, 0) AS component_count, c.sig_id, c.sig_share, c.top_share,
       COALESCE(t.target_count, 0) AS target_count, t.target_demand_sum, COALESCE(t.reviewed_count, 0) AS reviewed_count,
       m.cm_unit_price, (m.cm_rows IS NOT NULL) AS on_cm_list,
       COALESCE(s.last_consumption_month >= DATE'{keep_window_start}' AND s.last_consumption_month < DATE'{keep_window_end_excl}', false) AS keep1,
       COALESCE(s.is_assembly, false) AS rw1,
       COALESCE(s.is_assembly AND COALESCE(c.component_count, 0) > 0 AND s.standard_price_local > 0, false) AS rw2
FROM {S}.scope_part s
LEFT JOIN c ON c.plant = s.plant AND c.material = s.material
LEFT JOIN t ON t.plant = s.plant AND t.material = s.material
LEFT JOIN m ON m.material = s.material
"""

# COMMAND ----------

# The rules in their order R1, R2, R3, R4. Each flag builds on the flags above it in the same SELECT.
SQL_RULE_FLAGS = """
CREATE OR REPLACE TEMPORARY VIEW v_rule_flags AS
SELECT plant, material, material_desc, stock_qty, excess_value_eur, bu_route, is_eol,
       last_consumption_month, consumption_12m, component_count, sig_id, sig_share, top_share,
       target_count, target_demand_sum, reviewed_count, cm_unit_price, on_cm_list, keep1, rw1, rw2,
       (rw2 AND sig_id IS NOT NULL) AS rw3,
       (rw3 AND target_count > 0) AS rw4,
       COALESCE(keep1 AND NOT is_eol, false) AS keep_ok,
       rw4 AS r1,
       on_cm_list AS r2,
       keep_ok AS r3,
       CASE WHEN r1 THEN 'REWORK' WHEN r2 THEN 'SELL_BACK_CM' WHEN r3 THEN 'KEEP_FUTURE_DEMAND' ELSE 'SCRAP' END AS route,
       CASE route WHEN 'REWORK' THEN 'R1' WHEN 'SELL_BACK_CM' THEN 'R2' WHEN 'KEEP_FUTURE_DEMAND' THEN 'R3' ELSE 'R4' END AS rule_id
FROM v_rule_input
"""

# COMMAND ----------

# T-05, 21 columns in the order of the table. The reason never holds a price (BR-09).
# An apostrophe inside a SQL text is written \' because Databricks drops a doubled one ('part''s' is parts).
SQL_RECOMMENDATION = f"""
SELECT
  plant, material,
  route AS recommended_route,
  rule_id,
  CASE rule_id
    WHEN 'R1' THEN concat('Rework: component ', sig_id, ' is ', CAST(ROUND(sig_share * 100) AS INT), '% of the part\\'s standard price; used in ', target_count, ' other parts that have demand',
      CASE WHEN reviewed_count > 0 THEN concat(' (', reviewed_count, ' reviewed before by engineers)') ELSE '' END, '.')
    WHEN 'R2' THEN 'Sell back to CM: the part is on the CM price list; the ME or buyer still confirms with the CM.'
    WHEN 'R3' THEN concat('Keep for future demand: last consumed in ', date_format(last_consumption_month, 'MMM yyyy'), ' at plant ', plant, ', within the last 24 months, and the part is not end-of-life in Teamcenter.')
    ELSE concat('Scrap: no rework target with demand, not on the CM price list, and ',
      CASE WHEN last_consumption_month IS NULL THEN 'no consumption month is recorded in the supply and demand data'
      WHEN keep1 AND is_eol THEN 'the part is end-of-life in Teamcenter'
      ELSE concat('the last consumption was in ', date_format(last_consumption_month, 'MMM yyyy'), ', older than 24 months') END, '.')
  END AS reason,
  r1 AS rework_possible,
  r2 AS sell_back_possible,
  r3 AS keep_possible,
  true AS scrap_possible,
  sig_id AS significant_component_id,
  sig_share AS significant_share,
  target_count,
  CASE WHEN r1 AND stock_qty > 0 THEN excess_value_eur * LEAST(1, target_demand_sum / stock_qty) END AS rework_value_kept_eur,
  CASE WHEN r2 THEN cm_unit_price END AS sell_back_unit_price,
  CASE WHEN r2 THEN cm_unit_price * stock_qty END AS sell_back_recovery,
  excess_value_eur AS keep_value_eur,
  excess_value_eur AS scrap_writeoff_eur,
  CASE WHEN consumption_12m > 0 THEN stock_qty / (consumption_12m / 12) END AS months_of_cover,
  CASE WHEN bu_route IS NULL THEN NULL ELSE (CASE route WHEN 'SELL_BACK_CM' THEN 'SELL_BACK' ELSE route END) = bu_route END AS bu_agrees,
  current_date() AS ETL_LOADDATE,
  DATE'{le_snapshot_date}' AS SOURCE_SNAPSHOT_DATE
FROM v_rule_flags
"""

# COMMAND ----------

# T-06, 8 columns in the order of the table, 8 rows per part. A check is NOT_REACHED, with detail NULL, when
# the earlier check of the same route did not pass. The detail never holds a price (BR-09).
SQL_ROUTE_CHECK = f"""
SELECT plant, material, 'KEEP_FUTURE_DEMAND' AS route, 1 AS check_no,
  'Consumed in the 24 months before 2026-05-01 (May 2024 to April 2026) at this plant' AS check_name,
  CASE WHEN keep1 THEN 'PASS' ELSE 'FAIL' END AS result,
  CASE WHEN keep1 THEN concat('Last consumption ', date_format(last_consumption_month, 'MMM yyyy'))
       WHEN last_consumption_month IS NULL THEN 'No consumption month in the supply and demand data'
       ELSE concat('Last consumption ', date_format(last_consumption_month, 'MMM yyyy'), ', older than 24 months') END AS detail,
  current_date() AS ETL_LOADDATE
FROM v_rule_flags
UNION ALL
SELECT plant, material, 'KEEP_FUTURE_DEMAND' AS route, 2 AS check_no,
  'Not end-of-life in Teamcenter' AS check_name,
  CASE WHEN NOT keep1 THEN 'NOT_REACHED' WHEN NOT is_eol THEN 'PASS' ELSE 'FAIL' END AS result,
  CASE WHEN NOT keep1 THEN NULL
       WHEN NOT is_eol THEN 'Not on the Teamcenter end-of-life list'
       ELSE 'On the Teamcenter end-of-life list' END AS detail,
  current_date() AS ETL_LOADDATE
FROM v_rule_flags
UNION ALL
SELECT plant, material, 'REWORK' AS route, 1 AS check_no,
  'Description contains ASSY or INSTL' AS check_name,
  CASE WHEN rw1 THEN 'PASS' ELSE 'FAIL' END AS result,
  CASE WHEN rw1 THEN concat('Description: ', material_desc)
       ELSE 'Description has no ASSY or INSTL' END AS detail,
  current_date() AS ETL_LOADDATE
FROM v_rule_flags
UNION ALL
SELECT plant, material, 'REWORK' AS route, 2 AS check_no,
  'Direct components and the part\\'s standard price are known' AS check_name,
  CASE WHEN NOT rw1 THEN 'NOT_REACHED' WHEN rw2 THEN 'PASS' ELSE 'FAIL' END AS result,
  CASE WHEN NOT rw1 THEN NULL
       WHEN rw2 THEN concat(component_count, ' direct components (BOM level 1)')
       ELSE 'No direct components found or the part standard price is missing' END AS detail,
  current_date() AS ETL_LOADDATE
FROM v_rule_flags
UNION ALL
SELECT plant, material, 'REWORK' AS route, 3 AS check_no,
  'One component clearly dominates the part\\'s price (at least 40% and 1.4 times the next)' AS check_name,
  CASE WHEN NOT rw2 THEN 'NOT_REACHED' WHEN rw3 THEN 'PASS' ELSE 'FAIL' END AS result,
  CASE WHEN NOT rw2 THEN NULL
       WHEN rw3 THEN concat('Component ', sig_id, ' is ', CAST(ROUND(sig_share * 100) AS INT), '% of the part\\'s standard price')
       WHEN top_share IS NULL THEN 'No component has a standard price'
       ELSE concat('No component stands out (largest share ', CAST(ROUND(top_share * 100) AS INT), '%)') END AS detail,
  current_date() AS ETL_LOADDATE
FROM v_rule_flags
UNION ALL
SELECT plant, material, 'REWORK' AS route, 4 AS check_no,
  'Another part uses that component and has demand' AS check_name,
  CASE WHEN NOT rw3 THEN 'NOT_REACHED' WHEN rw4 THEN 'PASS' ELSE 'FAIL' END AS result,
  CASE WHEN NOT rw3 THEN NULL
       WHEN rw4 THEN concat(target_count, ' other parts use it and have demand')
       ELSE concat('No other part that uses component ', sig_id, ' has demand') END AS detail,
  current_date() AS ETL_LOADDATE
FROM v_rule_flags
UNION ALL
SELECT plant, material, 'SELL_BACK_CM' AS route, 1 AS check_no,
  'The part is on the CM price list' AS check_name,
  CASE WHEN on_cm_list THEN 'PASS' ELSE 'FAIL' END AS result,
  CASE WHEN on_cm_list THEN 'On the CM price list' ELSE 'Not on the price list' END AS detail,
  current_date() AS ETL_LOADDATE
FROM v_rule_flags
UNION ALL
SELECT plant, material, 'SCRAP' AS route, 1 AS check_no,
  'No other route applies' AS check_name,
  CASE WHEN NOT (r1 OR r2 OR r3) THEN 'PASS' ELSE 'FAIL' END AS result,
  CASE WHEN NOT (r1 OR r2 OR r3) THEN 'No other route applies'
       ELSE concat('Route ', CASE route {route_label_whens} END, ' applies first') END AS detail,
  current_date() AS ETL_LOADDATE
FROM v_rule_flags
"""

# COMMAND ----------

# T-07, 5 columns in the order of the table, one row per source. Fixed dates are those of D-16.
SQL_SOURCE_DATE = f"""
SELECT source_name, source_table, source_date, date_note, current_date() AS ETL_LOADDATE
FROM VALUES
  ('Goods movements (MB51)', 'consumption_mb51', DATE'2026-05-25', 'extract date in the table comment'),
  ('Teamcenter end-of-life', 'teamcenter_eol_parts', DATE'2026-05-25', 'extract date in the table comment'),
  ('LE report', 'le_202604', DATE'{le_snapshot_date}', 'month-end of the April 2026 report; the day is assumed'),
  ('Material master per plant', 'v_material_plant',
   (SELECT to_date(substring(MAX(batchrun_date), 1, 8), 'yyyyMMdd') FROM {P}.v_material_plant WHERE plant IN ({plants_as_text})),
   'latest load of the view'),
  ('Scrap history', 'scrap_history', DATE'2026-05-25', 'extract date in the table comment'),
  ('Supply and demand', 'supply_demand_202605', DATE'{sd_snapshot_date}', 'snapshot date in the table comment'),
  ('BOM', 'v_bom', DATE'2026-11-02', 'load date of the extract'),
  ('CM price list', 'cm_price_list_2025', DATE'2025-11-04', 'date in the table comment'),
  ('Rework list', 'rework_old_new_part', (SELECT CAST(MAX(date_added) AS DATE) FROM {P}.rework_old_new_part), 'latest pair added')
  AS source_dates(source_name, source_table, source_date, date_note)
"""

# COMMAND ----------


def fx_main() -> None:
    """Create both temporary views, then overwrite T-05, T-06 and T-07; log and check the row count of each."""
    spark.sql(SQL_PARTS)
    spark.sql(SQL_RULE_FLAGS)
    fx_log_step("fact_recommendation", fx_overwrite_table(f"{G}.fact_recommendation", SQL_RECOMMENDATION))
    fx_check_row_parity("fact_recommendation", n_scope)
    fx_log_step("fact_route_check", fx_overwrite_table(f"{G}.fact_route_check", SQL_ROUTE_CHECK))
    fx_check_row_parity("fact_route_check", 8 * n_scope)
    fx_log_step("dim_source_date", fx_overwrite_table(f"{G}.dim_source_date", SQL_SOURCE_DATE))
    fx_check_row_parity("dim_source_date", 9)


# COMMAND ----------

fx_main()
