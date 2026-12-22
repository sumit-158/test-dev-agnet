# Databricks notebook source
# MAGIC %md
# MAGIC # nb_02_prepare_scope
# MAGIC
# MAGIC | Field | Value |
# MAGIC |---|---|
# MAGIC | Title | Prepare scope parts and CM price match |
# MAGIC | Project | EO-DISPOSITION-POC |
# MAGIC | Feature | v1/F-02 |
# MAGIC | Owner | Operations Intelligence |
# MAGIC
# MAGIC **Purpose.** Writes two silver tables. T-01 `scope_part` holds one row per plant and part in scope
# MAGIC (LE report, main category Risk, excess value from the minimum on) with every fact that the rules
# MAGIC and screens need. T-04 `cm_price_match` holds the CM price rows of those parts, lowest price first.
# MAGIC
# MAGIC **Write mode.** Full overwrite of both tables (`INSERT OVERWRITE`; schema, comments and grants stay).
# MAGIC The slice is small (963 rows in `scope_part`) and comes from one monthly snapshot, so an incremental
# MAGIC load brings no gain. A second run on the same sources gives the same rows.
# MAGIC
# MAGIC **Confidential.** `cm_price_match` holds contract prices (BR-09). This notebook prints row counts only.
# MAGIC
# MAGIC **How to run.** Set the widgets `catalog`, `schema_poc` and `schema_silver`, then run all cells.
# MAGIC Nothing is written when a source is empty or a target table is missing. Then run
# MAGIC `nb_01_test_data_contract`: a01 to a10 must pass.

# COMMAND ----------

catalog = dbutils.widgets.get("catalog")
schema_poc = dbutils.widgets.get("schema_poc")
schema_silver = dbutils.widgets.get("schema_silver")

plants = ("8200", "2900")
min_excess_eur = 10000
le_snapshot_date = "2026-04-30"  # LE report, month-end assumed (D-16)
keep_window_start = "2024-05-01"  # not used in this notebook, documents D-16
last_consumption_format = "yyyy-M-d"

P = f"{catalog}.{schema_poc}"
S = f"{catalog}.{schema_silver}"

plants_as_text = ",".join(f"'{plant}'" for plant in plants)  # LE report and material master
plants_as_number = ",".join(plants)  # supply and demand stores the plant as a number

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


def fx_log_step(step: str, rows: int) -> None:
    """Print `step: rows`."""
    print(f"{step}: {rows}")


# COMMAND ----------

fx_check_tables_exist([f"{S}.scope_part", f"{S}.cm_price_match"])

fx_check_not_empty(f"{P}.le_202604", f"plant IN ({plants_as_text}) AND main_category = 'Risk'")
fx_check_not_empty(f"{P}.supply_demand_202605", f"plant IN ({plants_as_number})")
fx_check_not_empty(f"{P}.v_material_plant", f"plant IN ({plants_as_text})")
fx_check_not_empty(f"{P}.cm_price_list_2025")
fx_check_not_empty(f"{P}.teamcenter_eol_parts")

# COMMAND ----------

# T-01, 25 columns in the order of the table. month_year_last_consumption is month.year as a number:
# 1.2025 is January 2025, 10.2025 is October 2025.
SQL_SCOPE_PART = f"""
WITH eol AS (SELECT DISTINCT id FROM {P}.teamcenter_eol_parts)
SELECT
  le.plant, le.material, le.material_desc,
  (upper(le.material_desc) LIKE '%ASSY%' OR upper(le.material_desc) LIKE '%INSTL%') AS is_assembly,
  le.total_valuated_stock_qty AS stock_qty,
  le.excess_value_18_months_demand AS excess_value_eur,
  le.bu_disposition,
  CASE le.bu_disposition
    WHEN 'Opportunity for Future Demand' THEN 'KEEP_FUTURE_DEMAND'
    WHEN 'Rework' THEN 'REWORK'
    WHEN 'Sell to CM' THEN 'SELL_BACK'
    WHEN 'Sell to Vendor' THEN 'SELL_BACK'
    WHEN 'Proposed to Scrap' THEN 'SCRAP' END AS bu_route,
  le.x_plant_material_status, le.kpu_description, le.vendor_desc,
  le.`18_mths_demand` AS demand_18m_plant,
  le.total_global_18_months_demand AS demand_18m_global,
  le.`12_mths_consumption` AS consumption_12m,
  (sd.material IS NOT NULL) AS has_sd_row,
  (mp.material IS NOT NULL) AS has_material_plant_row,
  COALESCE(mp.procurement_type, sd.procurement_type) AS procurement_type,
  CASE WHEN sd.month_year_last_consumption IS NULL THEN NULL ELSE
    try_to_date(concat(CAST(CAST(ROUND((sd.month_year_last_consumption - FLOOR(sd.month_year_last_consumption)) * 10000) AS INT) AS STRING),
                       '-', CAST(CAST(FLOOR(sd.month_year_last_consumption) AS INT) AS STRING), '-1'), '{last_consumption_format}') END AS last_consumption_month,
  mp.standard_price AS standard_price_local,
  mp.currency,
  sd.standard_price_eur,
  mp.pdt AS lead_time_days,
  (eol.id IS NOT NULL) AS is_eol,
  current_date() AS ETL_LOADDATE,
  DATE'{le_snapshot_date}' AS SOURCE_SNAPSHOT_DATE
FROM {P}.le_202604 le
LEFT JOIN {P}.supply_demand_202605 sd
  ON CAST(sd.plant AS STRING) = le.plant AND sd.material = le.material
LEFT JOIN {P}.v_material_plant mp
  ON mp.plant = le.plant AND mp.material = le.material
LEFT JOIN eol ON eol.id = le.material
WHERE le.plant IN ({plants_as_text}) AND le.main_category = 'Risk'
  AND le.excess_value_18_months_demand >= {min_excess_eur}
"""

# COMMAND ----------

# T-04, 9 columns in the order of the table. A price text that is not a number stays as a row with
# unit_price NULL. 2025-11-04 is the date of the CM price list (D-16).
SQL_CM_PRICE_MATCH = f"""
WITH p AS (
  SELECT cm.asm_part_no AS material, NULLIF(trim(cm.mfr), '') AS cm_name,
         try_cast(replace(cm.unit_price_2025, ',', '') AS DECIMAL(18,6)) AS unit_price,
         cm.unit_price_2025 AS unit_price_raw, cm.lead_time AS lead_time_days
  FROM {P}.cm_price_list_2025 cm
  WHERE cm.asm_part_no IN (SELECT DISTINCT material FROM {S}.scope_part))
SELECT material,
  CAST(ROW_NUMBER() OVER (PARTITION BY material ORDER BY unit_price ASC NULLS LAST, cm_name ASC NULLS LAST, unit_price_raw) AS INT) AS cm_row_no,
  cm_name, unit_price, unit_price_raw, lead_time_days,
  (unit_price IS NOT NULL AND unit_price = MIN(unit_price) OVER (PARTITION BY material)) AS is_lowest_price,
  current_date() AS ETL_LOADDATE,
  DATE'2025-11-04' AS SOURCE_SNAPSHOT_DATE
FROM p
"""

# COMMAND ----------


def fx_main() -> None:
    """Overwrite T-01, then T-04, which reads T-01; log the row count of each."""
    fx_log_step("scope_part", fx_overwrite_table(f"{S}.scope_part", SQL_SCOPE_PART))
    fx_log_step("cm_price_match", fx_overwrite_table(f"{S}.cm_price_match", SQL_CM_PRICE_MATCH))


# COMMAND ----------

fx_main()
