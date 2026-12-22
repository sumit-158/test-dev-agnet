# Databricks notebook source
# MAGIC %md
# MAGIC # nb_01_test_data_contract
# MAGIC
# MAGIC | Field | Value |
# MAGIC |---|---|
# MAGIC | Title | Pin the data layer with SQL assertions |
# MAGIC | Project | EO-DISPOSITION-POC |
# MAGIC | Feature | v1/F-01 |
# MAGIC | Owner | Operations Intelligence |
# MAGIC
# MAGIC **Purpose.** Test-only notebook. It pins the content of the silver and gold objects T-01 to T-11
# MAGIC and the columns of T-12 with 31 SQL assertions, including PRD worked examples 1 (a25, a26) and
# MAGIC 2 (a27, a28). It passes on the existing objects and must pass again after each rebuild by
# MAGIC `nb_02` to `nb_05`. It reads only and writes nothing.
# MAGIC
# MAGIC **How to run.** Set the four widgets `catalog`, `schema_poc`, `schema_silver` and `schema_gold`,
# MAGIC then run all cells. The last printed line is `31 passed, 0 failed`; any failure raises
# MAGIC `AssertionError` after all assertions ran. Never fix a failure by editing an expected value.

# COMMAND ----------

catalog = dbutils.widgets.get("catalog")
schema_poc = dbutils.widgets.get("schema_poc")
schema_silver = dbutils.widgets.get("schema_silver")
schema_gold = dbutils.widgets.get("schema_gold")

S = f"{catalog}.{schema_silver}"
G = f"{catalog}.{schema_gold}"
P = f"{catalog}.{schema_poc}"

EXPECTED_ASSERTIONS = 31

# COMMAND ----------


def fx_check_tables_exist(tables: list[str]) -> None:
    """Raise AssertionError for the first table or view in `tables` that does not exist."""
    for table in tables:
        if not spark.catalog.tableExists(table):
            raise AssertionError(f"Table {table} not found")


def fx_assert_sql(name: str, sql: str, expected: str) -> dict:
    """Run `sql` (one row, one column), compare str(value) with `expected`. Returns {"name", "expected", "actual", "ok"}."""
    ok = False
    try:
        rows = spark.sql(sql).collect()
    except Exception as error:  # recorded as a failure, so that the other assertions still run
        message = " ".join(str(error).split())
        actual = f"{type(error).__name__}: {message}"
    else:
        if not rows:
            actual = "no row"
        elif len(rows) > 1:
            actual = f"{len(rows)} rows"
        else:
            value = rows[0][0]
            actual = str(value)
            ok = value is not None and actual == expected
    return {"name": name, "expected": expected, "actual": actual, "ok": ok}


def fx_report(results: list[dict]) -> None:
    """Print one line per assertion and `N passed, M failed`; raise AssertionError when M > 0."""
    failures = []
    for result in results:
        if result["ok"]:
            print(f"{result['name']}: ok")
        else:
            line = f"{result['name']}: expected {result['expected']}, actual {result['actual']}"
            failures.append(line)
            print(line)
    summary = f"{len(results) - len(failures)} passed, {len(failures)} failed"
    print(summary)
    if len(results) != EXPECTED_ASSERTIONS:
        failures.append(f"expected {EXPECTED_ASSERTIONS} assertions, actual {len(results)}")
    if failures:
        raise AssertionError("\n".join([summary, *failures]))


# COMMAND ----------

REQUIRED_TABLES = [
    f"{S}.scope_part",  # T-01
    f"{S}.bom_component",  # T-02
    f"{S}.where_used_target",  # T-03
    f"{S}.cm_price_match",  # T-04
    f"{G}.fact_recommendation",  # T-05
    f"{G}.fact_route_check",  # T-06
    f"{G}.dim_source_date",  # T-07
    f"{G}.fact_worklist",  # T-08 (view)
    f"{G}.fact_keep_movement_month",  # T-09 (view)
    f"{G}.fact_scrap_request",  # T-10 (view)
    f"{G}.agg_bu_agreement",  # T-11 (view)
    f"{P}.disposition_decision",  # T-12
]

fx_check_tables_exist(REQUIRED_TABLES)

# COMMAND ----------

# (name, sql, expected); every query returns one row with one column
ASSERTIONS = [
    (
        "a01 scope_row_count",
        f"SELECT COUNT(*) FROM {S}.scope_part",
        "963",
    ),
    (
        "a02 scope_key_unique",
        f"SELECT COUNT(*) - COUNT(DISTINCT plant, material) FROM {S}.scope_part",
        "0",
    ),
    (
        "a03 scope_key_not_null",
        f"SELECT COUNT_IF(plant IS NULL OR material IS NULL) FROM {S}.scope_part",
        "0",
    ),
    (
        "a04 scope_excess_total",
        f"SELECT CAST(ROUND(SUM(excess_value_eur)) AS BIGINT) FROM {S}.scope_part",
        "43456747",
    ),
    (
        "a05 scope_assemblies",
        f"SELECT COUNT_IF(is_assembly) FROM {S}.scope_part",
        "183",
    ),
    (
        "a06 scope_no_sd_row",
        f"SELECT COUNT_IF(NOT has_sd_row) FROM {S}.scope_part",
        "120",
    ),
    (
        "a07 scope_no_mp_row",
        f"SELECT COUNT_IF(NOT has_material_plant_row) FROM {S}.scope_part",
        "18",
    ),
    (
        "a08 scope_min_excess",
        f"SELECT MIN(excess_value_eur) >= 10000 FROM {S}.scope_part",
        "True",
    ),
    (
        "a09 cm_parts",
        f"SELECT COUNT(DISTINCT material) FROM {S}.cm_price_match",
        "31",
    ),
    (
        "a10 cm_row_unique",
        f"SELECT COUNT(*) - COUNT(DISTINCT material, cm_row_no) FROM {S}.cm_price_match",
        "0",
    ),
    (
        "a11 bom_assemblies",
        f"SELECT COUNT(DISTINCT plant, material) FROM {S}.bom_component",
        "161",
    ),
    (
        "a12 bom_example_counts",
        f"SELECT array_join(transform(array_sort(collect_list(struct(material, n))), x -> concat(x.material, '=', x.n)), ';') FROM (SELECT material, COUNT(*) n FROM {S}.bom_component WHERE plant='8200' AND material IN ('1240-730-01','1300-337-01') GROUP BY material)",
        "1240-730-01=51;1300-337-01=47",
    ),
    (
        "a13 bom_significant_parts",
        f"SELECT COUNT(DISTINCT plant, material) FROM {S}.bom_component WHERE is_significant",
        "40",
    ),
    (
        "a14 bom_one_significant",
        f"SELECT COALESCE(MAX(n),0) FROM (SELECT COUNT(*) n FROM {S}.bom_component WHERE is_significant GROUP BY plant, material)",
        "1",
    ),
    (
        "a15 where_used_rows",
        f"SELECT COUNT(*) FROM {S}.where_used_target",
        "4251",
    ),
    (
        "a16 where_used_unique",
        f"SELECT COUNT(*) - COUNT(DISTINCT plant, material, target_id) FROM {S}.where_used_target",
        "0",
    ),
    (
        "a17 recommendation_rows",
        f"SELECT COUNT(*) FROM {G}.fact_recommendation",
        "963",
    ),
    (
        "a18 rule_counts",
        f"SELECT array_join(array_sort(collect_list(concat(rule_id,'=',n))), ';') FROM (SELECT rule_id, COUNT(*) n FROM {G}.fact_recommendation GROUP BY rule_id)",
        "R1=16;R2=30;R3=369;R4=548",
    ),
    (
        "a19 rule_excess",
        f"SELECT array_join(array_sort(collect_list(concat(rule_id,'=',v))), ';') FROM (SELECT rule_id, CAST(ROUND(SUM(excess_value_eur)) AS BIGINT) v FROM {G}.fact_worklist GROUP BY rule_id)",
        "R1=1877786;R2=1371405;R3=15832114;R4=24375442",
    ),
    (
        "a20 route_check_rows",
        f"SELECT COUNT(*) || '/' || COUNT(DISTINCT plant, material, route, check_no) FROM {G}.fact_route_check",
        "7704/7704",
    ),
    (
        "a21 route_check_pass",
        f"SELECT array_join(array_sort(collect_list(concat(route, check_no,'=',p))), ';') FROM (SELECT route, check_no, COUNT_IF(result='PASS') p FROM {G}.fact_route_check GROUP BY route, check_no)",
        "KEEP_FUTURE_DEMAND1=417;KEEP_FUTURE_DEMAND2=406;REWORK1=183;REWORK2=161;REWORK3=40;REWORK4=16;SCRAP1=548;SELL_BACK_CM1=31",
    ),
    (
        "a22 source_date_rows",
        f"SELECT COUNT(*) FROM {G}.dim_source_date",
        "9",
    ),
    (
        "a23 worklist_open",
        f"SELECT COUNT_IF(review_status='OPEN') + (SELECT COUNT(*) FROM (SELECT plant, material FROM {P}.disposition_decision GROUP BY plant, material)) FROM {G}.fact_worklist",
        "963",
    ),
    (
        "a24 bu_agreement",
        f"SELECT SUM(parts_with_bu_label) || '/' || SUM(parts_agree) FROM {G}.agg_bu_agreement",
        "610/283",
    ),
    (
        "a25 example1_recommendation",
        f"SELECT concat_ws('|', rule_id, significant_component_id, CAST(ROUND(significant_share,3) AS STRING), CAST(target_count AS STRING), CAST(ROUND(rework_value_kept_eur) AS STRING), reason) FROM {G}.fact_recommendation WHERE plant='8200' AND material='1240-730-01'",
        "R1|1213-418-01|0.473|9|337325|Rework: component 1213-418-01 is 47% of the part's standard price; used in 9 other parts that have demand.",
    ),
    (
        "a26 example1_targets",
        f"SELECT array_join(array_sort(collect_list(concat(target_id,'=',CAST(CAST(target_demand_18m AS INT) AS STRING),'/',CAST(has_demand AS STRING)))), ';') FROM {S}.where_used_target WHERE plant='8200' AND material='1240-730-01' AND target_id IN ('1265-550-01','1272-083-01','1276-172-01')",
        "1265-550-01=11/true;1272-083-01=0/false;1276-172-01=4/true",
    ),
    (
        "a27 example2_recommendation",
        f"SELECT concat_ws('|', rule_id, significant_component_id, CAST(ROUND(significant_share,3) AS STRING), CAST(target_count AS STRING), CAST(ROUND(rework_value_kept_eur) AS STRING), reason) FROM {G}.fact_recommendation WHERE plant='8200' AND material='1300-337-01'",
        "R1|1213-418-01|0.551|9|676411|Rework: component 1213-418-01 is 55% of the part's standard price; used in 9 other parts that have demand (5 reviewed before by engineers).",
    ),
    (
        "a28 example2_reviewed_targets",
        f"SELECT array_join(transform(array_sort(collect_list(struct(target_rank, target_id))), x -> concat(x.target_id, '=', x.target_rank)), ';') FROM {S}.where_used_target WHERE plant='8200' AND material='1300-337-01' AND reviewed_before",
        "1210-288-01=1;1265-550-01=2;1223-482-01=3;1281-196-01=4;1316-789-01=5",
    ),
    (
        "a29 no_price_in_text",
        f"SELECT (SELECT COUNT(*) FROM {G}.fact_recommendation WHERE reason RLIKE '[0-9] ?(EUR|SGD|USD)|(EUR|SGD|USD) ?[0-9]') + (SELECT COUNT(*) FROM {G}.fact_route_check WHERE detail RLIKE '[0-9] ?(EUR|SGD|USD)|(EUR|SGD|USD) ?[0-9]')",
        "0",
    ),
    (
        "a30 decision_columns",
        f"SELECT array_join(transform(array_sort(collect_list(struct(ordinal_position, column_name))), x -> x.column_name), ',') FROM {catalog}.information_schema.columns WHERE table_schema='{schema_poc}' AND table_name='disposition_decision'",
        "decision_id,plant,material,recommended_disposition,recommendation_reason,me_decision,final_disposition,selected_candidate_pn,decision_comments,decided_by,decided_at",
    ),
    (
        "a31 routes_valid",
        f"SELECT COUNT_IF(recommended_route NOT IN ('KEEP_FUTURE_DEMAND','REWORK','SELL_BACK_CM','SCRAP') OR recommended_route IS NULL) FROM {G}.fact_recommendation",
        "0",
    ),
]

# COMMAND ----------


def fx_main() -> None:
    """Run every assertion of ASSERTIONS, then report all results."""
    results = [fx_assert_sql(name, sql, expected) for name, sql, expected in ASSERTIONS]
    fx_report(results)


# COMMAND ----------

fx_main()
