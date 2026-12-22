# Databricks notebook source
# MAGIC %md
# MAGIC # nb_05_create_gold_views
# MAGIC
# MAGIC | Field | Value |
# MAGIC |---|---|
# MAGIC | Title | Create the four gold views |
# MAGIC | Project | EO-DISPOSITION-POC |
# MAGIC | Feature | v1/F-05 |
# MAGIC | Owner | Operations Intelligence |
# MAGIC
# MAGIC **Purpose.** Creates the four gold views that the app reads, when they are missing. T-08 `fact_worklist`
# MAGIC holds one row per part with facts, recommendation and review status. T-09 `fact_keep_movement_month`
# MAGIC holds the goods issues per month. T-10 `fact_scrap_request` holds the earlier scrap requests. T-11
# MAGIC `agg_bu_agreement` compares the recommended route with the BU label.
# MAGIC
# MAGIC **Why plain views.** Each object is pure SQL over a small slice (963 parts), so nothing has to be stored
# MAGIC or refreshed, and a new ME decision shows in the worklist at once. A view holds no loaded rows, so it has
# MAGIC no audit columns.
# MAGIC
# MAGIC **Write mode.** `CREATE VIEW IF NOT EXISTS`. A view that exists is kept as it is, with its comment and
# MAGIC grants. Only a view that this run creates gets its table comment.
# MAGIC
# MAGIC **How to run.** Run `nb_04_prepare_recommendation` first. Set the widgets `catalog`, `schema_poc`,
# MAGIC `schema_silver` and `schema_gold`, then run all cells. Nothing is created when `fact_recommendation` or
# MAGIC `disposition_decision` is missing. The log shows `created` or `kept` per view. Then run
# MAGIC `nb_01_test_data_contract`: a23 and a24 must pass.

# COMMAND ----------

catalog = dbutils.widgets.get("catalog")
schema_poc = dbutils.widgets.get("schema_poc")
schema_silver = dbutils.widgets.get("schema_silver")
schema_gold = dbutils.widgets.get("schema_gold")

P = f"{catalog}.{schema_poc}"
G = f"{catalog}.{schema_gold}"

# COMMAND ----------


def fx_check_tables_exist(tables: list[str]) -> None:
    """Raise AssertionError for the first table in `tables` that does not exist."""
    for table in tables:
        if not spark.catalog.tableExists(table):
            raise AssertionError(f"Table {table} not found")


def fx_create_view_if_missing(view_name: str, create_sql: str) -> bool:
    """Run `create_sql` when `view_name` does not exist. Returns True when it created the view."""
    if spark.catalog.tableExists(view_name):
        return False
    spark.sql(create_sql)
    return True


def fx_set_view_comment(view_name: str, comment: str) -> None:
    """Set the table comment of `view_name`; `comment` must not hold an apostrophe."""
    sql_comment = f"COMMENT ON TABLE {view_name} IS '{comment}'"
    spark.sql(sql_comment)


# COMMAND ----------

fx_check_tables_exist([f"{G}.fact_recommendation", f"{P}.disposition_decision"])

# COMMAND ----------

# T-08, 18 columns, one row per part. The latest decision per part sets the review status; when two have the
# same decided_at, the larger decision_id wins. A part without a decision is OPEN.
SQL_WORKLIST = f"""
CREATE VIEW IF NOT EXISTS {catalog}.{schema_gold}.fact_worklist AS
WITH cur AS (
  SELECT plant, material, recommended_disposition, me_decision, final_disposition, decided_at
  FROM {catalog}.{schema_poc}.disposition_decision
  QUALIFY ROW_NUMBER() OVER (PARTITION BY plant, material ORDER BY decided_at DESC, decision_id DESC) = 1)
SELECT s.plant, s.material, s.material_desc, s.stock_qty, s.excess_value_eur,
  r.recommended_route, r.rule_id, r.rework_possible, r.sell_back_possible, r.keep_possible, r.scrap_possible,
  s.bu_disposition, s.bu_route, r.bu_agrees,
  CASE c.me_decision WHEN 'ACCEPTED' THEN 'ACCEPTED' WHEN 'MODIFIED' THEN 'CHANGED'
       WHEN 'REJECTED' THEN 'REJECTED' ELSE 'OPEN' END AS review_status,
  c.final_disposition, c.decided_at,
  COALESCE(c.recommended_disposition <> r.recommended_route, FALSE) AS recommendation_changed_since_review
FROM {catalog}.{schema_silver}.scope_part s
JOIN {catalog}.{schema_gold}.fact_recommendation r ON r.plant = s.plant AND r.material = s.material
LEFT JOIN cur c ON c.plant = s.plant AND c.material = s.material
"""

# COMMAND ----------

# T-09, 6 columns, one row per part, month and plant scope. H marks a goods issue; its quantity is negative,
# so the sign is turned. posting_date is a text like 31-May-24.
SQL_KEEP_MOVEMENT_MONTH = f"""
CREATE VIEW IF NOT EXISTS {catalog}.{schema_gold}.fact_keep_movement_month AS
SELECT s.plant, s.material,
  trunc(to_date(m.posting_date, 'dd-MMM-yy'), 'MM') AS movement_month,
  CASE WHEN CAST(m.plant_key AS STRING) = s.plant THEN 'THIS_PLANT' ELSE 'OTHER_PLANTS' END AS plant_scope,
  CAST(-SUM(m.quantity) AS DECIMAL(38,3)) AS issued_qty,
  COUNT(*) AS movement_count
FROM {catalog}.{schema_silver}.scope_part s
JOIN {catalog}.{schema_poc}.consumption_mb51 m ON m.material_key = s.material
WHERE m.debit_credit_ind_key = 'H'
GROUP BY s.plant, s.material, trunc(to_date(m.posting_date, 'dd-MMM-yy'), 'MM'),
  CASE WHEN CAST(m.plant_key AS STRING) = s.plant THEN 'THIS_PLANT' ELSE 'OTHER_PLANTS' END
"""

# COMMAND ----------

# T-10, 9 columns, one row per scrap request row of a part in scope, from any plant. request_total_eur is the
# total of the whole request, so it must not be summed over parts.
SQL_SCRAP_REQUEST = f"""
CREATE VIEW IF NOT EXISTS {catalog}.{schema_gold}.fact_scrap_request AS
SELECT s.plant AS part_plant, s.material, h.gsn_ia_request_id AS request_id, h.plant AS request_plant,
  CAST(h.created_on AS DATE) AS created_date, CAST(h.pstng_date AS DATE) AS posting_date,
  h.quantity, h.status_description AS status, h.total_extended_cost_eur AS request_total_eur
FROM {catalog}.{schema_silver}.scope_part s
JOIN {catalog}.{schema_poc}.scrap_history h ON h.material = s.material
"""

# COMMAND ----------

# T-11, 4 columns, one row per plant and recommended route. Parts without a decided BU label are left out.
SQL_BU_AGREEMENT = f"""
CREATE VIEW IF NOT EXISTS {catalog}.{schema_gold}.agg_bu_agreement AS
SELECT plant, recommended_route, COUNT(*) AS parts_with_bu_label,
  SUM(CASE WHEN bu_agrees THEN 1 ELSE 0 END) AS parts_agree
FROM {catalog}.{schema_gold}.fact_recommendation WHERE bu_agrees IS NOT NULL GROUP BY plant, recommended_route
"""

# COMMAND ----------

# (view, statement, table comment) in the order of creation.
GOLD_VIEWS = [
    (
        "fact_worklist",
        SQL_WORKLIST,
        "Worklist row per part: facts, recommendation and current review status",
    ),
    (
        "fact_keep_movement_month",
        SQL_KEEP_MOVEMENT_MONTH,
        "Goods issues (MB51) per month for parts in scope; evidence for Keep only",
    ),
    (
        "fact_scrap_request",
        SQL_SCRAP_REQUEST,
        "Scrap requests (ZMM_GSNIA) for the parts in scope; request_total_eur is the total of the whole request",
    ),
    (
        "agg_bu_agreement",
        SQL_BU_AGREEMENT,
        "Agreement of the recommended route with the BU label, parts that carry a decided BU label",
    ),
]

# COMMAND ----------


def fx_main() -> None:
    """Create each missing gold view and set its comment; print `created` or `kept` per view."""
    for name, create_sql, comment in GOLD_VIEWS:
        created = fx_create_view_if_missing(f"{G}.{name}", create_sql)
        if created:
            fx_set_view_comment(f"{G}.{name}", comment)
        print(f"{name}: {'created' if created else 'kept'}")


# COMMAND ----------

fx_main()
