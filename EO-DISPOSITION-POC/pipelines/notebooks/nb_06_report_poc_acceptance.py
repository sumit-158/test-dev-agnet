# Databricks notebook source
# MAGIC %md
# MAGIC # nb_06_report_poc_acceptance
# MAGIC
# MAGIC | Field | Value |
# MAGIC |---|---|
# MAGIC | Title | PoC acceptance report |
# MAGIC | Project | EO-DISPOSITION-POC |
# MAGIC | Feature | v3/F-04 |
# MAGIC | Owner | Operations Intelligence |
# MAGIC
# MAGIC **Purpose.** Reports the PoC success criteria of PRD A.7 in six lines `ACCEPTANCE <name>=<value>`, always
# MAGIC in the order below. It reads only and writes nothing.
# MAGIC
# MAGIC | Line | Meaning |
# MAGIC |---|---|
# MAGIC | `recommendations_with_reason` | Parts with a reason / all parts in `fact_recommendation`; expected `963/963` |
# MAGIC | `example1` | `PASS` or `FAIL`: part 1240-730-01 is REWORK and its three known targets have the expected demand |
# MAGIC | `example2` | `PASS` or `FAIL`: part 1300-337-01 is REWORK and its five reviewed targets have demand |
# MAGIC | `review_time` | Count, mean, median and max of the measured minutes per part, or `not measured` |
# MAGIC | `bu_agreement` | Parts where the recommendation agrees with the BU label / parts with a decided BU label |
# MAGIC | `me_decisions` | Parts per ME decision, latest decision per part, or `none yet` |
# MAGIC
# MAGIC The review time has no pass or fail: PRD A.7 says "about 5 minutes", so people judge it. The notebook
# MAGIC does not stop at a `FAIL`; read all six lines. Below them is the BU agreement per plant and route.
# MAGIC
# MAGIC **How to run.** Run it by hand after `nb_01_test_data_contract` passed. Set the widgets `catalog`,
# MAGIC `schema_poc`, `schema_silver` and `schema_gold`, then run all cells. After the ME sessions, type the
# MAGIC measured minutes per part into `review_minutes` and run again: numbers above 0 with commas between them
# MAGIC and a point for decimals, for example `6,4.5,5`. Leave it empty when nothing was measured. Paste the six
# MAGIC lines into the PoC report.

# COMMAND ----------

import math
import statistics

# Optional parameter: the widget exists also in a run that does not pass it; a given value wins.
dbutils.widgets.text("review_minutes", "", "Review minutes per part (6,4,5)")

catalog = dbutils.widgets.get("catalog")
schema_poc = dbutils.widgets.get("schema_poc")
schema_silver = dbutils.widgets.get("schema_silver")
schema_gold = dbutils.widgets.get("schema_gold")
review_minutes = dbutils.widgets.get("review_minutes")

P = f"{catalog}.{schema_poc}"
S = f"{catalog}.{schema_silver}"
G = f"{catalog}.{schema_gold}"

# COMMAND ----------


def fx_check_tables_exist(tables: list[str]) -> None:
    """Raise AssertionError for the first table in `tables` that does not exist."""
    for table in tables:
        if not spark.catalog.tableExists(table):
            raise AssertionError(f"Table {table} not found")


def fx_check_not_empty(table_name: str) -> None:
    """Raise ValueError when `table_name` has no rows."""
    sql_count = f"SELECT COUNT(*) AS row_count FROM {table_name}"
    if spark.sql(sql_count).first()[0] == 0:
        raise ValueError(f"{table_name.split('.')[-1]}: 0 rows")


def fx_run_scalar(sql: str) -> str:
    """Return the one value of `sql` (one row, one column) as text. Raises ValueError when it is NULL."""
    value = spark.sql(sql).first()[0]
    if value is None:
        raise ValueError(f"The query returned NULL: {sql.strip()}")
    return str(value)


def fx_report_line(name: str, value: str) -> None:
    """Print one line of the report."""
    print(f"ACCEPTANCE {name}={value}")


def fx_parse_minutes(text: str) -> list[float]:
    """Return the comma-separated minutes in `text`, [] when it is empty. Raises ValueError for any other text."""
    if not text.strip():
        return []
    try:
        minutes = [float(part) for part in text.split(",")]
    except ValueError:
        minutes = [math.nan]
    # float() reads 1_0 as 10; nan and inf fail the range test.
    if "_" in text or not all(0 < value < math.inf for value in minutes):
        raise ValueError("review_minutes must be numbers")
    return minutes


def fx_one_decimal(value: float) -> str:
    """Return the positive `value` with one decimal, rounded half up like ROUND in SQL (5.25 gives 5.3)."""
    return f"{math.floor(value * 10 + 0.5) / 10:.1f}"


def fx_summarize_minutes(minutes: list[float]) -> str:
    """Return count, mean, median and max of `minutes`, or `not measured` for an empty list."""
    if not minutes:
        return "not measured"
    mean = fx_one_decimal(statistics.mean(minutes))
    median = fx_one_decimal(statistics.median(minutes))
    return f"n={len(minutes)};mean={mean};median={median};max={fx_one_decimal(max(minutes))}"


# COMMAND ----------

# The typed text is checked first, so that a typing error shows before any query runs.
measured_minutes = fx_parse_minutes(review_minutes)

REQUIRED_TABLES = [
    f"{G}.fact_recommendation",  # T-05
    f"{S}.where_used_target",  # T-03
    f"{G}.agg_bu_agreement",  # T-11 (view)
    f"{P}.disposition_decision",  # T-12, may be empty
]

fx_check_tables_exist(REQUIRED_TABLES)
fx_check_not_empty(f"{G}.fact_recommendation")

# COMMAND ----------

SQL_RECOMMENDATIONS_WITH_REASON = f"""
SELECT concat(COUNT_IF(reason IS NOT NULL AND length(trim(reason)) > 0), '/', COUNT(*))
FROM {G}.fact_recommendation
"""

# COMMAND ----------

# PRD worked example 1. The set of target=has_demand must be exactly the expected one, so a missing target, an
# unknown demand (null) and a second row with another value all give FAIL.
SQL_EXAMPLE1 = f"""
SELECT CASE WHEN
  (SELECT COUNT(*) FROM {G}.fact_recommendation
   WHERE plant = '8200' AND material = '1240-730-01' AND recommended_route = 'REWORK') = 1
  AND
  (SELECT array_join(array_sort(collect_set(
     concat(target_id, '=', COALESCE(CAST(has_demand AS STRING), 'null')))), ';')
   FROM {S}.where_used_target
   WHERE plant = '8200' AND material = '1240-730-01'
     AND target_id IN ('1265-550-01', '1276-172-01', '1272-083-01'))
  = '1265-550-01=true;1272-083-01=false;1276-172-01=true'
  THEN 'PASS' ELSE 'FAIL' END
"""

# COMMAND ----------

# PRD worked example 2. All five targets that engineers reviewed before must have demand.
SQL_EXAMPLE2 = f"""
SELECT CASE WHEN
  (SELECT COUNT(*) FROM {G}.fact_recommendation
   WHERE plant = '8200' AND material = '1300-337-01' AND recommended_route = 'REWORK') = 1
  AND
  (SELECT COUNT(DISTINCT target_id) FROM {S}.where_used_target
   WHERE plant = '8200' AND material = '1300-337-01' AND reviewed_before AND has_demand
     AND target_id IN ('1210-288-01', '1223-482-01', '1281-196-01', '1265-550-01', '1316-789-01')) = 5
  THEN 'PASS' ELSE 'FAIL' END
"""

# COMMAND ----------

# T-11 holds only parts with a decided BU label. Without such a part the sums are NULL or 0.
SQL_BU_AGREEMENT = f"""
SELECT CASE WHEN COALESCE(SUM(parts_with_bu_label), 0) = 0 THEN '0/0=n/a'
  ELSE concat(SUM(parts_agree), '/', SUM(parts_with_bu_label), '=',
    round(100 * SUM(parts_agree) / SUM(parts_with_bu_label), 1), '%') END
FROM {G}.agg_bu_agreement
"""

SQL_BU_AGREEMENT_TABLE = f"""
SELECT plant, recommended_route, parts_with_bu_label, parts_agree
FROM {G}.agg_bu_agreement
ORDER BY plant, recommended_route
"""

# COMMAND ----------

# The latest decision per part counts, with the same order as in the view fact_worklist: when two have the same
# decided_at, the larger decision_id wins.
SQL_ME_DECISIONS = f"""
WITH cur AS (
  SELECT me_decision
  FROM {P}.disposition_decision
  QUALIFY ROW_NUMBER() OVER (PARTITION BY plant, material ORDER BY decided_at DESC, decision_id DESC) = 1)
SELECT CASE WHEN COUNT(*) = 0 THEN 'none yet'
  ELSE concat('ACCEPTED=', COUNT_IF(me_decision = 'ACCEPTED'),
    ';MODIFIED=', COUNT_IF(me_decision = 'MODIFIED'),
    ';REJECTED=', COUNT_IF(me_decision = 'REJECTED')) END
FROM cur
"""

# COMMAND ----------


def fx_main() -> None:
    """Print the six report lines in their fixed order, then show the BU agreement per plant and route."""
    fx_report_line("recommendations_with_reason", fx_run_scalar(SQL_RECOMMENDATIONS_WITH_REASON))
    fx_report_line("example1", fx_run_scalar(SQL_EXAMPLE1))
    fx_report_line("example2", fx_run_scalar(SQL_EXAMPLE2))
    fx_report_line("review_time", fx_summarize_minutes(measured_minutes))
    fx_report_line("bu_agreement", fx_run_scalar(SQL_BU_AGREEMENT))
    fx_report_line("me_decisions", fx_run_scalar(SQL_ME_DECISIONS))
    display(spark.sql(SQL_BU_AGREEMENT_TABLE))  # noqa: F821 (Databricks defines display)


# COMMAND ----------

fx_main()
