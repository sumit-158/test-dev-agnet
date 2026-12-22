# Feature Set v1 — Risk Inventory Disposition Intelligence Platform, PoC (EO-DISPOSITION-POC) — PoC engine

| Field | Value |
|---|---|
| Feature set | v1 — PoC engine |
| TSD version | TSD-EO-DISPOSITION-POC v1.0 |
| Context library version | 2026.12.02-1 |
| Source PRD(s) | PRD-001 v3.1 A.2, A.3, A.4, A.5, A.6, A.9 |
| Status | Approved |
| Approved by / date | Sumit / 22-12-2026 |
| Depends on sets | — (first set) |

## 1. What this feature set delivers

**Goal:** (PoC) Every part in the PoC scope has a rules-based recommendation, reasons and route checks that are rebuilt every day from code in the repository, and both PRD worked examples give the expected result.

**Builds on (already exists before this set):** SRC-01 to SRC-09 (`eo_disposition_poc`), T-12 `disposition_decision` (empty), and the 11 objects T-01 to T-11 that already exist in `eo_disposition_silver` and `eo_disposition_gold` (TSD D-02). v1 does not rename or drop them.

**Adds:** notebooks `nb_01` to `nb_05` (module `data_prep`) that reproduce T-01 to T-11 from the sources with `INSERT OVERWRITE` (views: `CREATE VIEW IF NOT EXISTS`), the test notebook that pins their content, and JOB-01 with the bundle files (module `deploy`).

| In scope | Out of scope (later set or never) |
|---|---|
| Rules R1 to R4, route checks, source dates, daily job, data-contract tests | The app, any API (v2) |
| Significance rule of D-04 | IC progress, deployment of the app (v3) |
| Overwrite of T-01 to T-07 with unchanged names and column order | New tables, renamed columns, a `prod` target |

## 2. Set exit criteria

| ID | The set is done when… | Checked by |
|---|---|---|
| EX-v1-1 | All 31 assertions of `nb_01_test_data_contract` pass after JOB-01 ran once from a clean checkout | run of `nb_01_test_data_contract`, output `31 passed, 0 failed` |
| EX-v1-2 | T-05 has 963 rows with R1 = 16, R2 = 30, R3 = 369, R4 = 548 | assertions a17, a18 |
| EX-v1-3 | Worked example 1 (`8200|1240-730-01`) and 2 (`8200|1300-337-01`) give Rework with the expected targets | assertions a25 to a27 |
| EX-v1-4 | `v_bom` is read only with filters; EXPLAIN output is attached to the pull request of v1/F-03 | reviewer check of the pull request |
| EX-v1-5 | JOB-01 ran on schedule once in dev, took under 30 minutes, and sent no failure email | job run history |

## 3. Build order

| # | Feature | Title | Module | Depends on / related to | Size | Status | PR |
|---|---|---|---|---|---|---|---|
| 1 | v1/F-01 | Pin the data layer with SQL assertions | `data_prep` | — | M | To do | |
| 2 | v1/F-02 | Prepare scope parts and CM price match | `data_prep` | v1/F-01 | M | To do | |
| 3 | v1/F-03 | Prepare BOM components and where-used targets | `data_prep` | v1/F-02 | M | To do | |
| 4 | v1/F-04 | Apply rules R1 to R4 and write checks | `data_prep` | v1/F-03 | M | To do | |
| 5 | v1/F-05 | Create the four gold views | `data_prep` | v1/F-04 | S | To do | |
| 6 | v1/F-06 | Schedule JOB-01 and bundle it | `deploy` | v1/F-05 | S | To do | |

Feature references are written `v{set}/F-{nn}`. Status: To do → In progress → In review → Human testing → Done (Blocked, Dropped). Only a human sets Done.

Rules for all notebooks of this set (carried by every feature): file format is Databricks notebook source (`# Databricks notebook source`, cells separated by `# COMMAND ----------`); cell order is header, parameters, functions (`fx_` names only), input validation, business logic, `fx_main`, no hand-off cell; parameters `catalog`, `schema_poc`, `schema_silver`, `schema_gold` are read from job widgets with `dbutils.widgets.get`; every SQL statement is a named Python string run by `spark.sql`; no `SELECT *`; one writer per table.

---

## 4. Features

### v1/F-01 — Pin the data layer with SQL assertions

| Field | Value |
|---|---|
| Module / layer | `data_prep` — pipelines (TSD §4, §11.1) |
| Type | test-only notebook |
| Size | M |
| Depends on / related to | — (first; it passes on the objects that exist today) |
| PRD refs | PRD-001 A.4, A.6, A.7 |
| TSD refs | §5.2 T-01 to T-12, §9 |
| Standards applied | BR-09, BR-11, BR-12, BR-13, skill:data_engineering §7, references/delivery-specs.md §4, references/notebook-style.md §1 and §4 |

#### 1. Context
The data layer already exists but no code or test pins it (TSD D-02, D-03). This notebook is the oracle for F-02 to F-05: it passes today on the existing objects and must pass again after each rebuild. It also holds the three data-quality checks of `delivery-specs.md` §4 and the two worked examples.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| — | — | none | reads T-01 to T-12 as they exist | — |

**Rules carried over from those features:** None.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/pipelines/notebooks/nb_01_test_data_contract.py` | the notebook |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-01 to T-11 | named in the assertions below | — | read only |
| T-12 | `information_schema.columns` only | — | read only |

**Joins (this feature):** none across tables; each assertion reads one table, except a23 which joins nothing and counts T-08 against T-12 with a scalar subquery.

#### 5. Interfaces

```python
def fx_assert_sql(name: str, sql: str, expected: str) -> dict:
    """Run `sql` (one row, one column), compare str(value) with `expected`. Returns {"name", "expected", "actual", "ok"}."""
def fx_report(results: list[dict]) -> None:
    """Print one line per assertion and `N passed, M failed`; raise AssertionError when M > 0."""
```

Cell list: 1 header; 2 parameters (`catalog = dbutils.widgets.get("catalog")`, `schema_poc`, `schema_silver`, `schema_gold` likewise); 3 functions; 4 input validation (`fx_check_tables_exist`: every table T-01 to T-12 exists, else raise); 5 assertions (list `ASSERTIONS` of tuples `(name, sql, expected)`); 6 `fx_main` (run all, report); 7 call `fx_main()`. Hand-off: none.

#### 6. Implementation steps

1. Build `ASSERTIONS` with the 31 entries below. `{S}` = `{catalog}.{schema_silver}`, `{G}` = `{catalog}.{schema_gold}`, `{P}` = `{catalog}.{schema_poc}`. All values are strings compared with `str()`.
2. `fx_main` runs every assertion, never stops at the first failure, then calls `fx_report`.

| ID | Name | SQL (one value) | Expected |
|---|---|---|---|
| a01 | scope_row_count | `SELECT COUNT(*) FROM {S}.scope_part` | `963` |
| a02 | scope_key_unique | `SELECT COUNT(*) - COUNT(DISTINCT plant, material) FROM {S}.scope_part` | `0` |
| a03 | scope_key_not_null | `SELECT COUNT_IF(plant IS NULL OR material IS NULL) FROM {S}.scope_part` | `0` |
| a04 | scope_excess_total | `SELECT CAST(ROUND(SUM(excess_value_eur)) AS BIGINT) FROM {S}.scope_part` | `43456747` |
| a05 | scope_assemblies | `SELECT COUNT_IF(is_assembly) FROM {S}.scope_part` | `183` |
| a06 | scope_no_sd_row | `SELECT COUNT_IF(NOT has_sd_row) FROM {S}.scope_part` | `120` |
| a07 | scope_no_mp_row | `SELECT COUNT_IF(NOT has_material_plant_row) FROM {S}.scope_part` | `18` |
| a08 | scope_min_excess | `SELECT MIN(excess_value_eur) >= 10000 FROM {S}.scope_part` | `True` |
| a09 | cm_parts | `SELECT COUNT(DISTINCT material) FROM {S}.cm_price_match` | `31` |
| a10 | cm_row_unique | `SELECT COUNT(*) - COUNT(DISTINCT material, cm_row_no) FROM {S}.cm_price_match` | `0` |
| a11 | bom_assemblies | `SELECT COUNT(DISTINCT plant, material) FROM {S}.bom_component` | `161` |
| a12 | bom_example_counts | `SELECT array_join(transform(array_sort(collect_list(struct(material, n))), x -> concat(x.material, '=', x.n)), ';') FROM (SELECT material, COUNT(*) n FROM {S}.bom_component WHERE plant='8200' AND material IN ('1240-730-01','1300-337-01') GROUP BY material)` | `1240-730-01=51;1300-337-01=47` |
| a13 | bom_significant_parts | `SELECT COUNT(DISTINCT plant, material) FROM {S}.bom_component WHERE is_significant` | `40` |
| a14 | bom_one_significant | `SELECT COALESCE(MAX(n),0) FROM (SELECT COUNT(*) n FROM {S}.bom_component WHERE is_significant GROUP BY plant, material)` | `1` |
| a15 | where_used_rows | `SELECT COUNT(*) FROM {S}.where_used_target` | `4251` |
| a16 | where_used_unique | `SELECT COUNT(*) - COUNT(DISTINCT plant, material, target_id) FROM {S}.where_used_target` | `0` |
| a17 | recommendation_rows | `SELECT COUNT(*) FROM {G}.fact_recommendation` | `963` |
| a18 | rule_counts | `SELECT array_join(array_sort(collect_list(concat(rule_id,'=',n))), ';') FROM (SELECT rule_id, COUNT(*) n FROM {G}.fact_recommendation GROUP BY rule_id)` | `R1=16;R2=30;R3=369;R4=548` |
| a19 | rule_excess | `SELECT array_join(array_sort(collect_list(concat(rule_id,'=',v))), ';') FROM (SELECT rule_id, CAST(ROUND(SUM(excess_value_eur)) AS BIGINT) v FROM {G}.fact_worklist GROUP BY rule_id)` | `R1=1877786;R2=1371405;R3=15832114;R4=24375442` |
| a20 | route_check_rows | `SELECT COUNT(*) || '/' || COUNT(DISTINCT plant, material, route, check_no) FROM {G}.fact_route_check` | `7704/7704` |
| a21 | route_check_pass | `SELECT array_join(array_sort(collect_list(concat(route, check_no,'=',p))), ';') FROM (SELECT route, check_no, COUNT_IF(result='PASS') p FROM {G}.fact_route_check GROUP BY route, check_no)` | `KEEP_FUTURE_DEMAND1=417;KEEP_FUTURE_DEMAND2=406;REWORK1=183;REWORK2=161;REWORK3=40;REWORK4=16;SCRAP1=548;SELL_BACK_CM1=31` |
| a22 | source_date_rows | `SELECT COUNT(*) FROM {G}.dim_source_date` | `9` |
| a23 | worklist_open | `SELECT COUNT_IF(review_status='OPEN') + (SELECT COUNT(*) FROM (SELECT plant, material FROM {P}.disposition_decision GROUP BY plant, material)) FROM {G}.fact_worklist` | `963` |
| a24 | bu_agreement | `SELECT SUM(parts_with_bu_label) || '/' || SUM(parts_agree) FROM {G}.agg_bu_agreement` | `610/283` |
| a25 | example1_recommendation | `SELECT concat_ws('|', rule_id, significant_component_id, CAST(ROUND(significant_share,3) AS STRING), CAST(target_count AS STRING), CAST(ROUND(rework_value_kept_eur) AS STRING), reason) FROM {G}.fact_recommendation WHERE plant='8200' AND material='1240-730-01'` | `R1|1213-418-01|0.473|9|337325|Rework: component 1213-418-01 is 47% of the part's standard price; used in 9 other parts that have demand.` |
| a26 | example1_targets | `SELECT array_join(array_sort(collect_list(concat(target_id,'=',CAST(CAST(target_demand_18m AS INT) AS STRING),'/',CAST(has_demand AS STRING)))), ';') FROM {S}.where_used_target WHERE plant='8200' AND material='1240-730-01' AND target_id IN ('1265-550-01','1272-083-01','1276-172-01')` | `1265-550-01=11/true;1272-083-01=0/false;1276-172-01=4/true` |
| a27 | example2_recommendation | same as a25 for `1300-337-01` | `R1|1213-418-01|0.551|9|676411|Rework: component 1213-418-01 is 55% of the part's standard price; used in 9 other parts that have demand (5 reviewed before by engineers).` |
| a28 | example2_reviewed_targets | `SELECT array_join(transform(array_sort(collect_list(struct(target_rank, target_id))), x -> concat(x.target_id, '=', x.target_rank)), ';') FROM {S}.where_used_target WHERE plant='8200' AND material='1300-337-01' AND reviewed_before` | `1210-288-01=1;1265-550-01=2;1223-482-01=3;1281-196-01=4;1316-789-01=5` |
| a29 | no_price_in_text | `SELECT (SELECT COUNT(*) FROM {G}.fact_recommendation WHERE reason RLIKE '[0-9] ?(EUR|SGD|USD)|(EUR|SGD|USD) ?[0-9]') + (SELECT COUNT(*) FROM {G}.fact_route_check WHERE detail RLIKE '[0-9] ?(EUR|SGD|USD)|(EUR|SGD|USD) ?[0-9]')` | `0` |
| a30 | decision_columns | `SELECT array_join(transform(array_sort(collect_list(struct(ordinal_position, column_name))), x -> x.column_name), ',') FROM {catalog}.information_schema.columns WHERE table_schema='{schema_poc}' AND table_name='disposition_decision'` | `decision_id,plant,material,recommended_disposition,recommendation_reason,me_decision,final_disposition,selected_candidate_pn,decision_comments,decided_by,decided_at` |
| a31 | routes_valid | `SELECT COUNT_IF(recommended_route NOT IN ('KEEP_FUTURE_DEMAND','REWORK','SELL_BACK_CM','SCRAP') OR recommended_route IS NULL) FROM {G}.fact_recommendation` | `0` |

Example of one entry run (the same pattern for all 31): `SELECT COUNT(*) FROM sandbox_others.eo_disposition_silver.scope_part` returns `963`.
Constants: `EXPECTED_ASSERTIONS = 31` in the parameter cell; `fx_report` raises when the number of results differs from it.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Table missing | T-0x does not exist | validation cell raises `AssertionError("Table <name> not found")`; no assertion runs |
| Assertion returns no row | SQL returns 0 rows | result `actual = "no row"`, `ok = False` |
| T-12 has decisions | a23 | the scalar subquery subtracts decided parts; stays `963` |
| Count differs | a01 returns 962 | failure line `a01 scope_row_count: expected 963, actual 962`; notebook raises at the end |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/pipelines/notebooks/nb_01_test_data_contract.py` · fixtures: none (reads the real tables).

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F01-1 | Given the existing data layer, when the notebook runs, then all 31 assertions pass (proves BR-11, PRD A.7 first criterion) | `a01`…`a31` | tables as of 2026-12-09 | `31 passed, 0 failed` |
| AC-F01-2 | Given a copy of `scope_part` with one row deleted, when a01 runs against it, then it fails | `a01 scope_row_count` | 962 rows | `expected 963, actual 962` |
| AC-F01-3 | Given worked example 1, when a25 and a26 run, then Rework with targets 1265-550-01 and 1276-172-01 with demand and 1272-083-01 without (PRD A.4 example 1) | `a25`, `a26` | `8200|1240-730-01` | strings of the table above |
| AC-F01-4 | Given worked example 2, when a27 and a28 run, then Rework with five reviewed-before targets (PRD A.4 example 2) | `a27`, `a28` | `8200|1300-337-01` | strings of the table above |

Integration / evaluation checks (run by a human in dev): run the notebook as a job task with the four widgets; expected last line `31 passed, 0 failed`.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Fixing a failing assertion by editing the expected value; creating or changing any table; assertions about the app.

**How a human tests it:** 1) Open the notebook in the dev workspace and attach serverless compute. 2) Set the four widgets to `sandbox_others`, `eo_disposition_poc`, `eo_disposition_silver`, `eo_disposition_gold`. 3) Run all cells; the last line reads `31 passed, 0 failed`.

---

### v1/F-02 — Prepare scope parts and CM price match

| Field | Value |
|---|---|
| Module / layer | `data_prep` — pipelines (TSD §4, §11.1) |
| Type | pipeline (notebook) |
| Size | M |
| Depends on / related to | v1/F-01 (depends on: assertions a01 to a10) |
| PRD refs | PRD-001 A.2 (population), A.3 (inputs), A.6 (source dates) |
| TSD refs | §5.2 SRC-01, SRC-02, SRC-04, SRC-06, SRC-07, T-01, T-04 |
| Standards applied | BR-08, BR-09, BR-11, BR-15, skill:data_engineering §2, §5, §6, §7, §8, references/notebook-style.md §1 to §7, references/spark-and-python.md §1 |

#### 1. Context
T-01 holds one row per in-scope part with every fact the rules and screens need; T-04 holds the CM price rows. Engine: Spark SQL (joins of 963 rows against sources of at most 838,293 rows).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-01 | v1 | depends on | assertions a01 to a10 in `nb_01_test_data_contract.py` | To do |

**Rules carried over from those features:** assertions are never edited to fit the output (v1/F-01).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/pipelines/notebooks/nb_02_prepare_scope.py` | notebook that writes T-01 and T-04 |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| SRC-01 `le_202604` | `plant, material, material_desc, main_category, excess_value_18_months_demand, total_valuated_stock_qty, bu_disposition, x_plant_material_status, kpu_description, vendor_desc, 18_mths_demand, total_global_18_months_demand, 12_mths_consumption` | — | — |
| SRC-02 `supply_demand_202605` | `plant, material, procurement_type, month_year_last_consumption, standard_price_eur` | — | — |
| SRC-04 `v_material_plant` | `plant, material, procurement_type, standard_price, currency, pdt` | — | — |
| SRC-07 `teamcenter_eol_parts` | `id` | — | — |
| SRC-06 `cm_price_list_2025` | `asm_part_no, mfr, unit_price_2025, lead_time` | — | — |
| T-01 `scope_part` | — | all 25 columns in the existing order | `INSERT OVERWRITE` |
| T-04 `cm_price_match` | — | all 9 columns in the existing order | `INSERT OVERWRITE` |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| `le_202604` le | `supply_demand_202605` sd | LEFT | `CAST(sd.plant AS STRING) = le.plant AND sd.material = le.material` | none | one row per le row (sd is unique on plant, material) |
| `le_202604` le | `v_material_plant` mp | LEFT | `mp.plant = le.plant AND mp.material = le.material` | none | one row per le row (mp is unique on plant, material) |
| `le_202604` le | `teamcenter_eol_parts` eol (DISTINCT `id`) | LEFT | `eol.id = le.material` | none | one row per le row |
| `scope_part` s | `cm_price_list_2025` cm | INNER | `cm.asm_part_no = s.material` | — | 31 distinct parts |

#### 5. Interfaces

```python
def fx_check_not_empty(table_name: str, where: str = "1 = 1") -> int:
    """Return the row count of `table_name` under `where`. Raises ValueError when it is 0."""
def fx_overwrite_table(table_name: str, select_sql: str) -> int:
    """Run `INSERT OVERWRITE TABLE table_name select_sql`; return the row count of the table afterwards."""
def fx_log_step(step: str, rows: int) -> None:
    """Print `step: rows`."""
```

Parameters cell: `catalog`, `schema_poc`, `schema_silver` (widgets); `plants = ("8200", "2900")`; `min_excess_eur = 10000`; `le_snapshot_date = "2026-04-30"`; `keep_window_start = "2024-05-01"` (unused here, documents D-16); `last_consumption_format = "yyyy-M-d"`.

#### 6. Implementation steps

1. Validation cell: `fx_check_not_empty` on `{catalog}.{schema_poc}.le_202604` with `plant IN ('8200','2900') AND main_category = 'Risk'`; on `supply_demand_202605` with `plant IN (8200,2900)`; on `v_material_plant` with `plant IN ('8200','2900')`; on `cm_price_list_2025`; on `teamcenter_eol_parts`. Also assert both target tables exist.
2. Business cell `SQL_SCOPE_PART`:

```sql
INSERT OVERWRITE TABLE {catalog}.{schema_silver}.scope_part
WITH eol AS (SELECT DISTINCT id FROM {catalog}.{schema_poc}.teamcenter_eol_parts)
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
                       '-', CAST(CAST(FLOOR(sd.month_year_last_consumption) AS INT) AS STRING), '-1'), 'yyyy-M-d') END AS last_consumption_month,
  mp.standard_price AS standard_price_local,
  mp.currency,
  sd.standard_price_eur,
  mp.pdt AS lead_time_days,
  (eol.id IS NOT NULL) AS is_eol,
  current_date() AS ETL_LOADDATE,
  DATE'{le_snapshot_date}' AS SOURCE_SNAPSHOT_DATE
FROM {catalog}.{schema_poc}.le_202604 le
LEFT JOIN {catalog}.{schema_poc}.supply_demand_202605 sd
  ON CAST(sd.plant AS STRING) = le.plant AND sd.material = le.material
LEFT JOIN {catalog}.{schema_poc}.v_material_plant mp
  ON mp.plant = le.plant AND mp.material = le.material
LEFT JOIN eol ON eol.id = le.material
WHERE le.plant IN ('8200','2900') AND le.main_category = 'Risk'
  AND le.excess_value_18_months_demand >= 10000
```
3. Business cell `SQL_CM_PRICE_MATCH` (contract prices are confidential, BR-09: the table is read only by the app for price viewers):

```sql
INSERT OVERWRITE TABLE {catalog}.{schema_silver}.cm_price_match
WITH p AS (
  SELECT cm.asm_part_no AS material, NULLIF(trim(cm.mfr), '') AS cm_name,
         try_cast(replace(cm.unit_price_2025, ',', '') AS DECIMAL(18,6)) AS unit_price,
         cm.unit_price_2025 AS unit_price_raw, cm.lead_time AS lead_time_days
  FROM {catalog}.{schema_poc}.cm_price_list_2025 cm
  WHERE cm.asm_part_no IN (SELECT DISTINCT material FROM {catalog}.{schema_silver}.scope_part))
SELECT material,
  CAST(ROW_NUMBER() OVER (PARTITION BY material ORDER BY unit_price ASC NULLS LAST, cm_name ASC NULLS LAST, unit_price_raw) AS INT) AS cm_row_no,
  cm_name, unit_price, unit_price_raw, lead_time_days,
  (unit_price IS NOT NULL AND unit_price = MIN(unit_price) OVER (PARTITION BY material)) AS is_lowest_price,
  current_date() AS ETL_LOADDATE,
  DATE'2025-11-04' AS SOURCE_SNAPSHOT_DATE
FROM p
```
4. `fx_main`: validation → `fx_overwrite_table` for scope_part (log rows) → `fx_overwrite_table` for cm_price_match (log rows) → raise `ValueError("scope_part must have 963 rows")` only through test a01, not in code (the notebook does not hard-code 963).

Constants: `SQL` strings as above; `DATE'2025-11-04'` is the CM list date (TSD D-16).

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Source empty | `le_202604` has no Risk row in scope | `ValueError("le_202604 (scope): 0 rows")`, nothing written |
| Price text with thousands separator | `20,183.3715` | `unit_price = 20183.3715` |
| Price text not numeric | `n/a` | `unit_price` NULL, `is_lowest_price` false, row kept |
| No supply-and-demand row | 120 parts | `has_sd_row` false, `last_consumption_month` NULL (TSD D-08) |
| Last consumption `1.2025` | double 1.2025 | `2025-01-01` |
| Last consumption `10.2025` | double 10.2025 | `2025-10-01` |

#### 8. Acceptance criteria and tests

Test file: `nb_01_test_data_contract.py` (v1/F-01) · fixtures: the tables.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F02-1 | Given the sources, when nb_02 ran, then T-01 has 963 unique rows with total excess EUR 43,456,747, all at least EUR 10,000 (proves PRD A.2 population) | a01, a02, a03, a04, a08 | `le_202604` April 2026 | `963`, `0`, `0`, `43456747`, `True` |
| AC-F02-2 | Given the sources, when nb_02 ran, then 183 assemblies, 120 parts without supply-and-demand row, 18 without material-master row | a05, a06, a07 | same | `183`, `120`, `18` |
| AC-F02-3 | Given the CM price list, when nb_02 ran, then T-04 covers 31 parts with unique row numbers | a09, a10 | `cm_price_list_2025` | `31`, `0` |
| AC-F02-4 | Given part `8200|1300-337-01`, when nb_02 ran, then its row holds `is_assembly = true`, `standard_price_local = 144308.190`, `currency = SGD`, `procurement_type = F`, `lead_time_days = 56.000`, `last_consumption_month = 2025-01-01`, `x_plant_material_status = Eval (design)`, `is_eol = false`, `kpu_description = EPI`, `bu_route = REWORK` | `a_f02_example` (a query added to the PR description and run by the Builder; not part of the 31) | `8200|1300-337-01` | values as stated |

Integration / evaluation checks (run by a human in dev): run nb_02, then nb_01; a01 to a10 pass.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Creating or altering table definitions; reading `v_bom`; recommendation logic; writing to any schema other than `eo_disposition_silver`; adding columns.

**How a human tests it:** 1) Run `nb_02_prepare_scope` with the four widgets. 2) Run `nb_01_test_data_contract`; a01 to a10 pass. 3) `SELECT * FROM sandbox_others.eo_disposition_silver.scope_part WHERE material = '1300-337-01'` shows the values of AC-F02-4.

---

### v1/F-03 — Prepare BOM components and where-used targets

| Field | Value |
|---|---|
| Module / layer | `data_prep` — pipelines (TSD §4, §11.1) |
| Type | pipeline (notebook) |
| Size | M |
| Depends on / related to | v1/F-02 (depends on: `scope_part`) |
| PRD refs | PRD-001 A.3 R1 steps 1 to 4, A.6 (BOM read only for parts in scope), A.9 |
| TSD refs | §5.2 SRC-03, SRC-04, SRC-02, SRC-05, T-02, T-03; D-04, D-22, D-23 |
| Standards applied | BR-13, BR-14, BR-15, skill:data_engineering §2, §7, §8, references/notebook-style.md §1 to §7, references/spark-and-python.md §3 |

#### 1. Context
R1 needs the direct components of each assembly with their price share of the part, the one significant component, and the other parts that use it directly. `v_bom` has about 1.1 billion rows and is not clustered: it is read twice, always with `level = 1` and a key filter. Engine: Spark SQL; the filter lists are 183 and at most 40 keys, broadcast by the optimizer (IN-subquery).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-02 | v1 | depends on | table `eo_disposition_silver.scope_part` (cols `plant`, `material`, `is_assembly`, `stock_qty`, `standard_price_local`) | To do |
| v1/F-01 | v1 | depends on | assertions a11 to a16 | To do |

**Rules carried over from those features:** `plant` is a STRING; supply and demand `plant` is a LONG and is joined with `CAST(sd.plant AS STRING)` (v1/F-02).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/pipelines/notebooks/nb_03_prepare_bom.py` | notebook that writes T-02 and T-03 |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-01 `scope_part` | `plant, material, is_assembly, stock_qty, standard_price_local` | — | — |
| SRC-03 `v_bom` | `top_level_id, level, child_id, child_quantity, etl_loaddate` | — | — |
| SRC-04 `v_material_plant` | `plant, material, material_desc, standard_price` | — | — |
| SRC-02 `supply_demand_202605` | `plant, material, quantity_required_demand` | — | — |
| SRC-05 `rework_old_new_part` | `plant, old_pn, new_pn` | — | — |
| T-02 `bom_component` | — | `plant, material, component_id, component_qty, component_price_local, component_value_local, price_share, has_price, share_rank, is_significant, ETL_LOADDATE, SOURCE_SNAPSHOT_DATE` | `INSERT OVERWRITE` |
| T-03 `where_used_target` | — | `plant, material, component_id, target_id, target_desc, target_component_qty, target_price_local, target_share, target_demand_18m, has_demand, covered_units, covers_stock_all, reviewed_before, target_rank, ETL_LOADDATE, SOURCE_SNAPSHOT_DATE` | `INSERT OVERWRITE` |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| assemblies (`scope_part` with `is_assembly`) | `v_bom` level-1 rows | INNER | `b.top_level_id = p.material` | `b.level = 1`; `DISTINCT top_level_id, child_id, child_quantity` | 51 rows for `1240-730-01`, 47 for `1300-337-01` |
| components | `v_material_plant` mp | LEFT | `mp.plant = p.plant AND mp.material = c.component_id` | price counts only when `mp.standard_price > 0` | one row per component |
| significant components | `v_bom` level-1 rows | INNER | `b.child_id = g.component_id AND b.top_level_id <> g.material` | `b.level = 1` | 4,251 distinct (plant, part, target) keys |
| targets | `v_material_plant`, `supply_demand_202605` (cast plant), `rework_old_new_part` (cast plant) | LEFT | by plant and material (`old_pn = part`, `new_pn = target`) | — | one row per target |

#### 5. Interfaces

```python
def fx_check_bom_load_date(expected: str) -> None:
    """Raise ValueError when `SELECT DISTINCT etl_loaddate FROM v_bom WHERE top_level_id = '1240-730-01' AND level = 1` is not exactly `expected`."""
def fx_overwrite_table(table_name: str, select_sql: str) -> int:
    """As in v1/F-02."""
def fx_explain(select_sql: str) -> str:
    """Return the text of `EXPLAIN FORMATTED <select_sql>`; printed once per BOM statement for the pull request."""
```

Parameters: `catalog`, `schema_poc`, `schema_silver`; `SIGNIFICANT_MIN_SHARE = 0.40`; `SIGNIFICANT_DOMINANCE_RATIO = 1.4`; `bom_snapshot_date = "2026-11-02"`.

#### 6. Implementation steps

1. Validation: `fx_check_not_empty` on `scope_part` where `is_assembly`; `fx_check_bom_load_date("2026-11-02")`.
2. `SQL_BOM_COMPONENT`:

```sql
INSERT OVERWRITE TABLE {catalog}.{schema_silver}.bom_component
WITH parts AS (
  SELECT plant, material, standard_price_local AS part_price
  FROM {catalog}.{schema_silver}.scope_part WHERE is_assembly),
comp AS (
  SELECT DISTINCT b.top_level_id AS material, b.child_id AS component_id, b.child_quantity AS component_qty
  FROM {catalog}.{schema_poc}.v_bom b
  WHERE b.level = 1 AND b.top_level_id IN (SELECT material FROM parts)),
priced AS (
  SELECT p.plant, c.material, c.component_id, c.component_qty, p.part_price,
         CASE WHEN mp.standard_price > 0 THEN mp.standard_price END AS component_price_local
  FROM parts p JOIN comp c ON c.material = p.material
  LEFT JOIN {catalog}.{schema_poc}.v_material_plant mp ON mp.plant = p.plant AND mp.material = c.component_id),
valued AS (
  SELECT plant, material, component_id, component_qty, component_price_local,
         component_qty * component_price_local AS component_value_local,
         CASE WHEN component_price_local IS NOT NULL AND part_price > 0
              THEN component_qty * component_price_local / part_price END AS price_share,
         (component_price_local IS NOT NULL) AS has_price
  FROM priced),
ranked AS (
  SELECT *, CASE WHEN has_price AND price_share IS NOT NULL
                 THEN ROW_NUMBER() OVER (PARTITION BY plant, material
                        ORDER BY CASE WHEN has_price AND price_share IS NOT NULL THEN 0 ELSE 1 END, price_share DESC, component_id) END AS share_rank
  FROM valued),
final AS (
  SELECT *, MAX(CASE WHEN share_rank = 2 THEN price_share END) OVER (PARTITION BY plant, material) AS second_share
  FROM ranked)
SELECT plant, material, component_id, component_qty, component_price_local, component_value_local,
  price_share, has_price, CAST(share_rank AS INT) AS share_rank,
  (share_rank = 1 AND price_share >= {SIGNIFICANT_MIN_SHARE}
     AND price_share >= {SIGNIFICANT_DOMINANCE_RATIO} * COALESCE(second_share, 0)) AS is_significant,
  current_date() AS ETL_LOADDATE, DATE'{bom_snapshot_date}' AS SOURCE_SNAPSHOT_DATE
FROM final
```
The ranking rows where `share_rank` is NULL get `is_significant = NULL`; wrap with `COALESCE(..., false)` in the final select so the column is never NULL.
3. `SQL_WHERE_USED` (after step 2 finished):

```sql
INSERT OVERWRITE TABLE {catalog}.{schema_silver}.where_used_target
WITH sig AS (
  SELECT c.plant, c.material, c.component_id, c.component_price_local AS comp_price, s.stock_qty
  FROM {catalog}.{schema_silver}.bom_component c
  JOIN {catalog}.{schema_silver}.scope_part s ON s.plant = c.plant AND s.material = c.material
  WHERE c.is_significant),
used AS (
  SELECT g.plant, g.material, g.component_id, g.comp_price, g.stock_qty, u.target_id,
         SUM(u.child_quantity) AS target_component_qty
  FROM sig g
  JOIN (SELECT DISTINCT top_level_id AS target_id, child_id, child_quantity
        FROM {catalog}.{schema_poc}.v_bom
        WHERE level = 1 AND child_id IN (SELECT DISTINCT component_id FROM sig)) u
    ON u.child_id = g.component_id AND u.target_id <> g.material
  GROUP BY g.plant, g.material, g.component_id, g.comp_price, g.stock_qty, u.target_id),
enriched AS (
  SELECT u.plant, u.material, u.component_id, u.target_id, u.stock_qty,
         mp.material_desc AS target_desc, u.target_component_qty,
         mp.standard_price AS target_price_local,
         CASE WHEN mp.standard_price > 0 THEN u.target_component_qty * u.comp_price / mp.standard_price END AS target_share,
         CAST(COALESCE(sd.quantity_required_demand, 0) AS DOUBLE) AS target_demand_18m,
         (r.old_pn IS NOT NULL) AS reviewed_before
  FROM used u
  LEFT JOIN {catalog}.{schema_poc}.v_material_plant mp ON mp.plant = u.plant AND mp.material = u.target_id
  LEFT JOIN {catalog}.{schema_poc}.supply_demand_202605 sd ON CAST(sd.plant AS STRING) = u.plant AND sd.material = u.target_id
  LEFT JOIN (SELECT DISTINCT CAST(plant AS STRING) AS plant, old_pn, new_pn FROM {catalog}.{schema_poc}.rework_old_new_part) r
    ON r.plant = u.plant AND r.old_pn = u.material AND r.new_pn = u.target_id)
SELECT plant, material, component_id, target_id, target_desc, target_component_qty, target_price_local, target_share,
  target_demand_18m, (target_demand_18m > 0) AS has_demand,
  CAST(LEAST(target_demand_18m, stock_qty) AS DECIMAL(38,3)) AS covered_units,
  (target_demand_18m > 0 AND target_demand_18m >= stock_qty) AS covers_stock_all,
  reviewed_before,
  CASE WHEN target_demand_18m > 0 THEN CAST(ROW_NUMBER() OVER (PARTITION BY plant, material
       ORDER BY reviewed_before DESC, target_share DESC NULLS LAST, target_id) AS INT) END AS target_rank,
  current_date() AS ETL_LOADDATE, DATE'{bom_snapshot_date}' AS SOURCE_SNAPSHOT_DATE
FROM enriched
```
`covered_units` is 0.000 when the target has no demand: use `CASE WHEN target_demand_18m > 0 THEN LEAST(...) ELSE 0 END`.
4. `fx_main`: validation → `fx_explain(SQL_BOM_COMPONENT select part)` and `fx_explain(SQL_WHERE_USED select part)` printed → `fx_overwrite_table` T-02 → `fx_overwrite_table` T-03 → `fx_log_step` both.
5. Attach the two EXPLAIN outputs to the pull request; they must show a filter on `level = 1` and on `top_level_id` or `child_id` (exit criterion EX-v1-4).

Constants: `SIGNIFICANT_MIN_SHARE = 0.40`, `SIGNIFICANT_DOMINANCE_RATIO = 1.4` (D-04), defined in the parameter cell.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Component without price | `standard_price` NULL or 0 | `has_price` false, `price_share` NULL, `share_rank` NULL, `is_significant` false |
| Part price missing or 0 | assembly with `standard_price_local` NULL | all `price_share` NULL; no significant component |
| Single priced component | one price only | `second_share` NULL → treated as 0; significant when share ≥ 0.40 |
| Share above 100% | component value above the part price | stored as is (D-23) |
| Same component twice in a target with different quantities | 2 rows in `v_bom` | quantities added (`SUM`); one row per target (4,253 raw rows become 4,251 keys) |
| BOM load date differs | `etl_loaddate` is not `2026-11-02` | `ValueError("v_bom load date <value> differs from 2026-11-02")`, nothing written |
| Where-used includes the risk part | `top_level_id = material` | excluded by `u.target_id <> g.material` |

#### 8. Acceptance criteria and tests

Test file: `nb_01_test_data_contract.py` · fixtures: the tables.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F03-1 | Given the BOM, when nb_03 ran, then 161 assemblies have components, the two examples have 51 and 47 level-1 components (proves BR-13) | a11, a12 | `1240-730-01`, `1300-337-01` | `161`; `1240-730-01=51;1300-337-01=47` |
| AC-F03-2 | Given the rule of D-04, when nb_03 ran, then 40 parts have exactly one significant component | a13, a14 | `bom_component` | `40`, `1` |
| AC-F03-3 | Given where-used lists, when nb_03 ran, then T-03 has 4,251 unique rows | a15, a16 | `where_used_target` | `4251`, `0` |
| AC-F03-4 | Given worked example 1, when nb_03 ran, then target 1265-550-01 has demand 11, 1276-172-01 demand 4, 1272-083-01 demand 0 and no rank (PRD A.4 example 1) | a26 | `8200|1240-730-01` | `1265-550-01=11/true;1272-083-01=0/false;1276-172-01=4/true` |
| AC-F03-5 | Given worked example 2, when nb_03 ran, then the five reviewed-before targets rank 1 to 5 in the order 1210-288-01, 1265-550-01, 1223-482-01, 1281-196-01, 1316-789-01 (PRD A.4 example 2) | a28 | `8200|1300-337-01` | `1210-288-01=1;1265-550-01=2;1223-482-01=3;1281-196-01=4;1316-789-01=5` |

Integration / evaluation checks (run by a human in dev): run nb_03 after nb_02, then nb_01; a11 to a16, a26, a28 pass; EXPLAIN texts are in the pull request.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** BOM levels 2 and deeper; reading `v_bom` without `level = 1`; any copy of `v_bom`; changing the two constants; the recommendation.

**How a human tests it:** 1) Run `nb_03_prepare_bom`; the log shows both row counts and two EXPLAIN texts. 2) Run `nb_01_test_data_contract`. 3) `SELECT component_id, price_share, is_significant FROM sandbox_others.eo_disposition_silver.bom_component WHERE material = '1300-337-01' AND share_rank <= 2` returns `1213-418-01 | 0.551 | true` and `1183-709-01 | 0.209 | false`.

---

### v1/F-04 — Apply rules R1 to R4 and write checks

| Field | Value |
|---|---|
| Module / layer | `data_prep` — pipelines (TSD §4, §11.1) |
| Type | pipeline (notebook) |
| Size | M |
| Depends on / related to | v1/F-02, v1/F-03 (depend on: T-01 to T-04) |
| PRD refs | PRD-001 A.3 R1 to R4, A.4, A.6, A.8 (outcomes with money) |
| TSD refs | §5.2 T-05, T-06, T-07; D-04, D-07, D-08, D-16 |
| Standards applied | BR-09, BR-11, BR-12, BR-15, skill:data_engineering §2, §6, §7, references/notebook-style.md §1 to §7 |

#### 1. Context
This notebook is the rule engine: it applies R1, R2, R3, R4 in this order, builds the reasons, the per-route checks (pass, fail, not reached), the outcomes with money and the source dates. The BU label is never an input (PRD A.3); `bu_agrees` only compares.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-02 | v1 | depends on | `scope_part` (cols `plant, material, material_desc, is_assembly, stock_qty, excess_value_eur, bu_route, is_eol, last_consumption_month, standard_price_local, consumption_12m, has_sd_row`); `cm_price_match` (cols `material, cm_row_no, unit_price`) | To do |
| v1/F-03 | v1 | depends on | `bom_component` (cols `plant, material, component_id, price_share, is_significant`); `where_used_target` (cols `plant, material, has_demand, target_demand_18m, reviewed_before`) | To do |
| v1/F-01 | v1 | depends on | assertions a17 to a22, a25 to a29, a31 | To do |

**Rules carried over from those features:** `significant` means `is_significant = true` of `bom_component` (v1/F-03); contract prices are confidential and never enter `reason` or `detail` (BR-09).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/pipelines/notebooks/nb_04_prepare_recommendation.py` | notebook that writes T-05, T-06, T-07 |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-01 `scope_part` | see §2 and `plant, material, standard_price_local, consumption_12m` | — | — |
| T-02, T-03, T-04 | see §2 | — | — |
| `v_material_plant`, `rework_old_new_part` | `batchrun_date`; `date_added` (for T-07 dates only) | — | — |
| T-05 `fact_recommendation` | — | 21 columns in the existing order: `plant, material, recommended_route, rule_id, reason, rework_possible, sell_back_possible, keep_possible, scrap_possible, significant_component_id, significant_share, target_count, rework_value_kept_eur, sell_back_unit_price, sell_back_recovery, keep_value_eur, scrap_writeoff_eur, months_of_cover, bu_agrees, ETL_LOADDATE, SOURCE_SNAPSHOT_DATE` | `INSERT OVERWRITE` |
| T-06 `fact_route_check` | — | `plant, material, route, check_no, check_name, result, detail, ETL_LOADDATE` | `INSERT OVERWRITE` |
| T-07 `dim_source_date` | — | `source_name, source_table, source_date, date_note, ETL_LOADDATE` | `INSERT OVERWRITE` |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| `scope_part` s | `bom_component` aggregated per (plant, material) | LEFT | by plant, material | component count, significant id and share | one row per s |
| `scope_part` s | `where_used_target` aggregated per (plant, material) | LEFT | by plant, material | `has_demand` rows only for count, sum, reviewed count | one row per s |
| `scope_part` s | `cm_price_match` aggregated per material | LEFT | `m.material = s.material` | `cm_row_no = 1` for the price | one row per s |

#### 5. Interfaces

```python
ROUTE_LABELS = {"REWORK": "Rework", "SELL_BACK_CM": "Sell back to CM", "KEEP_FUTURE_DEMAND": "Keep for future demand", "SCRAP": "Scrap"}
def fx_overwrite_table(table_name: str, select_sql: str) -> int: ...   # as in v1/F-02
def fx_check_row_parity(table_name: str, expected_rows: int) -> None:
    """Raise ValueError when the row count of `table_name` differs from `expected_rows`."""
```

Parameters: `keep_window_start = "2024-05-01"`, `keep_window_end_excl = "2026-05-01"` (24 months before the supply-and-demand date, PRD A.3 R3), `min_share_text` none; `sd_snapshot_date = "2026-05-01"`; `le_snapshot_date = "2026-04-30"`.

#### 6. Implementation steps

1. Validation: row counts of T-01 (> 0), T-02 (> 0), T-03 (> 0). Keep the T-01 count as `n_scope`.
2. Business cell `SQL_PARTS` creates a temporary view `v_rule_input` with one row per part and these columns, then `SQL_RECOMMENDATION` and `SQL_ROUTE_CHECK` read it:

```sql
CREATE OR REPLACE TEMPORARY VIEW v_rule_input AS
WITH c AS (
  SELECT plant, material, COUNT(*) AS component_count,
         MAX(CASE WHEN is_significant THEN component_id END) AS sig_id,
         MAX(CASE WHEN is_significant THEN price_share END) AS sig_share,
         MAX(CASE WHEN share_rank = 1 THEN price_share END) AS top_share
  FROM {catalog}.{schema_silver}.bom_component GROUP BY plant, material),
t AS (
  SELECT plant, material,
         COUNT_IF(has_demand) AS target_count,
         SUM(CASE WHEN has_demand THEN target_demand_18m END) AS target_demand_sum,
         COUNT_IF(has_demand AND reviewed_before) AS reviewed_count
  FROM {catalog}.{schema_silver}.where_used_target GROUP BY plant, material),
m AS (
  SELECT material, MAX(CASE WHEN cm_row_no = 1 THEN unit_price END) AS cm_unit_price, COUNT(*) AS cm_rows
  FROM {catalog}.{schema_silver}.cm_price_match GROUP BY material)
SELECT s.*, COALESCE(c.component_count, 0) AS component_count, c.sig_id, c.sig_share, c.top_share,
       COALESCE(t.target_count, 0) AS target_count, t.target_demand_sum, COALESCE(t.reviewed_count, 0) AS reviewed_count,
       m.cm_unit_price, (m.cm_rows IS NOT NULL) AS on_cm_list,
       (s.last_consumption_month >= DATE'{keep_window_start}' AND s.last_consumption_month < DATE'{keep_window_end_excl}') AS keep1,
       (s.is_assembly) AS rw1,
       (s.is_assembly AND COALESCE(c.component_count, 0) > 0 AND s.standard_price_local > 0) AS rw2
FROM {catalog}.{schema_silver}.scope_part s
LEFT JOIN c ON c.plant = s.plant AND c.material = s.material
LEFT JOIN t ON t.plant = s.plant AND t.material = s.material
LEFT JOIN m ON m.material = s.material
```
Derived flags (second temporary view `v_rule_flags`, same pattern): `rw3 = rw2 AND sig_id IS NOT NULL`; `rw4 = rw3 AND target_count > 0`; `keep_ok = COALESCE(keep1, false) AND NOT is_eol`; `r1 = rw4`; `r2 = on_cm_list`; `r3 = keep_ok`; `route = CASE WHEN r1 THEN 'REWORK' WHEN r2 THEN 'SELL_BACK_CM' WHEN r3 THEN 'KEEP_FUTURE_DEMAND' ELSE 'SCRAP' END`; `rule_id = CASE route WHEN 'REWORK' THEN 'R1' WHEN 'SELL_BACK_CM' THEN 'R2' WHEN 'KEEP_FUTURE_DEMAND' THEN 'R3' ELSE 'R4' END`.

3. `SQL_RECOMMENDATION` selects from `v_rule_flags` in the T-05 column order:
   - `recommended_route = route`, `rule_id`, `reason` as below, `rework_possible = r1`, `sell_back_possible = r2`, `keep_possible = r3`, `scrap_possible = true`, `significant_component_id = sig_id`, `significant_share = sig_share`, `target_count`.
   - `rework_value_kept_eur = CASE WHEN r1 AND stock_qty > 0 THEN excess_value_eur * LEAST(1, target_demand_sum / stock_qty) END`.
   - `sell_back_unit_price = CASE WHEN r2 THEN cm_unit_price END`; `sell_back_recovery = CASE WHEN r2 THEN cm_unit_price * stock_qty END`.
   - `keep_value_eur = excess_value_eur`; `scrap_writeoff_eur = excess_value_eur`.
   - `months_of_cover = CASE WHEN consumption_12m > 0 THEN stock_qty / (consumption_12m / 12) END`.
   - `bu_agrees = CASE WHEN bu_route IS NULL THEN NULL ELSE (CASE route WHEN 'SELL_BACK_CM' THEN 'SELL_BACK' ELSE route END) = bu_route END`.
   - `ETL_LOADDATE = current_date()`, `SOURCE_SNAPSHOT_DATE = DATE'{le_snapshot_date}'`.
   - `reason` (plain text, no price): 
     - R1: `concat('Rework: component ', sig_id, ' is ', CAST(ROUND(sig_share * 100) AS INT), '% of the part''s standard price; used in ', target_count, ' other parts that have demand', CASE WHEN reviewed_count > 0 THEN concat(' (', reviewed_count, ' reviewed before by engineers)') ELSE '' END, '.')`
     - R2: `Sell back to CM: the part is on the CM price list; the ME or buyer still confirms with the CM.`
     - R3: `concat('Keep for future demand: last consumed in ', date_format(last_consumption_month, 'MMM yyyy'), ' at plant ', plant, ', within the last 24 months, and the part is not end-of-life in Teamcenter.')`
     - R4: `concat('Scrap: no rework target with demand, not on the CM price list, and ', CASE WHEN last_consumption_month IS NULL THEN 'no consumption month is recorded in the supply and demand data' WHEN keep1 AND is_eol THEN 'the part is end-of-life in Teamcenter' ELSE concat('the last consumption was in ', date_format(last_consumption_month, 'MMM yyyy'), ', older than 24 months') END, '.')`
4. `SQL_ROUTE_CHECK` is a `UNION ALL` of 8 selects over `v_rule_flags`, one per (route, check_no), each with `result` and `detail`. Rows (`result` is `PASS` when the condition holds, `FAIL` when it does not, `NOT_REACHED` when the earlier check of the same route did not pass):

| route | check_no | check_name | PASS when | detail on PASS | detail on FAIL | NOT_REACHED when |
|---|---|---|---|---|---|---|
| KEEP_FUTURE_DEMAND | 1 | Consumed in the 24 months before 2026-05-01 (May 2024 to April 2026) at this plant | `keep1` | `Last consumption <MMM yyyy>` | `Last consumption <MMM yyyy>, older than 24 months`; without a month: `No consumption month in the supply and demand data` | never |
| KEEP_FUTURE_DEMAND | 2 | Not end-of-life in Teamcenter | `NOT is_eol` | `Not on the Teamcenter end-of-life list` | `On the Teamcenter end-of-life list` | check 1 not PASS |
| REWORK | 1 | Description contains ASSY or INSTL | `rw1` | `Description: <material_desc>` | `Description has no ASSY or INSTL` | never |
| REWORK | 2 | Direct components and the part's standard price are known | `rw2` | `<component_count> direct components (BOM level 1)` | `No direct components found or the part standard price is missing` | check 1 not PASS |
| REWORK | 3 | One component clearly dominates the part's price (at least 40% and 1.4 times the next) | `rw3` | `Component <sig_id> is <ROUND(sig_share*100)>% of the part's standard price` | `No component stands out (largest share <ROUND(top_share*100)>%)`; without a priced component: `No component has a standard price` | check 2 not PASS |
| REWORK | 4 | Another part uses that component and has demand | `rw4` | `<target_count> other parts use it and have demand` | `No other part that uses component <sig_id> has demand` | check 3 not PASS |
| SELL_BACK_CM | 1 | The part is on the CM price list | `on_cm_list` | `On the CM price list` | `Not on the price list` | never |
| SCRAP | 1 | No other route applies | `NOT (r1 OR r2 OR r3)` | `No other route applies` | `Route <label of route> applies first` | never |

5. `SQL_SOURCE_DATE`: 9 rows by `VALUES`, in this order and with these texts (`ETL_LOADDATE = current_date()`):

| source_name | source_table | source_date | date_note |
|---|---|---|---|
| Goods movements (MB51) | consumption_mb51 | 2026-05-25 | extract date in the table comment |
| Teamcenter end-of-life | teamcenter_eol_parts | 2026-05-25 | extract date in the table comment |
| LE report | le_202604 | 2026-04-30 | month-end of the April 2026 report; the day is assumed |
| Material master per plant | v_material_plant | `to_date(substring(MAX(batchrun_date), 1, 8), 'yyyyMMdd')` for plants 8200 and 2900 | latest load of the view |
| Scrap history | scrap_history | 2026-05-25 | extract date in the table comment |
| Supply and demand | supply_demand_202605 | 2026-05-01 | snapshot date in the table comment |
| BOM | v_bom | 2026-11-02 | load date of the extract |
| CM price list | cm_price_list_2025 | 2025-11-04 | date in the table comment |
| Rework list | rework_old_new_part | `CAST(MAX(date_added) AS DATE)` | latest pair added |

6. `fx_main`: validation → create both temporary views → `fx_overwrite_table` T-05 → `fx_check_row_parity("fact_recommendation", n_scope)` → T-06 → `fx_check_row_parity("fact_route_check", 8 * n_scope)` → T-07 → `fx_check_row_parity("dim_source_date", 9)`.

Constants: route order of checks and the 8 rows as in the table; `24 months` window parameters above.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No supply-and-demand row | `last_consumption_month` NULL | `keep1` NULL → treated as false; R3 not met; reason R4 uses "no consumption month is recorded…" (D-08) |
| On the CM price list and an assembly with a rework target | 1 part | recommendation R1; `sell_back_possible` true; check SELL_BACK_CM 1 PASS |
| CM row without parseable price | `unit_price` NULL | `sell_back_possible` true; `sell_back_unit_price` and `sell_back_recovery` NULL |
| Stock quantity 0 | `stock_qty = 0` | `rework_value_kept_eur` NULL (no division) |
| Row count differs from T-01 | T-05 has 962 rows | `ValueError("fact_recommendation must have 963 rows")`, run fails |
| Reason or detail would contain a price | any | never built; assertion a29 guards |

#### 8. Acceptance criteria and tests

Test file: `nb_01_test_data_contract.py` · fixtures: the tables.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F04-1 | Given T-01 to T-04, when nb_04 ran, then 963 recommendations with R1 16, R2 30, R3 369, R4 548 and every route is one of the four (proves PRD A.7 first criterion) | a17, a18, a31 | tables | `963`; `R1=16;R2=30;R3=369;R4=548`; `0` |
| AC-F04-2 | Given the checks, when nb_04 ran, then 7,704 unique rows and the pass counts per check | a20, a21 | tables | `7704/7704`; string of a21 |
| AC-F04-3 | Given worked example 1, when nb_04 ran, then Rework, component 1213-418-01 at 0.473, 9 targets, kept EUR 337,325 and the reason of PRD A.3 (proves PRD A.4 example 1) | a25 | `8200|1240-730-01` | `R1|1213-418-01|0.473|9|337325|Rework: component 1213-418-01 is 47% of the part's standard price; used in 9 other parts that have demand.` |
| AC-F04-4 | Given worked example 2, when nb_04 ran, then Rework, share 0.551, 9 targets, five reviewed before, kept EUR 676,411 (proves PRD A.4 example 2) | a27 | `8200|1300-337-01` | string of a27 |
| AC-F04-5 | Given the texts, when nb_04 ran, then no reason or detail contains a price (proves BR-09) | a29 | tables | `0` |
| AC-F04-6 | Given part `8200|1300-337-01`, when nb_04 ran, then its eight checks read: KEEP 1 PASS `Last consumption Jan 2025`, KEEP 2 PASS `Not on the Teamcenter end-of-life list`, REWORK 1 PASS `Description: INSTL-GP 2HCL/3ETCH/1DEP/2DOP`, REWORK 2 PASS `47 direct components (BOM level 1)`, REWORK 3 PASS `Component 1213-418-01 is 55% of the part's standard price`, REWORK 4 PASS `9 other parts use it and have demand`, SCRAP 1 FAIL `Route Rework applies first`, SELL_BACK_CM 1 FAIL `Not on the price list` | `a_f04_checks` (query in the pull request description; not part of the 31) | `8200|1300-337-01` | texts as stated |

Integration / evaluation checks (run by a human in dev): run nb_02, nb_03, nb_04, then nb_01; all 31 pass.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Using `bu_disposition` or `bu_route` in any rule; AI or scoring; reading `v_bom`; the views; changing a rule order; new columns.

**How a human tests it:** 1) Run `nb_04_prepare_recommendation`. 2) Run `nb_01_test_data_contract`; all 31 pass. 3) `SELECT reason FROM sandbox_others.eo_disposition_gold.fact_recommendation WHERE material = '1300-337-01'` returns the text of a27.

---

### v1/F-05 — Create the four gold views

| Field | Value |
|---|---|
| Module / layer | `data_prep` — pipelines (TSD §4, §11.1) |
| Type | pipeline (notebook) |
| Size | S |
| Depends on / related to | v1/F-04 (depends on: T-05) |
| PRD refs | PRD-001 A.2 (review status), A.8 (worklist, Keep and Scrap evidence), A.7 (BU agreement) |
| TSD refs | §5.2 T-08, T-09, T-10, T-11, T-12 |
| Standards applied | BR-09, BR-12, skill:data_engineering §2, §3, references/delivery-specs.md §2 |

#### 1. Context
The app reads four gold views. They exist today; the notebook keeps their SQL in the repository and creates them when missing, so a clean schema can be rebuilt. Views are the right object type: pure SQL over small slices (`data_engineering` §2).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-04 | v1 | depends on | `eo_disposition_gold.fact_recommendation` (cols `plant, material, recommended_route, rule_id, rework_possible, sell_back_possible, keep_possible, scrap_possible, bu_agrees`) | To do |
| v1/F-02 | v1 | depends on | `eo_disposition_silver.scope_part` (cols `plant, material, material_desc, stock_qty, excess_value_eur, bu_disposition, bu_route`) | To do |

**Rules carried over from those features:** `review_status` values are exactly `OPEN`, `ACCEPTED`, `CHANGED`, `REJECTED`; `me_decision` values in T-12 are `ACCEPTED`, `MODIFIED`, `REJECTED` and `MODIFIED` maps to `CHANGED`.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/pipelines/notebooks/nb_05_create_gold_views.py` | notebook that creates T-08 to T-11 |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-05, T-01, T-12, `consumption_mb51`, `scrap_history` | as in the view SQL below | — | — |
| T-08 `fact_worklist` | — | view, 18 columns | `CREATE VIEW IF NOT EXISTS` |
| T-09 `fact_keep_movement_month` | — | view, 6 columns | `CREATE VIEW IF NOT EXISTS` |
| T-10 `fact_scrap_request` | — | view, 9 columns | `CREATE VIEW IF NOT EXISTS` |
| T-11 `agg_bu_agreement` | — | view, 4 columns | `CREATE VIEW IF NOT EXISTS` |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| `scope_part` s | `fact_recommendation` r | INNER | `r.plant = s.plant AND r.material = s.material` | none | 963 rows |
| s | latest decision `cur` | LEFT | `c.plant = s.plant AND c.material = s.material` | latest row per part | one row per s |
| `scope_part` s | `consumption_mb51` m | INNER | `m.material_key = s.material` | `m.debit_credit_ind_key = 'H'` | rows only for parts with MB51 data |
| `scope_part` s | `scrap_history` h | INNER | `h.material = s.material` | none | rows only for parts with scrap requests |

#### 5. Interfaces

```python
def fx_create_view_if_missing(view_name: str, create_sql: str) -> bool:
    """Run `create_sql` when `view_name` does not exist. Returns True when it created the view."""
```

#### 6. Implementation steps

1. Parameters: `catalog`, `schema_poc`, `schema_silver`, `schema_gold`.
2. Four statements, each starting `CREATE VIEW IF NOT EXISTS {catalog}.{schema_gold}.<name> AS`; the SELECT is exactly the view definition that exists today:

```sql
-- fact_worklist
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

-- fact_keep_movement_month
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

-- fact_scrap_request
SELECT s.plant AS part_plant, s.material, h.gsn_ia_request_id AS request_id, h.plant AS request_plant,
  CAST(h.created_on AS DATE) AS created_date, CAST(h.pstng_date AS DATE) AS posting_date,
  h.quantity, h.status_description AS status, h.total_extended_cost_eur AS request_total_eur
FROM {catalog}.{schema_silver}.scope_part s
JOIN {catalog}.{schema_poc}.scrap_history h ON h.material = s.material

-- agg_bu_agreement
SELECT plant, recommended_route, COUNT(*) AS parts_with_bu_label,
  SUM(CASE WHEN bu_agrees THEN 1 ELSE 0 END) AS parts_agree
FROM {catalog}.{schema_gold}.fact_recommendation WHERE bu_agrees IS NOT NULL GROUP BY plant, recommended_route
```
3. The notebook prints, per view, `created` or `kept`. A created view gets its table comment: `Worklist row per part: facts, recommendation and current review status`, `Goods issues (MB51) per month for parts in scope; evidence for Keep only`, `Scrap requests (ZMM_GSNIA) for the parts in scope; request_total_eur is the total of the whole request`, `Agreement of the recommended route with the BU label, parts that carry a decided BU label` (set with `COMMENT ON TABLE` after creation).
4. `fx_main`: validation (T-05 and T-12 exist) → create the four views in the order above.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| View exists | existing view | kept, log line `fact_worklist: kept` |
| T-12 empty | 0 rows | every part `review_status = OPEN` |
| Two decisions for one part | same `decided_at` | the larger `decision_id` wins |
| Part without MB51 rows | 955 parts | no row in T-09 for it |
| Posting date text | `31-May-24` | parsed with `dd-MMM-yy` |

#### 8. Acceptance criteria and tests

Test file: `nb_01_test_data_contract.py` · fixtures: the tables.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F05-1 | Given an empty T-12, when the views exist, then every worklist row is OPEN and the count of rows is 963 (a23 passes) | a23 | T-12 empty | `963` |
| AC-F05-2 | Given T-05, when `agg_bu_agreement` is read, then 610 parts carry a decided BU label and 283 agree | a24 | T-05 | `610/283` |
| AC-F05-3 | Given the MB51 extract, when `fact_keep_movement_month` is read, then 8 distinct parts have rows (TSD D-09) | `a_f05_mb51` (query in the pull request description) | `SELECT COUNT(DISTINCT material) FROM fact_keep_movement_month` | `8` |

Integration / evaluation checks (run by a human in dev): run nb_05, then nb_01; a23 and a24 pass; the log shows `kept` four times when the views already exist.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Replacing or altering an existing view; column comments; any new view; materialized views; reading masked user columns.

**How a human tests it:** 1) Run `nb_05_create_gold_views`. 2) Run `nb_01_test_data_contract`. 3) `SELECT review_status, COUNT(*) FROM sandbox_others.eo_disposition_gold.fact_worklist GROUP BY 1` returns `OPEN | 963`.

---

### v1/F-06 — Schedule JOB-01 and bundle it

| Field | Value |
|---|---|
| Module / layer | `deploy` — bundle resources (TSD §4) |
| Type | job |
| Size | S |
| Depends on / related to | v1/F-01 to v1/F-05 (depends on all five notebooks) |
| PRD refs | PRD-001 A.6 (prepared once a day, 60 seconds per part) |
| TSD refs | §2.2 JOB-01, §10, D-17, D-20 |
| Standards applied | skill:data_engineering §9, §10 |

#### 1. Context
One Lakeflow job runs the notebooks in order every day and ends with the data-contract test.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-01 to v1/F-05 | v1 | depends on | notebooks `nb_01_test_data_contract`, `nb_02_prepare_scope`, `nb_03_prepare_bom`, `nb_04_prepare_recommendation`, `nb_05_create_gold_views` under `pipelines/notebooks/`; widgets `catalog`, `schema_poc`, `schema_silver`, `schema_gold` | To do |

**Rules carried over from those features:** notebooks read the four widgets listed above and nothing else.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/databricks.yml` | bundle name, variables, target `dev` |
| create | `EO-DISPOSITION-POC/resources/jobs.yml` | JOB-01 |
| create | `EO-DISPOSITION-POC/pyproject.toml` | project metadata, ruff line length 100 |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| none | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

`databricks.yml` content: `bundle.name: eo-disposition-poc`; `include: [resources/*.yml]`; `variables`: `catalog` default `sandbox_others`, `schema_poc` default `eo_disposition_poc`, `schema_silver` default `eo_disposition_silver`, `schema_gold` default `eo_disposition_gold`, `warehouse_id` (no default), `alert_email` (no default), `job_sp` (no default), `workspace_host` (no default); `targets.dev.workspace.host: ${var.workspace_host}`; no `prod` target (D-17).

JOB-01 in `resources/jobs.yml`: key `eo_poc_prepare_daily`; `name: eo_poc_prepare_daily`; `tags: {project_id: EO-DISPOSITION-POC}`; `schedule: {quartz_cron_expression: "0 30 6 * * ?", timezone_id: "Asia/Singapore", pause_status: UNPAUSED}`; `max_concurrent_runs: 1`; `run_as: {service_principal_name: ${var.job_sp}}`; `email_notifications: {on_failure: [${var.alert_email}]}`; `parameters`: the four widgets with `${var.…}` defaults; serverless (no cluster block); tasks, each `notebook_task.notebook_path` under `pipelines/notebooks/`, `max_retries: 1`, `timeout_seconds: 3600`:

| task_key | notebook | depends_on |
|---|---|---|
| `prepare_scope` | `nb_02_prepare_scope` | — |
| `prepare_bom` | `nb_03_prepare_bom` | `prepare_scope` |
| `prepare_recommendation` | `nb_04_prepare_recommendation` | `prepare_bom` |
| `create_gold_views` | `nb_05_create_gold_views` | `prepare_recommendation` |
| `test_data_contract` | `nb_01_test_data_contract` | `create_gold_views` |

#### 6. Implementation steps

1. Write the three files exactly as described in §5; YAML uses two-space indentation.
2. Validate with `databricks bundle validate -t dev` (the Builder records the output in the pull request).
3. Deploy with `databricks bundle deploy -t dev --var workspace_host=<host> --var warehouse_id=<id> --var alert_email=<mail> --var job_sp=<sp>` and run the job once with `databricks bundle run eo_poc_prepare_daily -t dev`.

Constants: cron `0 30 6 * * ?`, time zone `Asia/Singapore`, retries 1, timeout 3600 s (D-20).

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| A task fails | nb_03 raises | later tasks are skipped; tables keep the previous day; failure email goes to `alert_email` |
| Two runs overlap | manual run during schedule | `max_concurrent_runs: 1` queues the second |
| Variable missing | `warehouse_id` not set | `bundle validate` fails with the variable name |

#### 8. Acceptance criteria and tests

Test file: none (configuration); checks are run by `bundle validate` and one run.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F06-1 | Given the files, when `databricks bundle validate -t dev` runs, then it ends without errors | `bundle_validate` | the three files | exit code 0 |
| AC-F06-2 | Given a deployed job, when it runs once, then the five tasks succeed in the order of §5 within 30 minutes (proves PRD A.6 and EX-v1-5) | `job_run` | dev workspace | run state `SUCCESS`, duration under 1,800 s |
| AC-F06-3 | Given the last task, when the run ends, then `nb_01` printed `31 passed, 0 failed` | `job_run_test_task` | task output | `31 passed, 0 failed` |

Integration / evaluation checks (run by a human in dev): open the job in the workspace; the tag `project_id = EO-DISPOSITION-POC` and the schedule are shown.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** A `prod` target; the app resource (v3/F-03); alert channels other than email; new notebooks; secrets.

**How a human tests it:** 1) Deploy the bundle to dev and start the job from the Jobs page. 2) Wait for `SUCCESS`; open the `test_data_contract` task output. 3) Confirm the last line `31 passed, 0 failed`.

---

## 5. Change log

| Date | Change | Features | Source (PRD / CR) | Approved by |
|---|---|---|---|---|
| 2026-12-09 | Initial set | all | PRD-001 v3.1 | |
