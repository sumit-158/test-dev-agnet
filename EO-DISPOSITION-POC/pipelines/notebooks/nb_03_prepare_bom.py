# Databricks notebook source
# MAGIC %md
# MAGIC # nb_03_prepare_bom
# MAGIC
# MAGIC | Field | Value |
# MAGIC |---|---|
# MAGIC | Title | Prepare BOM components and where-used targets |
# MAGIC | Project | EO-DISPOSITION-POC |
# MAGIC | Feature | v1/F-03 |
# MAGIC | Owner | Operations Intelligence |
# MAGIC
# MAGIC **Purpose.** Writes two silver tables for rule R1 (rework). T-02 `bom_component` holds the direct
# MAGIC components (BOM level 1) of each assembly in scope, with their share of the part's standard price and
# MAGIC the one significant component. T-03 `where_used_target` holds the other parts that use that
# MAGIC significant component directly, with their demand and rank.
# MAGIC
# MAGIC **Write mode.** Full overwrite of both tables (`INSERT OVERWRITE`; schema, comments and grants stay).
# MAGIC Both tables are small (T-03 has about 4,250 rows) and come from one BOM snapshot, so an incremental
# MAGIC load brings no gain. A second run on the same sources gives the same rows.
# MAGIC
# MAGIC **BOM reads.** `v_bom` has about 1.1 billion rows and is not clustered. It is read in place, always with
# MAGIC `level = 1` and a filter on `top_level_id` or `child_id`. The two printed EXPLAIN texts show these filters
# MAGIC and go into the pull request.
# MAGIC
# MAGIC **How to run.** Run `nb_02_prepare_scope` first. Set the widgets `catalog`, `schema_poc` and
# MAGIC `schema_silver`, then run all cells. Nothing is written when a target table is missing, `scope_part` has
# MAGIC no assembly or the BOM load date is not the expected one. Then run `nb_01_test_data_contract`: a11 to
# MAGIC a16, a26 and a28 must pass.

# COMMAND ----------

catalog = dbutils.widgets.get("catalog")
schema_poc = dbutils.widgets.get("schema_poc")
schema_silver = dbutils.widgets.get("schema_silver")

SIGNIFICANT_MIN_SHARE = 0.40  # smallest share of the part's standard price (D-04)
SIGNIFICANT_DOMINANCE_RATIO = 1.4  # smallest ratio to the second largest share (D-04)
bom_snapshot_date = "2026-11-02"  # load date of v_bom

P = f"{catalog}.{schema_poc}"
S = f"{catalog}.{schema_silver}"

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


def fx_check_bom_load_date(expected: str) -> None:
    """Raise ValueError when `SELECT DISTINCT etl_loaddate FROM v_bom WHERE top_level_id = '1240-730-01' AND level = 1` is not exactly `expected`."""
    sql_load_date = f"SELECT DISTINCT etl_loaddate FROM {P}.v_bom WHERE top_level_id = '1240-730-01' AND level = 1"
    load_dates = sorted(str(row[0]) for row in spark.sql(sql_load_date).collect())
    if load_dates != [expected]:
        raise ValueError(f"v_bom load date {', '.join(load_dates) or 'none'} differs from {expected}")


def fx_explain(select_sql: str) -> str:
    """Return the text of `EXPLAIN FORMATTED <select_sql>`; printed once per BOM statement for the pull request."""
    sql_explain = f"EXPLAIN FORMATTED {select_sql}"
    return spark.sql(sql_explain).first()[0]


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

fx_check_tables_exist([f"{S}.bom_component", f"{S}.where_used_target"])

fx_check_not_empty(f"{S}.scope_part", "is_assembly")
fx_check_bom_load_date(bom_snapshot_date)

# COMMAND ----------

# T-02, 12 columns in the order of the table. Corrections to the plan's SQL, approved 2026-12-22:
# C1: BOM rows without a component number are skipped; part 1202-831-01 has only such a row and would
#     count as an assembly with components (162 instead of 161).
# C2: one row per component; when the BOM lists it with different quantities, the larger one counts,
#     never the sum.
SQL_BOM_COMPONENT = f"""
WITH parts AS (
  SELECT plant, material, standard_price_local AS part_price
  FROM {S}.scope_part WHERE is_assembly),
comp AS (
  SELECT b.top_level_id AS material, b.child_id AS component_id, MAX(b.child_quantity) AS component_qty
  FROM {P}.v_bom b
  WHERE b.level = 1 AND b.child_id IS NOT NULL AND b.top_level_id IN (SELECT material FROM parts)
  GROUP BY b.top_level_id, b.child_id),
priced AS (
  SELECT p.plant, c.material, c.component_id, c.component_qty, p.part_price,
         CASE WHEN mp.standard_price > 0 THEN mp.standard_price END AS component_price_local
  FROM parts p JOIN comp c ON c.material = p.material
  LEFT JOIN {P}.v_material_plant mp ON mp.plant = p.plant AND mp.material = c.component_id),
valued AS (
  SELECT plant, material, component_id, component_qty, component_price_local,
         component_qty * component_price_local AS component_value_local,
         CASE WHEN component_price_local IS NOT NULL AND part_price > 0
              THEN component_qty * component_price_local / part_price END AS price_share,
         (component_price_local IS NOT NULL) AS has_price
  FROM priced),
ranked AS (
  SELECT plant, material, component_id, component_qty, component_price_local, component_value_local,
         price_share, has_price,
         CASE WHEN has_price AND price_share IS NOT NULL
              THEN ROW_NUMBER() OVER (PARTITION BY plant, material
                     ORDER BY CASE WHEN has_price AND price_share IS NOT NULL THEN 0 ELSE 1 END, price_share DESC, component_id) END AS share_rank
  FROM valued),
final AS (
  SELECT plant, material, component_id, component_qty, component_price_local, component_value_local,
         price_share, has_price, share_rank,
         MAX(CASE WHEN share_rank = 2 THEN price_share END) OVER (PARTITION BY plant, material) AS second_share
  FROM ranked)
SELECT plant, material, component_id, component_qty, component_price_local, component_value_local,
  price_share, has_price, CAST(share_rank AS INT) AS share_rank,
  COALESCE(share_rank = 1 AND price_share >= {SIGNIFICANT_MIN_SHARE}
     AND price_share >= {SIGNIFICANT_DOMINANCE_RATIO} * COALESCE(second_share, 0), false) AS is_significant,
  current_date() AS ETL_LOADDATE, DATE'{bom_snapshot_date}' AS SOURCE_SNAPSHOT_DATE
FROM final
"""

# COMMAND ----------

# T-03, 16 columns in the order of the table. Corrections to the plan's SQL, approved 2026-12-22:
# C2: when the BOM of a target lists the component with different quantities, the larger one counts,
#     never the sum.
# C3: only targets with demand are ranked among each other, so the ranks have no gaps.
# C4: a target price that is missing or 0 stays blank and does not show as 0.
SQL_WHERE_USED = f"""
WITH sig AS (
  SELECT c.plant, c.material, c.component_id, c.component_price_local AS comp_price, s.stock_qty
  FROM {S}.bom_component c
  JOIN {S}.scope_part s ON s.plant = c.plant AND s.material = c.material
  WHERE c.is_significant),
used AS (
  SELECT g.plant, g.material, g.component_id, g.comp_price, g.stock_qty, u.target_id,
         MAX(u.child_quantity) AS target_component_qty
  FROM sig g
  JOIN (SELECT DISTINCT top_level_id AS target_id, child_id, child_quantity
        FROM {P}.v_bom
        WHERE level = 1 AND child_id IN (SELECT DISTINCT component_id FROM sig)) u
    ON u.child_id = g.component_id AND u.target_id <> g.material
  GROUP BY g.plant, g.material, g.component_id, g.comp_price, g.stock_qty, u.target_id),
enriched AS (
  SELECT u.plant, u.material, u.component_id, u.target_id, u.stock_qty,
         mp.material_desc AS target_desc, u.target_component_qty,
         CASE WHEN mp.standard_price > 0 THEN mp.standard_price END AS target_price_local,
         CASE WHEN mp.standard_price > 0 THEN u.target_component_qty * u.comp_price / mp.standard_price END AS target_share,
         CAST(COALESCE(sd.quantity_required_demand, 0) AS DOUBLE) AS target_demand_18m,
         (r.old_pn IS NOT NULL) AS reviewed_before
  FROM used u
  LEFT JOIN {P}.v_material_plant mp ON mp.plant = u.plant AND mp.material = u.target_id
  LEFT JOIN {P}.supply_demand_202605 sd ON CAST(sd.plant AS STRING) = u.plant AND sd.material = u.target_id
  LEFT JOIN (SELECT DISTINCT CAST(plant AS STRING) AS plant, old_pn, new_pn FROM {P}.rework_old_new_part) r
    ON r.plant = u.plant AND r.old_pn = u.material AND r.new_pn = u.target_id)
SELECT plant, material, component_id, target_id, target_desc, target_component_qty, target_price_local, target_share,
  target_demand_18m, (target_demand_18m > 0) AS has_demand,
  CAST(CASE WHEN target_demand_18m > 0 THEN LEAST(target_demand_18m, stock_qty) ELSE 0 END AS DECIMAL(38,3)) AS covered_units,
  (target_demand_18m > 0 AND target_demand_18m >= stock_qty) AS covers_stock_all,
  reviewed_before,
  CASE WHEN target_demand_18m > 0 THEN CAST(ROW_NUMBER() OVER (PARTITION BY plant, material, (target_demand_18m > 0)
       ORDER BY reviewed_before DESC, target_share DESC NULLS LAST, target_id) AS INT) END AS target_rank,
  current_date() AS ETL_LOADDATE, DATE'{bom_snapshot_date}' AS SOURCE_SNAPSHOT_DATE
FROM enriched
"""

# COMMAND ----------


def fx_main() -> None:
    """Print both query plans, then overwrite T-02 and T-03, which reads T-02; log the row count of each."""
    print(fx_explain(SQL_BOM_COMPONENT))
    print(fx_explain(SQL_WHERE_USED))
    fx_log_step("bom_component", fx_overwrite_table(f"{S}.bom_component", SQL_BOM_COMPONENT))
    fx_log_step("where_used_target", fx_overwrite_table(f"{S}.where_used_target", SQL_WHERE_USED))


# COMMAND ----------

fx_main()
