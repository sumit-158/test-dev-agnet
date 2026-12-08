# Feature Set v1 — Risk Inventory Disposition Intelligence Platform, PoC (EO-DISPOSITION-POC) — Recommendation engine

| Field | Value |
|---|---|
| Feature set | v1 — PoC: Recommendation engine |
| TSD version | TSD-EO-DISPOSITION-POC v1.0 |
| Source PRD(s) | PRD-001 Addendum A.2 to A.7, A.9 |
| Status | Approved |
| Approved by / date | Sumit/08-12-2026  |
| Depends on sets | — |
| Context library version | 2026.12.02-1 |

## 1. What this feature set delivers

**Goal:** After this set is merged, JOB-01 runs daily and every one of the 963 in-scope parts has a rules-based recommendation, a reason and the evidence for all four routes in gold tables; both worked examples give Rework; the agreement with the BU label is a query result.

**Builds on (already exists before this set):** the source tables and views SRC-01 to SRC-09 and T-11 in `sandbox_others.eo_disposition_poc` (read only).

**Adds:** schemas `eo_disposition_silver` and `eo_disposition_gold`; T-01 to T-06, T-10 (tables); T-07, T-08, T-09, T-12 (views); notebooks NB-00 to NB-05; JOB-01; `databricks.yml`.

| In scope | Out of scope (later set or never) |
|---|---|
| Rules R1 to R4, reasons, route checks, route outcomes, source dates, BU agreement view | Any app code, API or screen (v2) |
| Daily job and failure email | IC progress figures (v3) |
| Unit tests of the rule functions | Any model call (never in PoC) |

## 2. Set exit criteria

| ID | The set is done when… | Checked by |
|---|---|---|
| EX-v1-1 | T-05 has 963 rows (729 for plant 8200, 234 for plant 2900), one per part of T-01, each with a non-empty `reason`; T-06 has 8 rows per part (7,704 rows) | SQL in `tests/integration/test_f05_recommendation.py` |
| EX-v1-2 | Golden examples 1 and 2 (PRD A.4) have `recommended_route = 'REWORK'`; example 1 has targets `1265-550-01` and `1276-172-01` with demand and `1272-083-01` without; example 2 has 5 targets with `reviewed_before = true` and `has_demand = true` | `tests/integration/test_f03_rework_evidence.py`, `test_f05_recommendation.py` |
| EX-v1-3 | With the default thresholds the route counts are Rework 16, Sell back to CM 30, Keep 369, Scrap 548 (prototype of 2026-12-03; a change needs an explanation in the pull request) | SQL in `test_f05_recommendation.py` |
| EX-v1-4 | The agreement share of recommendation and BU label is reported from T-12 and pasted in the pull request of v1 / F-07 | query in v1 / F-07 §8 |
| EX-v1-5 | JOB-01 runs end to end in under 15 minutes, twice in a row with identical row counts, and the notebooks read `v_bom` only with a filter on `top_level_id` or `child_id` | v1 / F-07 §8 and `tests/unit/pipelines/test_f03_bom_filters.py` |

## 3. Build order

| # | Feature | Title | Module | Depends on / related to | Size | Status | PR |
|---|---|---|---|---|---|---|---|
| 1 | v1/F-01 | Create schemas, tables and views | `pipelines` | — | M | To do | |
| 2 | v1/F-02 | Build the in-scope part table (T-01) | `pipelines` | v1/F-01 | M | To do | |
| 3 | v1/F-03 | Build the rework evidence (T-02, T-03) | `pipelines` | v1/F-01, v1/F-02 | M | To do | |
| 4 | v1/F-04 | Build the CM price match (T-04) | `pipelines` | v1/F-01, v1/F-02 | S | To do | |
| 5 | v1/F-05 | Build the recommendation, checks and source dates (T-05, T-06, T-10) | `pipelines` | v1/F-02, v1/F-03, v1/F-04 | M | To do | |
| 6 | v1/F-06 | Unit-test the rule functions (NB-05) | `pipelines` | v1/F-02, v1/F-05 | S | To do | |
| 7 | v1/F-07 | Define JOB-01 and run the golden check | `pipelines` | v1/F-02 … v1/F-06 | S | To do | |

Feature references are written `v{set}/F-{nn}`. Status: To do → In progress → In review → Human testing → Done (Blocked, Dropped). Only a human sets Done.

**Notebook rules for all features of this set (skill `data_engineering` `notebook-style.md`):** cell order = Header, Parameters (variable assignments only), Functions (`fx_` only), Input data validation, Business logic, Main (`fx_main()` is the last cell), no hand-off cell (none of the notebooks starts another). Parameters read job widgets with the defaults below. Engine for every step: Spark SQL through `spark.sql`; plain Python only for parameters, assertions and logging, on at most 963 rows of data. Every table write is `INSERT OVERWRITE` of the full table (the tables hold fewer than 10,000 rows each; full refresh of a small slice, row counts stated per feature). Common parameter values (every notebook defines the ones it uses):

```python
catalog = dbutils.widgets.get("catalog")            # default "sandbox_others"
schema_src = dbutils.widgets.get("schema_source")   # default "eo_disposition_poc"
schema_silver = dbutils.widgets.get("schema_silver")# default "eo_disposition_silver"
schema_gold = dbutils.widgets.get("schema_gold")    # default "eo_disposition_gold"
scope_plants = ("8200", "2900")
min_excess_eur = 10000
le_snapshot_date = "2026-04-30"
sd_snapshot_date = "2026-05-01"
```

---

## 4. Features

### v1/F-01 — Create schemas, tables and views

| Field | Value |
|---|---|
| Module / layer | `pipelines` — notebook NB-00 (TSD §4, §11.1) |
| Type | table |
| Size | M |
| Depends on / related to | none; every other feature of v1 depends on it |
| PRD refs | PRD-001 A.2, A.6, A.7 |
| TSD refs | §5.1, §5.2 T-01 to T-10, T-12 |
| Standards applied | BR-11, BR-12 (column semantics), skill:data_engineering §1, §2, §3, §6 (comments, audit columns), skill:data_engineering `references/notebook-style.md` §1 to §3 |

#### 1. Context

All derived data lives in two new schemas. This feature creates them once, with every table, view and column comment, so that the other notebooks only write rows. It also adds the shared fixture for integration tests.

#### 2. Related features — context from earlier work

None — this is the first feature. Existing source objects it reads: SRC-01 `le_202604`, SRC-08 `scrap_history`, SRC-09 `consumption_mb51`, T-11 `disposition_decision` (columns `decision_id`, `plant`, `material`, `recommended_disposition`, `recommendation_reason`, `me_decision`, `final_disposition`, `selected_candidate_pn`, `decision_comments`, `decided_by`, `decided_at`).

**Rules carried over from those features:** None.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/pipelines/nb_00_create_objects.py` | NB-00 |
| create | `EO-DISPOSITION-POC/tests/integration/conftest.py` | fixture `dev_sql` |
| create | `EO-DISPOSITION-POC/tests/integration/test_f01_objects.py` | tests for this feature |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-01 to T-06, T-10 | — | all (DDL) | `CREATE TABLE IF NOT EXISTS`, empty |
| T-07, T-08, T-09, T-12 | source columns in the SQL below | views | `CREATE OR REPLACE VIEW` |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| T-01 `scope_part` s | SRC-09 `consumption_mb51` m (T-07) | INNER | `m.material_key = s.material` | `m.debit_credit_ind_key = 'H'` | one row per plant, material, month, plant scope |
| T-01 s | SRC-08 `scrap_history` h (T-08) | INNER | `h.material = s.material` | none | one row per scrap request item |
| T-01 s | T-05 r (T-09) | INNER | `r.plant = s.plant AND r.material = s.material` | none | one row per part |
| T-09 | latest T-11 row per part | LEFT | `c.plant = s.plant AND c.material = s.material` | latest by `decided_at DESC, decision_id DESC` | at most one decision per part |

#### 5. Interfaces

**Functions added by this feature (notebook functions):**

```python
def fx_run_sql(statement: str) -> None:
    """Run one SQL statement with spark.sql and log its first 60 characters. Raises on a Spark error."""

def fx_check_objects_exist(schema: str, names: list[str], kind: str) -> None:
    """Raise ValueError naming the first missing object. kind is "TABLE" or "VIEW"."""
```

#### 6. Implementation steps

1. Cell Parameters: `catalog`, `schema_src`, `schema_silver`, `schema_gold` as in §3 of this file; `poc = f"{catalog}.{schema_src}"`, `silver = f"{catalog}.{schema_silver}"`, `gold = f"{catalog}.{schema_gold}"`.
2. Cell Functions: `fx_run_sql`, `fx_check_objects_exist`.
3. Cell Input validation: `SELECT COUNT(*) FROM {poc}.le_202604` > 0 and `SELECT COUNT(*) FROM {poc}.disposition_decision` succeeds (table exists; 0 rows is valid); raise otherwise.
4. Cell Business logic: the statements below, one `fx_run_sql` call per statement, in this order (schemas, silver tables, gold tables, views).
5. `fx_main()`: run the statements, then `fx_check_objects_exist(schema_silver, ["scope_part","bom_component","where_used_target","cm_price_match"], "TABLE")`, `fx_check_objects_exist(schema_gold, ["fact_recommendation","fact_route_check","dim_source_date"], "TABLE")`, `fx_check_objects_exist(schema_gold, ["fact_keep_movement_month","fact_scrap_request","fact_worklist","agg_bu_agreement"], "VIEW")`.
6. Create `tests/integration/conftest.py` with fixture `dev_sql(query: str, params: dict | None = None) -> list[dict]` that runs a statement on the dev warehouse with `databricks-sql-connector` using environment variables `DATABRICKS_HOST`, `DATABRICKS_TOKEN`, `DATABRICKS_WAREHOUSE_ID`, and registers marker `integration`.

```sql
CREATE SCHEMA IF NOT EXISTS ${catalog}.eo_disposition_silver COMMENT 'EO disposition PoC: cleaned and conformed facts per part (derived, rebuilt daily by JOB-01)';
CREATE SCHEMA IF NOT EXISTS ${catalog}.eo_disposition_gold COMMENT 'EO disposition PoC: recommendation, checks and views read by the app';

CREATE TABLE IF NOT EXISTS ${silver}.scope_part (
  plant STRING COMMENT 'SAP plant code, 8200 or 2900',
  material STRING COMMENT 'SAP part number',
  material_desc STRING COMMENT 'Part description from the LE report',
  is_assembly BOOLEAN COMMENT 'Description contains ASSY or INSTL (case-insensitive)',
  stock_qty DECIMAL(38,6) COMMENT 'On-hand quantity (LE total_valuated_stock_qty)',
  excess_value_eur DECIMAL(38,2) COMMENT 'Excess value in EUR against 18 months of demand',
  bu_disposition STRING COMMENT 'BU label as in the LE report; comparison only, never a rule input',
  bu_route STRING COMMENT 'BU label mapped to KEEP_FUTURE_DEMAND, REWORK, SELL_BACK or SCRAP; NULL when not decided',
  x_plant_material_status STRING COMMENT 'Cross-plant material status (MM03) from the LE report',
  kpu_description STRING COMMENT 'Key product unit that owns the part',
  vendor_desc STRING COMMENT 'Supplier name',
  demand_18m_plant DECIMAL(38,6) COMMENT 'Demand next 18 months at this plant (LE)',
  demand_18m_global DOUBLE COMMENT 'Demand next 18 months, all plants (LE)',
  consumption_12m DOUBLE COMMENT 'Quantity consumed in the past 12 months (LE)',
  has_sd_row BOOLEAN COMMENT 'A row exists in supply_demand_202605 for this plant and part',
  has_material_plant_row BOOLEAN COMMENT 'A row exists in v_material_plant for this plant and part',
  procurement_type STRING COMMENT 'F bought in, E made in-house',
  last_consumption_month DATE COMMENT 'First day of the last consumption month at this plant; NULL when unknown',
  standard_price_local DECIMAL(17,3) COMMENT 'Standard price per unit in local currency',
  currency STRING COMMENT 'Currency of standard_price_local',
  standard_price_eur DOUBLE COMMENT 'Standard price per unit in EUR (supply and demand data)',
  lead_time_days DECIMAL(17,3) COMMENT 'Planned delivery time in days',
  is_eol BOOLEAN COMMENT 'Part is end-of-life in Teamcenter',
  ETL_LOADDATE DATE COMMENT 'Day the row was loaded',
  SOURCE_SNAPSHOT_DATE DATE COMMENT 'Snapshot date of the LE report'
) COMMENT 'One row per plant and part in the PoC scope (Risk, plants 8200 and 2900, excess value EUR 10,000 or more)';

CREATE TABLE IF NOT EXISTS ${silver}.bom_component (
  plant STRING COMMENT 'Plant of the part',
  material STRING COMMENT 'Assembly part number (BOM top item)',
  component_id STRING COMMENT 'Direct component (BOM level 1)',
  component_qty DECIMAL(17,3) COMMENT 'Quantity of the component per one part',
  component_price_local DECIMAL(17,3) COMMENT 'Component standard price in local currency; NULL when no price',
  component_value_local DECIMAL(38,3) COMMENT 'Quantity x price in local currency; NULL when no price',
  price_share DOUBLE COMMENT 'Component value / standard price of the part (both at the part plant); NULL when a price is missing',
  has_price BOOLEAN COMMENT 'Component has a standard price above 0',
  share_rank INT COMMENT '1 = largest share among components with a price; NULL without price',
  is_significant BOOLEAN COMMENT 'Largest share, at least 0.40 and at least 1.4 times the second largest',
  ETL_LOADDATE DATE COMMENT 'Day the row was loaded',
  SOURCE_SNAPSHOT_DATE DATE COMMENT 'Load date of the BOM extract'
) COMMENT 'Direct components (BOM level 1) of the assemblies in scope, with price share of the part';

CREATE TABLE IF NOT EXISTS ${silver}.where_used_target (
  plant STRING COMMENT 'Plant of the risk part',
  material STRING COMMENT 'Risk part number',
  component_id STRING COMMENT 'Significant component of the risk part',
  target_id STRING COMMENT 'Other part that uses the component directly',
  target_desc STRING COMMENT 'Description of the target',
  target_component_qty DECIMAL(17,3) COMMENT 'Quantity of the component in the target',
  target_price_local DECIMAL(17,3) COMMENT 'Target standard price in local currency of the plant',
  target_share DOUBLE COMMENT 'Component value / target standard price; NULL when a price is missing',
  target_demand_18m DOUBLE COMMENT 'Demand of the target at the plant, next 18 months; 0 when none',
  has_demand BOOLEAN COMMENT 'target_demand_18m is above 0',
  covered_units DECIMAL(38,3) COMMENT 'Units of our stock the target demand covers: least(demand, stock)',
  covers_stock_all BOOLEAN COMMENT 'Target demand is at least our stock quantity',
  reviewed_before BOOLEAN COMMENT 'Engineers paired the risk part and the target in the rework list',
  target_rank INT COMMENT 'Rank among targets with demand: reviewed before, then share, then part number; NULL without demand',
  ETL_LOADDATE DATE COMMENT 'Day the row was loaded',
  SOURCE_SNAPSHOT_DATE DATE COMMENT 'Load date of the BOM extract'
) COMMENT 'Where-used list of the significant component of each risk part';

CREATE TABLE IF NOT EXISTS ${silver}.cm_price_match (
  material STRING COMMENT 'ASM part number on the CM price list',
  cm_row_no INT COMMENT 'Row number per part: lowest price first',
  cm_name STRING COMMENT 'Contract manufacturer (mfr); often empty',
  unit_price DECIMAL(38,6) COMMENT 'Agreed 2025 unit price as a number; currency not stated; confidential (library BR-09)',
  unit_price_raw STRING COMMENT 'Price text as uploaded',
  lead_time_days BIGINT COMMENT 'CM lead time',
  is_lowest_price BOOLEAN COMMENT 'This row has the lowest price of the part',
  ETL_LOADDATE DATE COMMENT 'Day the row was loaded',
  SOURCE_SNAPSHOT_DATE DATE COMMENT 'Date of the CM price list'
) COMMENT 'CM price list rows for the parts in scope';

CREATE TABLE IF NOT EXISTS ${gold}.fact_recommendation (
  plant STRING COMMENT 'Plant of the part',
  material STRING COMMENT 'Part number',
  recommended_route STRING COMMENT 'KEEP_FUTURE_DEMAND, REWORK, SELL_BACK_CM or SCRAP',
  rule_id STRING COMMENT 'R1 rework, R2 sell back, R3 keep, R4 scrap',
  reason STRING COMMENT 'Plain-text reason naming the facts used; never contains a price',
  rework_possible BOOLEAN COMMENT 'Rule R1 is met',
  sell_back_possible BOOLEAN COMMENT 'Rule R2 is met',
  keep_possible BOOLEAN COMMENT 'Rule R3 is met',
  scrap_possible BOOLEAN COMMENT 'Always true',
  significant_component_id STRING COMMENT 'Significant component; NULL when none',
  significant_share DOUBLE COMMENT 'Share of that component',
  target_count INT COMMENT 'Targets with demand',
  rework_value_kept_eur DECIMAL(38,2) COMMENT 'Excess value x least(1, target demand / stock); NULL when rework is not possible',
  sell_back_unit_price DECIMAL(38,6) COMMENT 'Lowest CM price per unit; confidential; NULL when not on the list',
  sell_back_recovery DECIMAL(38,2) COMMENT 'Unit price x stock quantity; confidential; price-list currency',
  keep_value_eur DECIMAL(38,2) COMMENT 'Excess value held when kept',
  scrap_writeoff_eur DECIMAL(38,2) COMMENT 'Excess value written off when scrapped',
  months_of_cover DOUBLE COMMENT 'Stock / (12-month consumption / 12); NULL without consumption',
  bu_agrees BOOLEAN COMMENT 'Recommended route family equals BU route; NULL when the BU label is not decided',
  ETL_LOADDATE DATE COMMENT 'Day the row was loaded',
  SOURCE_SNAPSHOT_DATE DATE COMMENT 'Snapshot date of the LE report'
) COMMENT 'One recommendation per part from rules R1 to R4';

CREATE TABLE IF NOT EXISTS ${gold}.fact_route_check (
  plant STRING COMMENT 'Plant of the part',
  material STRING COMMENT 'Part number',
  route STRING COMMENT 'REWORK, SELL_BACK_CM, KEEP_FUTURE_DEMAND or SCRAP',
  check_no INT COMMENT 'Order of the check within the route, from 1',
  check_name STRING COMMENT 'What is checked, in business words',
  result STRING COMMENT 'PASS, FAIL or NOT_REACHED',
  detail STRING COMMENT 'The facts behind the result; never contains a price',
  ETL_LOADDATE DATE COMMENT 'Day the row was loaded'
) COMMENT 'Checks of each route per part, shown on the part review screen';

CREATE TABLE IF NOT EXISTS ${gold}.dim_source_date (
  source_name STRING COMMENT 'Name shown on screen',
  source_table STRING COMMENT 'Table or view read',
  source_date DATE COMMENT 'Date of the data',
  date_note STRING COMMENT 'How the date was found',
  ETL_LOADDATE DATE COMMENT 'Day the row was loaded'
) COMMENT 'Date of each data source';

CREATE OR REPLACE VIEW ${gold}.fact_keep_movement_month
COMMENT 'Goods issues (MB51) per month for parts in scope; evidence for Keep only'
AS SELECT s.plant, s.material,
  trunc(to_date(m.posting_date, 'dd-MMM-yy'), 'MM') AS movement_month,
  CASE WHEN CAST(m.plant_key AS STRING) = s.plant THEN 'THIS_PLANT' ELSE 'OTHER_PLANTS' END AS plant_scope,
  CAST(-SUM(m.quantity) AS DECIMAL(38,3)) AS issued_qty,
  COUNT(*) AS movement_count
FROM ${silver}.scope_part s
JOIN ${poc}.consumption_mb51 m ON m.material_key = s.material
WHERE m.debit_credit_ind_key = 'H'
GROUP BY s.plant, s.material, trunc(to_date(m.posting_date, 'dd-MMM-yy'), 'MM'),
  CASE WHEN CAST(m.plant_key AS STRING) = s.plant THEN 'THIS_PLANT' ELSE 'OTHER_PLANTS' END;

CREATE OR REPLACE VIEW ${gold}.fact_scrap_request
COMMENT 'Scrap requests (ZMM_GSNIA) for the parts in scope; request_total_eur is the total of the whole request'
AS SELECT s.plant AS part_plant, s.material, h.gsn_ia_request_id AS request_id, h.plant AS request_plant,
  CAST(h.created_on AS DATE) AS created_date, CAST(h.pstng_date AS DATE) AS posting_date,
  h.quantity, h.status_description AS status, h.total_extended_cost_eur AS request_total_eur
FROM ${silver}.scope_part s
JOIN ${poc}.scrap_history h ON h.material = s.material;

CREATE OR REPLACE VIEW ${gold}.fact_worklist
COMMENT 'Worklist row per part: facts, recommendation and current review status'
AS WITH cur AS (
  SELECT plant, material, recommended_disposition, me_decision, final_disposition, decided_at
  FROM ${poc}.disposition_decision
  QUALIFY ROW_NUMBER() OVER (PARTITION BY plant, material ORDER BY decided_at DESC, decision_id DESC) = 1)
SELECT s.plant, s.material, s.material_desc, s.stock_qty, s.excess_value_eur,
  r.recommended_route, r.rule_id, r.rework_possible, r.sell_back_possible, r.keep_possible, r.scrap_possible,
  s.bu_disposition, s.bu_route, r.bu_agrees,
  CASE c.me_decision WHEN 'ACCEPTED' THEN 'ACCEPTED' WHEN 'MODIFIED' THEN 'CHANGED'
       WHEN 'REJECTED' THEN 'REJECTED' ELSE 'OPEN' END AS review_status,
  c.final_disposition, c.decided_at,
  COALESCE(c.recommended_disposition <> r.recommended_route, FALSE) AS recommendation_changed_since_review
FROM ${silver}.scope_part s
JOIN ${gold}.fact_recommendation r ON r.plant = s.plant AND r.material = s.material
LEFT JOIN cur c ON c.plant = s.plant AND c.material = s.material;

CREATE OR REPLACE VIEW ${gold}.agg_bu_agreement
COMMENT 'Agreement of the recommended route with the BU label, parts that carry a decided BU label'
AS SELECT plant, recommended_route, COUNT(*) AS parts_with_bu_label,
  SUM(CASE WHEN bu_agrees THEN 1 ELSE 0 END) AS parts_agree
FROM ${gold}.fact_recommendation WHERE bu_agrees IS NOT NULL GROUP BY plant, recommended_route;
```

Constants: none beyond the parameters. `${catalog}`, `${silver}`, `${gold}`, `${poc}` are Python f-string substitutions of the parameter variables.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Source table missing | `disposition_decision` absent | the validation cell raises with the table name; nothing is created |
| Re-run | notebook run twice | no error, tables keep their rows (`IF NOT EXISTS`), views are replaced |
| Source column renamed | `consumption_mb51.posting_date` missing | `CREATE OR REPLACE VIEW` fails and the notebook stops with the Spark message |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/integration/test_f01_objects.py` · fixtures: `dev_sql`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F01-1 | Given NB-00 has run in dev, when `SHOW TABLES IN sandbox_others.eo_disposition_silver` and `...eo_disposition_gold` run, then the objects exist | `test_f01_ac1_objects_exist` | — | silver: `scope_part`, `bom_component`, `where_used_target`, `cm_price_match`; gold: `fact_recommendation`, `fact_route_check`, `dim_source_date`, `fact_keep_movement_month`, `fact_scrap_request`, `fact_worklist`, `agg_bu_agreement` |
| AC-F01-2 | Given empty tables, when each view is selected with `LIMIT 1`, then no error is raised | `test_f01_ac2_views_query` | — | 4 views return 0 rows without error |
| AC-F01-3 | Given NB-00 ran twice, when the table list is read again, then the same 11 objects exist | `test_f01_ac3_idempotent` | — | `COUNT(*) = 11` across both schemas |

Integration / evaluation checks (human, dev): run NB-00 as the job service principal; expected: the notebook ends without error and the log prints "11 objects verified". Data-quality checks (row count, grain, nulls) apply to filled tables and are in v1/F-02 to v1/F-05.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** loading any row; clustering or partitioning (tables are small); grants (done by the platform team, TSD D-04); the Python `${...}` substitutions must be f-strings, no new config files.

**How a human tests it:** 1) Run NB-00 in the dev workspace. 2) In the SQL editor run `SHOW TABLES IN sandbox_others.eo_disposition_gold`. 3) Run `pytest -m integration tests/integration/test_f01_objects.py`.

---

### v1/F-02 — Build the in-scope part table (T-01)

| Field | Value |
|---|---|
| Module / layer | `pipelines` — notebook NB-01 (TSD §4) |
| Type | pipeline |
| Size | M |
| Depends on / related to | v1/F-01 (depends on) |
| PRD refs | PRD-001 A.2 (population, FR-001, FR-002), A.3 (R3 inputs) |
| TSD refs | §5.2 SRC-01, SRC-02, SRC-03, SRC-07, T-01; D-12, D-15, D-18, D-28 |
| Standards applied | BR-11, BR-15, skill:data_engineering §3, §6, §7, §8, `references/notebook-style.md` §1 to §3, `references/spark-and-python.md` §1, §2, `references/delivery-specs.md` §4 |

#### 1. Context

T-01 is the single place where the population is cut and every fact of a part is collected, so that all later rules read one table. The BU label is stored but is never an input to any rule.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-01 | v1 | depends on | table `eo_disposition_silver.scope_part` with the columns listed in its DDL (§6 of F-01) | To do |

**Rules carried over from those features:** write mode is `INSERT OVERWRITE` of the full table; audit columns `ETL_LOADDATE`, `SOURCE_SNAPSHOT_DATE` are the last two columns.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/pipelines/nb_01_build_scope_part.py` | NB-01 |
| create | `EO-DISPOSITION-POC/tests/integration/test_f02_scope_part.py` | tests for this feature |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| SRC-01 `le_202604` | `plant`, `material`, `material_desc`, `main_category`, `total_valuated_stock_qty`, `excess_value_18_months_demand`, `bu_disposition`, `x_plant_material_status`, `kpu_description`, `vendor_desc`, `18_mths_demand`, `total_global_18_months_demand`, `12_mths_consumption` | — | — |
| SRC-02 `supply_demand_202605` | `plant` (BIGINT), `material`, `procurement_type`, `month_year_last_consumption`, `standard_price_eur` | — | — |
| SRC-03 `v_material_plant` | `plant`, `material`, `procurement_type`, `standard_price`, `currency`, `pdt` | — | — |
| SRC-07 `teamcenter_eol_parts` | `id` | — | — |
| T-01 | — | all 25 columns | `INSERT OVERWRITE` (963 rows expected) |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| `le_202604` l | `supply_demand_202605` s | LEFT | `s.material = l.material AND CAST(s.plant AS STRING) = l.plant` | none | one row per part (key unique, checked) |
| `le_202604` l | `v_material_plant` mp | LEFT | `mp.plant = l.plant AND mp.material = l.material` | none | one row per part (key unique for plants 8200 and 2900, checked) |
| `le_202604` l | distinct `teamcenter_eol_parts.id` e | LEFT | `e.id = l.material` | none | at most one row per part |

#### 5. Interfaces

**Functions added by this feature:**

```python
def fx_check_not_empty(table: str) -> None:
    """Raise ValueError('<table> is empty') when the table has no rows."""

def fx_check_unique(table: str, key_cols: list[str]) -> None:
    """Raise ValueError('<table> key <cols> is not unique') when COUNT(*) <> COUNT(DISTINCT key)."""

def fx_check_no_nulls(table: str, cols: list[str]) -> None:
    """Raise ValueError naming table and column when a column has a NULL."""

def fx_month_year_expr(col: str) -> str:
    """Return a Spark SQL expression that turns a number like 9.2025 into DATE '2025-09-01'; NULL when the month is outside 1 to 12 or the year outside 1990 to 2100 or the input is NULL."""

def fx_bu_route_expr(col: str) -> str:
    """Return a Spark SQL CASE expression that maps a BU label to a route code (D-12)."""

def fx_write_overwrite(df_sql: str, table: str) -> int:
    """INSERT OVERWRITE the table with the query result; return the row count written."""
```

| Input | Output |
|---|---|
| `fx_month_year_expr("m")` with m = 9.2025 | `DATE '2025-09-01'` |
| m = 6.201 | `DATE '2010-06-01'` |
| m = 13.2025 | NULL |
| `fx_bu_route_expr` with `'Sell to Vendor'` | `'SELL_BACK'` |
| with `'Pending Review'` | NULL |

#### 6. Implementation steps

1. Parameters: as in §3 of this file plus `targets = {"table": f"{silver}.scope_part"}`.
2. Functions: the six above (all start with `fx_`).
3. Input validation cell: `fx_check_not_empty` for `le_202604`, `supply_demand_202605`, `v_material_plant`, `teamcenter_eol_parts`; `fx_check_unique("{poc}.supply_demand_202605", ["plant","material"])`; `fx_check_unique("{poc}.le_202604", ["plant_part"])`.
4. Business logic: `fx_month_year_expr(col)` returns
   `CASE WHEN {col} IS NULL THEN NULL WHEN floor({col}) BETWEEN 1 AND 12 AND round(({col} - floor({col})) * 10000) BETWEEN 1990 AND 2100 THEN make_date(CAST(round(({col} - floor({col})) * 10000) AS INT), CAST(floor({col}) AS INT), 1) END`.
   `fx_bu_route_expr(col)` returns a CASE on `lower(trim({col}))`: `'opportunity for future demand'` → `'KEEP_FUTURE_DEMAND'`; `'rework'` → `'REWORK'`; `'sell to cm'`, `'sellback to cm'`, `'sell to vendor'`, `'sellback to vendor'` → `'SELL_BACK'`; `'proposed to scrap'` → `'SCRAP'`; ELSE NULL.
5. The query written to T-01 (parameters as `:name` are replaced by Python f-string values from the parameter cell):

```sql
SELECT l.plant, l.material, l.material_desc,
  (upper(l.material_desc) LIKE '%ASSY%' OR upper(l.material_desc) LIKE '%INSTL%') AS is_assembly,
  l.total_valuated_stock_qty AS stock_qty,
  CAST(l.excess_value_18_months_demand AS DECIMAL(38,2)) AS excess_value_eur,
  l.bu_disposition, {bu_route_expr} AS bu_route,
  l.x_plant_material_status, l.kpu_description, l.vendor_desc,
  l.`18_mths_demand` AS demand_18m_plant, l.total_global_18_months_demand AS demand_18m_global,
  l.`12_mths_consumption` AS consumption_12m,
  (s.material IS NOT NULL) AS has_sd_row, (mp.material IS NOT NULL) AS has_material_plant_row,
  COALESCE(mp.procurement_type, s.procurement_type) AS procurement_type,
  {month_year_expr} AS last_consumption_month,
  mp.standard_price AS standard_price_local, mp.currency, s.standard_price_eur,
  mp.pdt AS lead_time_days, (e.id IS NOT NULL) AS is_eol,
  current_date() AS ETL_LOADDATE, DATE'2026-04-30' AS SOURCE_SNAPSHOT_DATE
FROM {poc}.le_202604 l
LEFT JOIN {poc}.supply_demand_202605 s ON s.material = l.material AND CAST(s.plant AS STRING) = l.plant
LEFT JOIN {poc}.v_material_plant mp ON mp.plant = l.plant AND mp.material = l.material
LEFT JOIN (SELECT DISTINCT id FROM {poc}.teamcenter_eol_parts) e ON e.id = l.material
WHERE l.main_category = 'Risk' AND l.plant IN ('8200','2900') AND l.excess_value_18_months_demand >= 10000
```
   (`{month_year_expr}` is `fx_month_year_expr("s.month_year_last_consumption")`; `DATE'2026-04-30'` is `le_snapshot_date`.)
6. `fx_main()`: validation, `fx_write_overwrite(query, targets["table"])`, then `fx_check_unique(table, ["plant","material"])`, `fx_check_no_nulls(table, ["plant","material","excess_value_eur"])`, log `rows in = SELECT COUNT(*) from the filtered LE slice`, `rows out = returned count`; raise when they differ.

Constants: `scope_plants = ("8200","2900")`, `min_excess_eur = 10000`, `le_snapshot_date = "2026-04-30"` (parameter cell).

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No supply-and-demand row | part without a row (120 parts) | `has_sd_row = false`, `last_consumption_month` NULL, `standard_price_eur` NULL; the part is kept |
| No material-master row | 18 parts | `has_material_plant_row = false`, price columns NULL; the part is kept |
| Duplicate key in supply and demand | any | validation raises before any write |
| Month number out of range | `13.2025` | `last_consumption_month` NULL |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/integration/test_f02_scope_part.py` · fixtures: `dev_sql`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F02-1 | Given NB-01 ran, when counting T-01, then the population matches (proves PRD A.2) | `test_f02_ac1_population` | `SELECT plant, COUNT(*) n, ROUND(SUM(excess_value_eur)) ev FROM scope_part GROUP BY plant` | 8200: 729; 2900: 234; total excess `43456747` |
| AC-F02-2 | Given T-01, when selecting the golden example 1 row, then its facts match | `test_f02_ac2_golden_example_1` | `plant='8200' AND material='1240-730-01'` | `ROUND(excess_value_eur)=337325`, `stock_qty=3`, `is_assembly=true`, `bu_route='REWORK'`, `last_consumption_month=DATE'2025-03-01'`, `is_eol=false`, `standard_price_local=167921.010`, `currency='SGD'`, `procurement_type='F'` |
| AC-F02-3 | Given T-01, when checking quality, then the grain is unique and keys have no nulls | `test_f02_ac3_quality` | `COUNT(*) = COUNT(DISTINCT plant, material)` | 963 = 963; null keys 0 |
| AC-F02-4 | Given T-01, when counting flags, then the known data gaps show | `test_f02_ac4_gaps` | counts of `is_assembly`, `has_sd_row = false`, `has_material_plant_row = false`, `last_consumption_month IS NOT NULL` | 183; 120; 18; 626 |

Integration / evaluation checks (human, dev): `SELECT bu_route, COUNT(*) FROM sandbox_others.eo_disposition_silver.scope_part GROUP BY bu_route`; expected rows add up to 963 and the NULL group holds the "not decided" labels (Pending Review 242, Low Dollar Inventory Review Required 105, BOM Update 3, Dekit 3 = 353).

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** any rule R1 to R4, any use of `bu_route` as a filter, reading MB51 or `v_bom`, creating helper tables.

**How a human tests it:** 1) Run NB-01 in dev. 2) Run `SELECT * FROM sandbox_others.eo_disposition_silver.scope_part WHERE material = '1240-730-01'`. 3) Run `pytest -m integration tests/integration/test_f02_scope_part.py`.

---

### v1/F-03 — Build the rework evidence (T-02, T-03)

| Field | Value |
|---|---|
| Module / layer | `pipelines` — notebook NB-02 (TSD §4) |
| Type | pipeline |
| Size | M |
| Depends on / related to | v1/F-01, v1/F-02 (depends on) |
| PRD refs | PRD-001 A.3 R1 (steps 1 to 4), A.4, A.6, A.9 |
| TSD refs | §5.2 SRC-02 to SRC-05, T-01 to T-03; D-05, D-08, D-23 |
| Standards applied | BR-13, BR-14, BR-15, skill:data_engineering §2, §5, §7, `references/notebook-style.md` §1 to §5, `references/spark-and-python.md` §3, §5 (engine: Spark SQL; plain Python only in `fx_significant_flags` on lists of at most 51 numbers, used by NB-05 tests) |

#### 1. Context

Rule R1 needs the direct components of each assembly, the one that dominates the price, and the other parts that use it. This is the only feature that reads the huge BOM view, and it reads it only for the part list from T-01 (library BR-13, BR-14).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-01 | v1 | depends on | tables `eo_disposition_silver.bom_component`, `eo_disposition_silver.where_used_target` (DDL in F-01 §6) | To do |
| v1/F-02 | v1 | depends on | table `eo_disposition_silver.scope_part` columns `plant`, `material`, `is_assembly`, `stock_qty`, `standard_price_local` | To do |

**Rules carried over from those features:** `INSERT OVERWRITE` of full tables; function names `fx_check_not_empty`, `fx_check_unique`, `fx_check_no_nulls`, `fx_write_overwrite` have the same signatures as in v1/F-02 §5 and are re-declared in this notebook (functions are never copied between notebooks by import; the notebook declares its own `fx_` helpers).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/pipelines/nb_02_build_rework_evidence.py` | NB-02 |
| create | `EO-DISPOSITION-POC/tests/integration/test_f03_rework_evidence.py` | data assertions |
| create | `EO-DISPOSITION-POC/tests/unit/pipelines/test_f03_bom_filters.py` | static check of the BOM filter rule |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-01 | `plant`, `material`, `is_assembly`, `stock_qty`, `standard_price_local` | — | — |
| SRC-04 `v_bom` | `top_level_id`, `parent_id`, `child_id`, `level`, `child_quantity`, `etl_loaddate` | — | — |
| SRC-03 `v_material_plant` | `plant`, `material`, `standard_price`, `material_desc` | — | — |
| SRC-02 `supply_demand_202605` | `plant`, `material`, `material_description`, `quantity_required_demand` | — | — |
| SRC-05 `rework_old_new_part` | `old_pn`, `new_pn`, `plant` (BIGINT) | — | — |
| T-02 | — | all 12 columns | `INSERT OVERWRITE` (about 7,700 rows) |
| T-03 | — | all 16 columns | `INSERT OVERWRITE` |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| T-01 s (assemblies) | `v_bom` b (level 1) | INNER | `b.top_level_id = s.material` | `b.level = 1`; `s.is_assembly`; BOM rows de-duplicated on (`top_level_id`, `child_id`) with `MAX(child_quantity)` | one row per part and direct component |
| components | `v_material_plant` pp (part) | LEFT | `pp.plant = s.plant AND pp.material = s.material AND pp.standard_price > 0` | none | part price, one row |
| components | `v_material_plant` cp (component) | LEFT | `cp.plant = s.plant AND cp.material = component_id AND cp.standard_price > 0` | none | component price or NULL |
| T-02 significant components | `v_bom` w (where-used) | INNER | `w.child_id = sig.component_id` | `w.level = 1`; `w.top_level_id <> sig.material`; de-duplicated on (`top_level_id`, `child_id`) | one row per target |
| targets | `supply_demand_202605` d | LEFT | `d.material = target_id AND CAST(d.plant AS STRING) = sig.plant` | none | target demand or NULL |
| targets | `v_material_plant` tp | LEFT | `tp.plant = sig.plant AND tp.material = target_id` | none | target price |
| targets | `rework_old_new_part` r | LEFT | `r.old_pn = sig.material AND r.new_pn = target_id AND CAST(r.plant AS STRING) = sig.plant` | none | reviewed-before flag |

#### 5. Interfaces

**Functions added by this feature:**

```python
def fx_significant_flags(shares: list[float | None], min_share: float = 0.40, min_ratio: float = 1.4) -> list[bool]:
    """For the price shares of one part's components (None = no price) return one flag per input position: True only for the largest share when it is >= min_share and >= min_ratio * the second largest share (0 when there is no second). Ties for the largest give all False."""

def fx_write_overwrite(df_sql: str, table: str) -> int:
    """INSERT OVERWRITE the table with the query result; return the row count written."""

def fx_check_bom_filter(statement: str) -> None:
    """Raise ValueError when a statement that reads v_bom has no filter on top_level_id or child_id."""
```

`fx_significant_flags` is the Python statement of the rule; the SQL in step 4 implements the same rule with window functions and NB-05 (v1/F-06) tests both on the same cases.

| Input | Output |
|---|---|
| `[0.473, 0.323, 0.047, 0.039]` | `[True, False, False, False]` (0.473 >= 0.40 and 0.473 >= 1.4 x 0.323 = 0.452) |
| `[0.45, 0.40, 0.05]` | `[False, False, False]` (0.45 < 1.4 x 0.40) |
| `[0.38, 0.02]` | `[False, False]` (below 0.40) |
| `[None, 0.60]` | `[False, True]` (a missing price is not a share) |

#### 6. Implementation steps

1. Parameters: common values, plus `significant_min_share = 0.40`, `significant_min_ratio = 1.4`, `sensitivity = [(0.35, 1.3), (0.45, 1.5)]`, `t02 = f"{silver}.bom_component"`, `t03 = f"{silver}.where_used_target"`.
2. Functions: `fx_check_not_empty`, `fx_check_unique`, `fx_write_overwrite`, `fx_check_bom_filter`, `fx_significant_flags`.
3. Validation cell: T-01 not empty; `SELECT COUNT(*) FROM T-01 WHERE is_assembly` > 0; `fx_check_bom_filter` on both BOM statements below (the check searches for `top_level_id IN` or `child_id IN`).
4. Business logic, T-02 (statement 1). Library BR-14: filter on `top_level_id` with the part list, never a scan.

```sql
WITH parts AS (SELECT plant, material, standard_price_local AS part_price FROM {silver}.scope_part WHERE is_assembly),
comp AS (
  SELECT top_level_id AS material, child_id AS component_id, MAX(child_quantity) AS component_qty, MAX(etl_loaddate) AS bom_load
  FROM {poc}.v_bom
  WHERE level = 1 AND top_level_id IN (SELECT material FROM parts)
  GROUP BY top_level_id, child_id),
priced AS (
  SELECT p.plant, c.material, c.component_id, c.component_qty, c.bom_load, p.part_price,
    CASE WHEN cp.standard_price > 0 THEN cp.standard_price END AS component_price_local
  FROM parts p JOIN comp c ON c.material = p.material
  LEFT JOIN {poc}.v_material_plant cp ON cp.plant = p.plant AND cp.material = c.component_id),
shares AS (
  SELECT *, CASE WHEN component_price_local IS NOT NULL THEN component_qty * component_price_local END AS component_value_local,
    CASE WHEN component_price_local IS NOT NULL AND part_price > 0 THEN component_qty * component_price_local / part_price END AS price_share
  FROM priced),
ranked AS (
  SELECT *, CASE WHEN price_share IS NOT NULL THEN ROW_NUMBER() OVER (PARTITION BY plant, material ORDER BY price_share DESC, component_id) END AS share_rank,
    LEAD(price_share) OVER (PARTITION BY plant, material ORDER BY price_share DESC NULLS LAST, component_id) AS next_share
  FROM shares)
SELECT plant, material, component_id, component_qty, component_price_local, component_value_local, price_share,
  (component_price_local IS NOT NULL) AS has_price, share_rank,
  COALESCE(share_rank = 1 AND price_share >= {significant_min_share} AND price_share >= {significant_min_ratio} * COALESCE(next_share, 0), FALSE) AS is_significant,
  current_date() AS ETL_LOADDATE, to_date(bom_load) AS SOURCE_SNAPSHOT_DATE
FROM ranked
```
   (`parts.part_price` NULL or 0 gives NULL shares and no significant component: the part gets no rework option and v1/F-05 writes the check detail "Standard price missing".) `ties` for the largest share: `ROW_NUMBER` breaks ties by `component_id`, and `next_share` equal to the largest share fails the ratio test, so ties give no significant component.
5. Business logic, T-03 (statement 2):

```sql
WITH sig AS (SELECT b.plant, b.material, b.component_id, b.component_price_local, s.stock_qty
             FROM {silver}.bom_component b JOIN {silver}.scope_part s ON s.plant = b.plant AND s.material = b.material
             WHERE b.is_significant),
wu AS (
  SELECT top_level_id AS target_id, child_id AS component_id, MAX(child_quantity) AS target_component_qty, MAX(etl_loaddate) AS bom_load
  FROM {poc}.v_bom
  WHERE level = 1 AND child_id IN (SELECT component_id FROM sig)
  GROUP BY top_level_id, child_id),
t AS (
  SELECT sig.plant, sig.material, sig.component_id, wu.target_id, wu.target_component_qty, wu.bom_load, sig.component_price_local, sig.stock_qty,
    COALESCE(d.material_description, tp.material_desc) AS target_desc,
    CASE WHEN tp.standard_price > 0 THEN tp.standard_price END AS target_price_local,
    COALESCE(d.quantity_required_demand, 0) AS target_demand_18m,
    (r.new_pn IS NOT NULL) AS reviewed_before
  FROM sig JOIN wu ON wu.component_id = sig.component_id AND wu.target_id <> sig.material
  LEFT JOIN {poc}.supply_demand_202605 d ON d.material = wu.target_id AND CAST(d.plant AS STRING) = sig.plant
  LEFT JOIN {poc}.v_material_plant tp ON tp.plant = sig.plant AND tp.material = wu.target_id
  LEFT JOIN (SELECT DISTINCT old_pn, new_pn, CAST(plant AS STRING) AS plant FROM {poc}.rework_old_new_part) r
         ON r.old_pn = sig.material AND r.new_pn = wu.target_id AND r.plant = sig.plant),
f AS (
  SELECT *, CASE WHEN target_price_local IS NOT NULL AND component_price_local IS NOT NULL
                 THEN target_component_qty * component_price_local / target_price_local END AS target_share,
    (target_demand_18m > 0) AS has_demand FROM t)
SELECT plant, material, component_id, target_id, target_desc, target_component_qty, target_price_local, target_share,
  target_demand_18m, has_demand,
  CAST(LEAST(target_demand_18m, stock_qty) AS DECIMAL(38,3)) AS covered_units,
  (target_demand_18m >= stock_qty) AS covers_stock_all, reviewed_before,
  CASE WHEN has_demand THEN ROW_NUMBER() OVER (PARTITION BY plant, material, has_demand ORDER BY reviewed_before DESC, target_share DESC NULLS LAST, target_id) END AS target_rank,
  current_date() AS ETL_LOADDATE, to_date(bom_load) AS SOURCE_SNAPSHOT_DATE
FROM f
```
   The component price comes from the risk part's plant (`sig.component_price_local`); the target's share is the component value inside the target divided by the target's own standard price (PRD A.3 R1 step 4).
6. `fx_main()`: validation; write T-02; write T-03; log row counts; `fx_check_unique(t02, ["plant","material","component_id"])`; `fx_check_unique(t03, ["plant","material","component_id","target_id"])`; log the sensitivity: for each pair in `sensitivity` and for the default, the number of parts with a significant component and with at least one target that has demand, computed with the SQL of step 4 re-evaluated with the pair's values on the T-02 shares (query on T-02: window over `price_share`); the default must print 40 parts with a significant component.
7. `tests/unit/pipelines/test_f03_bom_filters.py`: reads the text of `nb_02_build_rework_evidence.py` and asserts every occurrence of `v_bom` in a `FROM` clause is followed within 200 characters by `top_level_id IN` or `child_id IN`.

Constants: `significant_min_share = 0.40`, `significant_min_ratio = 1.4` (TSD D-05).

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Assembly without BOM rows | 21 of the 183 assemblies (162 have a BOM) | no T-02 rows for it; v1/F-05 shows Rework check 2 as FAIL |
| Part standard price missing or 0 | part without `v_material_plant` row | `price_share` NULL for all components, `is_significant` false |
| Component without price | component not in `v_material_plant` | `has_price = false`, `price_share` NULL, never significant |
| Two components with the same largest share | tie | no significant component |
| Target not in supply and demand | no row | `target_demand_18m = 0`, `has_demand = false` |
| Risk part is itself a user of its component | `top_level_id = material` | excluded by `wu.target_id <> sig.material` |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/integration/test_f03_rework_evidence.py` · fixtures: `dev_sql`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F03-1 | Given NB-02 ran, when reading golden example 1 in T-02 (proves PRD A.3 R1 step 2) | `test_f03_ac1_example_1_component` | `plant='8200' AND material='1240-730-01'` | 51 components; row `component_id='1213-418-01'`: `component_qty=1.000`, `component_price_local=79502.740`, `ROUND(price_share,3)=0.473`, `share_rank=1`, `is_significant=true`; row `1183-709-01`: `ROUND(price_share,3)=0.323`, `is_significant=false` |
| AC-F03-2 | Given T-02, when reading golden example 2 | `test_f03_ac2_example_2_component` | `plant='8200' AND material='1300-337-01'` | `1213-418-01`: `ROUND(price_share,3)=0.551`, `is_significant=true` |
| AC-F03-3 | Given T-03, when reading targets of example 1 (proves PRD A.4 case 1) | `test_f03_ac3_example_1_targets` | `plant='8200' AND material='1240-730-01'` | targets with `has_demand=true`: 9, including `1265-550-01` (`target_demand_18m=11.0`, `covers_stock_all=true`) and `1276-172-01` (`4.0`, `covers_stock_all=true`); `1272-083-01` exists with `has_demand=false`; all `reviewed_before=false` |
| AC-F03-4 | Given T-03, when reading targets of example 2 (proves PRD A.4 case 2) | `test_f03_ac4_example_2_targets` | `plant='8200' AND material='1300-337-01'` | `1210-288-01`, `1223-482-01`, `1281-196-01`, `1265-550-01`, `1316-789-01` all `reviewed_before=true` and `has_demand=true`, `target_rank` 1 to 5 |
| AC-F03-5 | Given T-02 and T-03, when checking quality, then grain is unique, not empty, and the default rule gives 40 parts | `test_f03_ac5_quality` | `COUNT(DISTINCT plant, material) WHERE is_significant` | 40; both tables > 0 rows; `COUNT(*) = COUNT(DISTINCT plant, material, component_id)` on T-02 |

Unit test: `test_f03_bom_filters` passes (every `v_bom` read has a filter). Integration / evaluation checks (human, dev): run NB-02; the log prints the sensitivity table; paste it in the pull request (TSD D-05).

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** BOM levels 2 and deeper; reading any BOM file or CS12 / CS15 export; scanning or counting `v_bom` without a filter; recommending anything; tuning the thresholds.

**How a human tests it:** 1) Run NB-02 (expected: a few minutes). 2) Query `SELECT * FROM sandbox_others.eo_disposition_silver.where_used_target WHERE material = '1240-730-01' ORDER BY target_rank`. 3) Run `pytest -m integration tests/integration/test_f03_rework_evidence.py`.

---

### v1/F-04 — Build the CM price match (T-04)

| Field | Value |
|---|---|
| Module / layer | `pipelines` — notebook NB-03 (TSD §4) |
| Type | pipeline |
| Size | S |
| Depends on / related to | v1/F-01, v1/F-02 (depends on) |
| PRD refs | PRD-001 A.3 R2, A.8 Sell back |
| TSD refs | §5.2 SRC-06, T-04; D-06, D-10 |
| Standards applied | BR-09 (price is confidential, labelled in the column comment), skill:data_engineering §3, §6, §7, `references/notebook-style.md` §1 to §3 |

#### 1. Context

Rule R2 asks whether a part is on the CM price list. The price is stored as text with thousands separators, so this notebook turns it into a number and ranks the rows per part.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-01 | v1 | depends on | table `eo_disposition_silver.cm_price_match` | To do |
| v1/F-02 | v1 | depends on | table `eo_disposition_silver.scope_part` column `material` | To do |

**Rules carried over from those features:** `INSERT OVERWRITE` of the full table; audit columns last.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/pipelines/nb_03_build_cm_price.py` | NB-03 |
| create | `EO-DISPOSITION-POC/tests/integration/test_f04_cm_price.py` | data assertions |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| SRC-06 `cm_price_list_2025` | `asm_part_no`, `mfr`, `unit_price_2025`, `lead_time` | — | — |
| T-01 | `material` | — | — |
| T-04 | — | all 9 columns | `INSERT OVERWRITE` (31 parts) |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| `cm_price_list_2025` c | distinct `scope_part.material` s | INNER | `c.asm_part_no = s.material` | none | the CM rows of parts in scope |

#### 5. Interfaces

```python
def fx_check_not_empty(table: str) -> None:
    """Raise ValueError('<table> is empty') when the table has no rows."""

def fx_write_overwrite(df_sql: str, table: str) -> int:
    """INSERT OVERWRITE the table with the query result; return the row count written."""
```

| Input | Output |
|---|---|
| price text `23,321.5011` | `unit_price = 23321.501100` |
| price text `` (empty) or `n/a` | `unit_price = NULL` |

#### 6. Implementation steps

1. Parameters: common values plus `t04 = f"{silver}.cm_price_match"`, `cm_date = "2025-11-04"`.
2. Functions: `fx_check_not_empty`, `fx_write_overwrite`.
3. Validation: `fx_check_not_empty` for `cm_price_list_2025` and T-01.
4. Query:

```sql
WITH m AS (
  SELECT c.asm_part_no AS material, c.mfr AS cm_name, c.unit_price_2025 AS unit_price_raw, c.lead_time AS lead_time_days,
    try_cast(regexp_replace(trim(c.unit_price_2025), ',', '') AS DECIMAL(38,6)) AS unit_price
  FROM {poc}.cm_price_list_2025 c
  WHERE c.asm_part_no IN (SELECT material FROM {silver}.scope_part))
SELECT material,
  CAST(ROW_NUMBER() OVER (PARTITION BY material ORDER BY unit_price ASC NULLS LAST, cm_name ASC NULLS LAST) AS INT) AS cm_row_no,
  cm_name, unit_price, unit_price_raw, lead_time_days,
  (unit_price IS NOT NULL AND ROW_NUMBER() OVER (PARTITION BY material ORDER BY unit_price ASC NULLS LAST, cm_name ASC NULLS LAST) = 1) AS is_lowest_price,
  current_date() AS ETL_LOADDATE, DATE'2025-11-04' AS SOURCE_SNAPSHOT_DATE
FROM m
```
5. `fx_main()`: validation, `fx_write_overwrite`, then assert `COUNT(*) = COUNT(DISTINCT material, cm_row_no)`; log rows in and out.

Constants: `cm_date = "2025-11-04"`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Price text not a number | `n/a` | `unit_price` NULL, the row is kept (the part is still "on the list") |
| Part with two rows | two prices | `cm_row_no` 1 = lowest price; none of the 31 in-scope parts has two rows today |
| Part not on the list | any | no row |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/integration/test_f04_cm_price.py` · fixtures: `dev_sql`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F04-1 | Given NB-03 ran, when counting parts, then 31 parts of T-01 are on the list | `test_f04_ac1_part_count` | `COUNT(DISTINCT material)` | 31 |
| AC-F04-2 | Given T-04, when reading the golden CM row | `test_f04_ac2_price_parse` | `material='1193-264-01'` | `cm_row_no=1`, `unit_price=23321.501100`, `unit_price_raw='23,321.5011'`, `cm_name IS NULL`, `lead_time_days=11`, `is_lowest_price=true` |
| AC-F04-3 | Given T-04, when checking quality, then the grain is unique and `material` has no nulls | `test_f04_ac3_quality` | `COUNT(*) = COUNT(DISTINCT material, cm_row_no)` | true; null materials 0 |
| AC-F04-4 | Given T-04, when reading `1239-158-01` (BU label Sell to CM) | `test_f04_ac4_not_on_list` | `material='1239-158-01'` | 0 rows (the BU label is not an input) |

Integration / evaluation checks (human, dev): `SELECT COUNT(*) FROM sandbox_others.eo_disposition_silver.cm_price_match WHERE unit_price IS NULL`; expected 0.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** currency conversion (the list has no currency, TSD D-10); hiding prices (done by the API in v2); matching on CM name.

**How a human tests it:** 1) Run NB-03 in dev. 2) Run `SELECT * FROM sandbox_others.eo_disposition_silver.cm_price_match WHERE material = '1193-264-01'`. 3) Run `pytest -m integration tests/integration/test_f04_cm_price.py`.

---

### v1/F-05 — Build the recommendation, checks and source dates (T-05, T-06, T-10)

| Field | Value |
|---|---|
| Module / layer | `pipelines` — notebook NB-04 (TSD §4) |
| Type | pipeline |
| Size | M |
| Depends on / related to | v1/F-02, v1/F-03, v1/F-04 (depends on) |
| PRD refs | PRD-001 A.3 (R1 to R4, "Also"), A.4, A.6 (source dates), A.7, A.8 (route outcomes) |
| TSD refs | §5.2 T-01 to T-06, T-10; D-09, D-11, D-12, D-15, D-21 |
| Standards applied | BR-09, BR-11, BR-12, skill:data_engineering §3, §6, §7, `references/notebook-style.md` §1 to §7, `references/delivery-specs.md` §4 |

#### 1. Context

This notebook applies the four rules in order, writes the recommendation with its reason, the possibility and money outcome of every route, and the checks that the part review screen lists per route. The BU label is only compared at the end.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-02 | v1 | depends on | `scope_part` columns `plant`, `material`, `material_desc`, `is_assembly`, `stock_qty`, `excess_value_eur`, `bu_route`, `has_sd_row`, `has_material_plant_row`, `last_consumption_month`, `consumption_12m`, `is_eol`, `standard_price_local`, `SOURCE_SNAPSHOT_DATE`; function `fx_check_unique`, `fx_check_not_empty`, `fx_write_overwrite` (same signatures, re-declared) | To do |
| v1/F-03 | v1 | depends on | `bom_component` columns `plant`, `material`, `component_id`, `price_share`, `is_significant`, `has_price`, `SOURCE_SNAPSHOT_DATE`; `where_used_target` columns `plant`, `material`, `target_id`, `has_demand`, `target_demand_18m`, `reviewed_before` | To do |
| v1/F-04 | v1 | depends on | `cm_price_match` columns `material`, `cm_row_no`, `cm_name`, `unit_price`, `is_lowest_price`, `SOURCE_SNAPSHOT_DATE` | To do |
| v1/F-01 | v1 | depends on | tables `fact_recommendation`, `fact_route_check`, `dim_source_date` (DDL in F-01 §6) | To do |

**Rules carried over from those features:** route codes are exactly `KEEP_FUTURE_DEMAND`, `REWORK`, `SELL_BACK_CM`, `SCRAP`; BU route codes are `KEEP_FUTURE_DEMAND`, `REWORK`, `SELL_BACK`, `SCRAP` (v1/F-02); `INSERT OVERWRITE` of full tables.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/pipelines/nb_04_build_recommendation.py` | NB-04 |
| create | `EO-DISPOSITION-POC/tests/integration/test_f05_recommendation.py` | data assertions |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-01 | columns listed in §2 plus `demand_18m_plant`, `currency` | — | — |
| T-02 | `plant`, `material`, `component_id`, `price_share`, `is_significant`, `has_price`, `SOURCE_SNAPSHOT_DATE` | — | — |
| T-03 | `plant`, `material`, `has_demand`, `target_demand_18m`, `reviewed_before` | — | — |
| T-04 | `material`, `cm_row_no`, `cm_name`, `unit_price`, `is_lowest_price`, `SOURCE_SNAPSHOT_DATE` | — | — |
| SRC-04 date | none (taken from T-02 `SOURCE_SNAPSHOT_DATE`) | — | — |
| T-05 | — | all 21 columns | `INSERT OVERWRITE` (963 rows) |
| T-06 | — | all 8 columns | `INSERT OVERWRITE` (7,704 rows) |
| T-10 | — | all 5 columns | `INSERT OVERWRITE` (9 rows) |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| T-01 s | T-02 aggregated per part `c` | LEFT | `c.plant = s.plant AND c.material = s.material` | aggregate: `COUNT(*) AS n_components`, `MAX(CASE WHEN is_significant THEN component_id END) AS sig_id`, `MAX(CASE WHEN is_significant THEN price_share END) AS sig_share` | one row per part |
| T-01 s | T-03 aggregated per part `t` | LEFT | `t.plant = s.plant AND t.material = s.material` | aggregate: `SUM(CASE WHEN has_demand THEN 1 ELSE 0 END) AS n_targets`, `SUM(CASE WHEN has_demand THEN target_demand_18m ELSE 0 END) AS target_demand`, `SUM(CASE WHEN has_demand AND reviewed_before THEN 1 ELSE 0 END) AS n_reviewed` | one row per part |
| T-01 s | T-04 `m` | LEFT | `m.material = s.material AND m.is_lowest_price` | none | at most one row per part |

#### 5. Interfaces

**Functions added by this feature:**

```python
def fx_route_for(rework: bool, sell_back: bool, keep: bool) -> tuple[str, str]:
    """Apply the rules in order and return (route_code, rule_id): REWORK/R1, SELL_BACK_CM/R2, KEEP_FUTURE_DEMAND/R3, else SCRAP/R4."""

def fx_keep_met(last_month: date | None, is_eol: bool, data_date: date = date(2026, 5, 1)) -> bool:
    """True when last_month is on or after add 24 months back from data_date and not after data_date, and the part is not end-of-life."""

def fx_bu_agrees(recommended_route: str, bu_route: str | None) -> bool | None:
    """None when bu_route is None. Otherwise compare families: SELL_BACK_CM matches SELL_BACK; other routes match their own code."""

def fx_write_overwrite(df_sql: str, table: str) -> int:
    """INSERT OVERWRITE the table with the query result; return the row count written."""
```

| Input | Output |
|---|---|
| `fx_route_for(True, True, True)` | `("REWORK", "R1")` |
| `fx_route_for(False, True, True)` | `("SELL_BACK_CM", "R2")` |
| `fx_route_for(False, False, True)` | `("KEEP_FUTURE_DEMAND", "R3")` |
| `fx_route_for(False, False, False)` | `("SCRAP", "R4")` |
| `fx_keep_met(date(2024, 5, 1), False)` | `True` |
| `fx_keep_met(date(2024, 4, 1), False)` | `False` |
| `fx_keep_met(date(2026, 4, 1), True)` | `False` (end-of-life) |
| `fx_keep_met(None, False)` | `False` |
| `fx_bu_agrees("SELL_BACK_CM", "SELL_BACK")` | `True` |
| `fx_bu_agrees("SCRAP", None)` | `None` |

(`fx_route_for`, `fx_keep_met`, `fx_bu_agrees` are the Python statement of the SQL `CASE` expressions in step 4; NB-05 tests both forms on the same cases.)

#### 6. Implementation steps

1. Parameters: common values, plus `keep_window_months = 24`, `t05`, `t06`, `t10` (silver and gold names as f-strings), `bom_note = "latest load of v_bom, from bom_component"`.
2. Functions: `fx_check_not_empty`, `fx_check_unique`, `fx_write_overwrite`, `fx_route_for`, `fx_keep_met`, `fx_bu_agrees`.
3. Validation cell: T-01, T-02, T-03, T-04 not empty; T-01 key unique.
4. Business logic. First a temporary view `facts` (`CREATE OR REPLACE TEMPORARY VIEW`) of one row per part:

```sql
CREATE OR REPLACE TEMPORARY VIEW facts AS
SELECT s.*, c.n_components, c.sig_id, c.sig_share, COALESCE(t.n_targets, 0) AS n_targets,
  COALESCE(t.target_demand, 0) AS target_demand, COALESCE(t.n_reviewed, 0) AS n_reviewed,
  m.unit_price, m.cm_name, (m.material IS NOT NULL) AS on_cm_list,
  (s.is_assembly AND COALESCE(c.n_components, 0) > 0 AND s.standard_price_local > 0 AND c.sig_id IS NOT NULL AND COALESCE(t.n_targets, 0) > 0) AS r1,
  (s.last_consumption_month IS NOT NULL
     AND s.last_consumption_month >= add_months(DATE'2026-05-01', -24) AND s.last_consumption_month <= DATE'2026-05-01'
     AND NOT s.is_eol) AS r3
FROM {silver}.scope_part s
LEFT JOIN (SELECT plant, material, COUNT(*) AS n_components,
             MAX(CASE WHEN is_significant THEN component_id END) AS sig_id,
             MAX(CASE WHEN is_significant THEN price_share END) AS sig_share
           FROM {silver}.bom_component GROUP BY plant, material) c ON c.plant = s.plant AND c.material = s.material
LEFT JOIN (SELECT plant, material, SUM(CASE WHEN has_demand THEN 1 ELSE 0 END) AS n_targets,
             SUM(CASE WHEN has_demand THEN target_demand_18m ELSE 0 END) AS target_demand,
             SUM(CASE WHEN has_demand AND reviewed_before THEN 1 ELSE 0 END) AS n_reviewed
           FROM {silver}.where_used_target GROUP BY plant, material) t ON t.plant = s.plant AND t.material = s.material
LEFT JOIN {silver}.cm_price_match m ON m.material = s.material AND m.is_lowest_price
```
   Then T-05 from `facts` (columns in the DDL order). Route: `CASE WHEN r1 THEN 'REWORK' WHEN on_cm_list THEN 'SELL_BACK_CM' WHEN r3 THEN 'KEEP_FUTURE_DEMAND' ELSE 'SCRAP' END`; `rule_id` `R1`/`R2`/`R3`/`R4` in the same order. `rework_possible = r1`; `sell_back_possible = on_cm_list`; `keep_possible = r3`; `scrap_possible = TRUE`; `significant_component_id = sig_id`; `significant_share = sig_share`; `target_count = n_targets`;
   `rework_value_kept_eur = CASE WHEN r1 THEN ROUND(excess_value_eur * LEAST(1, target_demand / stock_qty), 2) END`;
   `sell_back_unit_price = unit_price`; `sell_back_recovery = CASE WHEN unit_price IS NOT NULL THEN ROUND(unit_price * stock_qty, 2) END`;
   `keep_value_eur = excess_value_eur`; `scrap_writeoff_eur = excess_value_eur`;
   `months_of_cover = CASE WHEN consumption_12m > 0 THEN stock_qty / (consumption_12m / 12) END`;
   `bu_agrees = CASE WHEN bu_route IS NULL THEN NULL WHEN recommended_route = 'SELL_BACK_CM' THEN bu_route = 'SELL_BACK' ELSE bu_route = recommended_route END`;
   `ETL_LOADDATE = current_date()`; `SOURCE_SNAPSHOT_DATE = DATE'2026-04-30'`.
   **Reason text** (`reason`), by `rule_id` (month format `MMM yyyy` from `date_format`):
   - R1: `concat('Rework: component ', sig_id, ' is ', CAST(ROUND(sig_share * 100) AS INT), '% of the part''s standard price; used in ', n_targets, ' other parts that have demand', CASE WHEN n_reviewed > 0 THEN concat(' (', n_reviewed, ' reviewed before by engineers)') ELSE '' END, '.')`
   - R2: `'Sell back to CM: the part is on the CM price list; the ME or buyer still confirms with the CM.'` (no price, TSD D-06)
   - R3: `concat('Keep for future demand: last consumed in ', date_format(last_consumption_month, 'MMM yyyy'), ' at plant ', plant, ', within the last 24 months, and the part is not end-of-life in Teamcenter.')`
   - R4: `concat('Scrap: no rework target with demand, not on the CM price list, and ', CASE WHEN NOT has_sd_row THEN 'no supply-and-demand row exists for this part' WHEN last_consumption_month IS NULL THEN 'no consumption date is known' WHEN is_eol THEN 'the part is end-of-life in Teamcenter' ELSE concat('the last consumption was in ', date_format(last_consumption_month, 'MMM yyyy'), ', older than 24 months') END, '.')`
5. T-06: `UNION ALL` of the following, 8 rows per part, `ETL_LOADDATE = current_date()`. `result` values `PASS`, `FAIL`, `NOT_REACHED`; a check is NOT_REACHED when an earlier check of the same route failed.
   - `REWORK` 1 `Description contains ASSY or INSTL`: PASS when `is_assembly`, else FAIL; detail `concat('Description: ', material_desc)`.
   - `REWORK` 2 `Direct components and the part's standard price are known`: PASS when `n_components > 0 AND standard_price_local > 0`; FAIL otherwise with detail `CASE WHEN NOT has_material_plant_row THEN 'Standard price missing: no material master row for this plant' WHEN COALESCE(n_components,0) = 0 THEN 'No BOM components found at level 1' ELSE 'Standard price missing' END`; PASS detail `concat(n_components, ' direct components (BOM level 1)')`; NOT_REACHED when check 1 failed.
   - `REWORK` 3 `One component clearly dominates the part's price (at least 40% and 1.4 times the next)`: PASS when `sig_id IS NOT NULL` with detail `concat('Component ', sig_id, ' is ', CAST(ROUND(sig_share*100) AS INT), '% of the part''s standard price')`; FAIL with detail `'No component stands out'`; NOT_REACHED when check 1 or 2 failed.
   - `REWORK` 4 `Another part uses that component and has demand`: PASS when `n_targets > 0` with detail `concat(n_targets, ' other parts use it and have demand')`; FAIL with detail `'No other part that uses it has demand in the next 18 months'`; NOT_REACHED when an earlier check failed.
   - `SELL_BACK_CM` 1 `The part is on the CM price list`: PASS when `on_cm_list` (detail `concat('Listed with ', COALESCE(cm_name, 'no CM name in the list'))`), else FAIL (detail `'Not on the price list'`).
   - `KEEP_FUTURE_DEMAND` 1 `Consumed in the 24 months before 2026-05-01 (May 2024 to April 2026) at this plant`: PASS when `last_consumption_month` is in the window (detail `concat('Last consumption ', date_format(last_consumption_month,'MMM yyyy'))`), else FAIL with detail `CASE WHEN NOT has_sd_row THEN 'No supply-and-demand row for this part' WHEN last_consumption_month IS NULL THEN 'No consumption date known' ELSE concat('Last consumption ', date_format(last_consumption_month,'MMM yyyy'), ', before May 2024') END`.
   - `KEEP_FUTURE_DEMAND` 2 `Not end-of-life in Teamcenter`: PASS when `NOT is_eol` (detail `'Not on the Teamcenter end-of-life list'`), FAIL when `is_eol` (detail `'End-of-life in Teamcenter'`); NOT_REACHED when check 1 failed.
   - `SCRAP` 1 `No other route applies`: PASS when the recommended route is `SCRAP` (detail `'No higher route applies; scrap is the last resort'`); FAIL otherwise with detail `concat('Route ', recommended_route, ' applies first')`.
6. T-10 (9 rows; dates are literals from the table comments, except BOM and material master): `LE report` (`le_202604`, 2026-04-30, `month-end of the April 2026 report; the day is assumed`), `Supply and demand` (`supply_demand_202605`, 2026-05-01, `snapshot date in the table comment`), `Material master per plant` (`v_material_plant`, `SELECT to_date(MAX(batchrun_date)) FROM {poc}.v_material_plant`, `latest load of the view`), `BOM` (`v_bom`, `SELECT MAX(SOURCE_SNAPSHOT_DATE) FROM {silver}.bom_component`, `load date of the extract`), `Rework list` (`rework_old_new_part`, `SELECT to_date(MAX(date_added)) FROM {poc}.rework_old_new_part`, `latest pair added`), `CM price list` (`cm_price_list_2025`, 2025-11-04, `date in the table comment`), `Teamcenter end-of-life` (`teamcenter_eol_parts`, 2026-05-25, `extract date in the table comment`), `Scrap history` (`scrap_history`, 2026-05-25, `extract date in the table comment`), `Goods movements (MB51)` (`consumption_mb51`, 2026-05-25, `extract date in the table comment`). If the `batchrun_date` is not a date string, `to_date` returns NULL and the validation step raises.
7. `fx_main()`: validation; create view `facts`; write T-05; write T-06; write T-10; assert `COUNT(*) = 963`-style checks are not hard-coded: assert T-05 rows = T-01 rows, T-06 rows = 8 x T-05 rows, `COUNT(*) = COUNT(DISTINCT plant, material)` on T-05, no NULL or empty `reason`; log route counts.

Constants: `keep_window_months = 24`, `data_date = DATE'2026-05-01'`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Part without supply-and-demand row | 120 parts | `r3` false; Keep check 1 FAIL with detail `No supply-and-demand row for this part`; reason of a Scrap part says so |
| Assembly without price | no material master row | Rework check 2 FAIL with `Standard price missing: no material master row for this plant`; checks 3 and 4 NOT_REACHED |
| Both R1 and R2 true | part is an assembly with targets and on the list | R1 wins; `sell_back_possible = true` still shown |
| Stock quantity 0 | not in scope today | `rework_value_kept_eur` division is guarded: validation raises when any `stock_qty <= 0` in T-01 |
| BU label not decided | `bu_route` NULL | `bu_agrees` NULL |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/integration/test_f05_recommendation.py` · fixtures: `dev_sql`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F05-1 | Given NB-04 ran, when counting, then every part has one recommendation with a reason (proves PRD A.7, EX-v1-1) | `test_f05_ac1_every_part` | `COUNT(*)`, `COUNT(DISTINCT plant, material)`, `COUNT(*) FILTER (WHERE reason IS NULL OR reason = '')`; T-06 `COUNT(*)` | 963; 963; 0; 7704 |
| AC-F05-2 | Given T-05, when reading golden example 1 | `test_f05_ac2_example_1` | `plant='8200' AND material='1240-730-01'` | `recommended_route='REWORK'`, `rule_id='R1'`, `significant_component_id='1213-418-01'`, `target_count=9`, `reason='Rework: component 1213-418-01 is 47% of the part''s standard price; used in 9 other parts that have demand.'`, `bu_agrees=true`, `rework_value_kept_eur` equals `excess_value_eur` of T-01 (the target demand of 104 units is above the stock of 3, so the fraction is 1) |
| AC-F05-3 | Given T-05, when reading golden example 2 | `test_f05_ac3_example_2` | `plant='8200' AND material='1300-337-01'` | `recommended_route='REWORK'`, `target_count=9`, `reason` ends `(5 reviewed before by engineers).`, `bu_agrees=true` |
| AC-F05-4 | Given T-05, when counting routes (EX-v1-3) | `test_f05_ac4_route_counts` | `GROUP BY recommended_route` | REWORK 16; SELL_BACK_CM 30; KEEP_FUTURE_DEMAND 369; SCRAP 548 |
| AC-F05-5 | Given T-05, when reading the CM part | `test_f05_ac5_sell_back_money` | `plant='8200' AND material='1193-264-01'` | `sell_back_possible=true`, `ROUND(sell_back_unit_price,4)=23321.5011`, `sell_back_recovery=373144.02`; the `reason` is `Sell back to CM: the part is on the CM price list; the ME or buyer still confirms with the CM.` or starts with `Rework:` and in both cases does not contain `23321` |
| AC-F05-6 | Given T-06, when reading checks of a Scrap part | `test_f05_ac6_checks` | `plant='8200' AND material='1089-829-06'` | route `REWORK`: check 1 PASS, check 2 PASS, check 3 FAIL with detail `No component stands out`, check 4 NOT_REACHED; route `KEEP_FUTURE_DEMAND`: check 1 FAIL with detail `Last consumption Jul 2023, before May 2024`, check 2 NOT_REACHED; route `SELL_BACK_CM` check 1 FAIL; route `SCRAP` check 1 PASS |
| AC-F05-7 | Given T-10, when counting | `test_f05_ac7_source_dates` | `SELECT source_name, source_date FROM dim_source_date` | 9 rows; `Supply and demand` = `2026-05-01`; `CM price list` = `2025-11-04`; no NULL `source_date` |

Integration / evaluation checks (human, dev): `SELECT recommended_route, COUNT(*), ROUND(SUM(k.excess_value_eur)) FROM sandbox_others.eo_disposition_gold.fact_recommendation r JOIN sandbox_others.eo_disposition_silver.scope_part k USING (plant, material) GROUP BY 1`; expected values EUR 1,877,786 / 1,371,405 / 15,832,114 / 24,375,442 for REWORK / SELL_BACK_CM / KEEP_FUTURE_DEMAND / SCRAP (prototype, rounded).

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** using the BU label as a rule input; Sell back to vendor; estimating a rework cost; putting a price in `reason` or `detail`; writing to any table other than T-05, T-06, T-10.

**How a human tests it:** 1) Run NB-04. 2) Open `SELECT * FROM sandbox_others.eo_disposition_gold.fact_route_check WHERE material = '1240-730-01' ORDER BY route, check_no`. 3) Run `pytest -m integration tests/integration/test_f05_recommendation.py`.

---

### v1/F-06 — Unit-test the rule functions (NB-05)

| Field | Value |
|---|---|
| Module / layer | `pipelines` — notebook NB-05 (TSD §4) |
| Type | test-only |
| Size | S |
| Depends on / related to | v1/F-02, v1/F-03, v1/F-05 (depends on) |
| PRD refs | PRD-001 A.3, A.7 |
| TSD refs | §12 |
| Standards applied | skill:data_engineering `references/notebook-style.md` §4, `references/delivery-specs.md` §4 |

#### 1. Context

The rule functions have a Python statement and an SQL statement. This notebook proves that both give the same answer on fixed cases, in its own notebook so that tests never run in production (skill `notebook-style.md` §4).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-02 | v1 | depends on | `fx_month_year_expr(col) -> str`, `fx_bu_route_expr(col) -> str` in `nb_01_build_scope_part.py` | To do |
| v1/F-03 | v1 | depends on | `fx_significant_flags(shares, min_share, min_ratio) -> list[bool]` in `nb_02_build_rework_evidence.py`; the T-02 window SQL | To do |
| v1/F-05 | v1 | depends on | `fx_route_for`, `fx_keep_met`, `fx_bu_agrees` in `nb_04_build_recommendation.py` | To do |

**Rules carried over from those features:** the notebook re-declares each function with the identical body (a test notebook never imports a production notebook); a comment in each copy names its source file; a unit test failing means the copy and the original differ or the logic is wrong.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/pipelines/nb_05_test_recommendation.py` | NB-05 |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| none | in-memory DataFrames and temporary views only | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

```python
def fx_assert_equal(name: str, actual, expected) -> None:
    """Raise AssertionError('<name>: expected <expected>, got <actual>') when they differ; log 'PASS <name>' otherwise."""

def fx_sql_value(expression_sql: str):
    """Run SELECT <expression_sql> with spark.sql and return the single value."""
```

#### 6. Implementation steps

1. Parameters: `cases_month = [(9.2025, "2025-09-01"), (6.201, "2010-06-01"), (1.2024, "2024-01-01"), (10.2025, "2025-10-01"), (13.2025, None), (None, None)]`.
2. Functions: the two above and the copies named in §2.
3. Validation cell: Spark session is available (`spark.sql("SELECT 1")` returns 1).
4. Business logic (tests, each through `fx_assert_equal`):
   - month parsing: for each case, `fx_sql_value(fx_month_year_expr("CAST(<value> AS DOUBLE)"))` equals the expected date as string (None for NULL).
   - BU label mapping: `Opportunity for Future Demand` → `KEEP_FUTURE_DEMAND`; `Rework` → `REWORK`; `Sell to CM` → `SELL_BACK`; `Sell to Vendor` → `SELL_BACK`; `Proposed to Scrap` → `SCRAP`; `Pending Review` → None; `Low Dollar Inventory Review Required` → None; ` rework ` (spaces, lower case) → `REWORK`.
   - significance: the four cases of `fx_significant_flags` in F-03 §5, plus a tie `[0.5, 0.5]` → `[False, False]`, and the SQL window rule on a temporary view built from the same lists (plant `P`, material `M`, shares as rows) gives the same flags.
   - route precedence: all 8 combinations of `(rework, sell_back, keep)` with `fx_route_for`; expected: any rework → `REWORK`; else any sell back → `SELL_BACK_CM`; else keep → `KEEP_FUTURE_DEMAND`; else `SCRAP`.
   - keep window: the four `fx_keep_met` cases of F-05 §5 plus `date(2026, 5, 1)` with `is_eol=False` → `True` and `date(2026, 6, 1)` → `False`.
   - agreement: `("REWORK","REWORK")` → True, `("REWORK","SCRAP")` → False, `("SELL_BACK_CM","SELL_BACK")` → True, `("KEEP_FUTURE_DEMAND", None)` → None.
5. `fx_main()`: run all blocks, then print `N tests passed`; raise on the first failure.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| A test fails | any | the notebook stops with the failing test name |
| Rerun | any | no state is written; same result |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/pipelines/nb_05_test_recommendation.py` (the notebook is the test) · fixtures: none

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F06-1 | Given the cases in step 4, when NB-05 runs in dev, then month parsing is right | `test_f06_ac1_month_parse` | `6.201` | `2010-06-01` |
| AC-F06-2 | Given the cases, when run, then significance matches in Python and SQL | `test_f06_ac2_significance` | `[0.473, 0.323, 0.047, 0.039]` | `[True, False, False, False]` in both |
| AC-F06-3 | Given the 8 combinations, when run, then precedence is R1, R2, R3, R4 | `test_f06_ac3_precedence` | `(False, True, True)` | `SELL_BACK_CM` |
| AC-F06-4 | Given the cases, when run, then the keep window is May 2024 to April 2026 | `test_f06_ac4_keep_window` | `date(2024, 4, 1)` | `False` |

Integration / evaluation checks (human, dev): run NB-05; expected last line `N tests passed` with N = 40 or more and no error.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** tests of data content (those are the integration tests of F-02 to F-05); any table write.

**How a human tests it:** 1) Run NB-05 in the dev workspace. 2) Read the last log line. 3) Break one constant in a copy of a function and run again; the notebook must fail with the test name.

---

### v1/F-07 — Define JOB-01 and run the golden check

| Field | Value |
|---|---|
| Module / layer | `pipelines` — job definition (TSD §4, §10) |
| Type | job |
| Size | S |
| Depends on / related to | v1/F-01 to v1/F-06 (depends on) |
| PRD refs | PRD-001 A.6 (daily preparation), A.7 |
| TSD refs | §2.2 JOB-01, §9, §10, §13; D-16 |
| Standards applied | BR-12, skill:data_engineering §9 (job: one task per layer, dependencies, retries, alerts, `project_id` tag, serverless), §10 |

#### 1. Context

The notebooks must run in order every day and report failures. This feature defines the job in the bundle and runs the golden check end to end, including the agreement report that the PRD asks for.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-01 | v1 | depends on | notebook `pipelines/nb_00_create_objects.py` | To do |
| v1/F-02 | v1 | depends on | `pipelines/nb_01_build_scope_part.py` | To do |
| v1/F-03 | v1 | depends on | `pipelines/nb_02_build_rework_evidence.py` | To do |
| v1/F-04 | v1 | depends on | `pipelines/nb_03_build_cm_price.py` | To do |
| v1/F-05 | v1 | depends on | `pipelines/nb_04_build_recommendation.py` | To do |
| v1/F-06 | v1 | depends on | `pipelines/nb_05_test_recommendation.py` | To do |

**Rules carried over from those features:** widget names are `catalog`, `schema_source`, `schema_silver`, `schema_gold`; NB-00 runs once and on change, it is not a task of the daily job.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/databricks.yml` | bundle with variables, job JOB-01, target `dev` |
| create | `EO-DISPOSITION-POC/tests/integration/test_f07_golden.py` | end-to-end checks |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-05, T-12 | `recommended_route`, `plant`, `parts_with_bu_label`, `parts_agree` | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

Bundle variables: `catalog` (default `sandbox_others`), `warehouse_id` (no default; the value is passed on the command line), `alert_email` (no default).

#### 6. Implementation steps

1. Create `databricks.yml` with `bundle.name: eo-disposition-poc`, `targets.dev` (`mode: development`, `default: true`) and resource job `eo_disposition_daily_prepare` with: tags `project_id: EO-DISPOSITION-POC`; `max_concurrent_runs: 1`; `timeout_seconds: 3600` on each task; `max_retries: 1`, `min_retry_interval_millis: 600000`; serverless compute; schedule `quartz_cron_expression: "0 0 6 * * ?"`, `timezone_id: "Asia/Singapore"`, `pause_status: PAUSED` (a human unpauses it after the first manual run); `email_notifications.on_failure: ["${var.alert_email}"]`.
2. Tasks and dependencies: `scope_part` (notebook `pipelines/nb_01_build_scope_part.py`) → `rework_evidence` (`nb_02_build_rework_evidence.py`, depends on `scope_part`) and `cm_price` (`nb_03_build_cm_price.py`, depends on `scope_part`) → `recommendation` (`nb_04_build_recommendation.py`, depends on both). Each task passes base parameters `catalog`, `schema_source: eo_disposition_poc`, `schema_silver: eo_disposition_silver`, `schema_gold: eo_disposition_gold`.
3. Create `tests/integration/test_f07_golden.py` with the tests in §8.
4. Human run: `databricks bundle validate -t dev`, `databricks bundle deploy -t dev`, run NB-00 once, then `databricks bundle run eo_disposition_daily_prepare -t dev` twice.

Constants: cron `0 0 6 * * ?`, time zone `Asia/Singapore`, task timeout 3,600 s, retry interval 600,000 ms.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| A task fails | any check raises | downstream tasks are skipped, email to `alert_email`, tables keep yesterday's rows |
| Second run on the same day | rerun | same row counts (idempotent) |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/integration/test_f07_golden.py` · fixtures: `dev_sql`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F07-1 | Given the job ran, when comparing row counts of T-01 and T-05 | `test_f07_ac1_complete` | `COUNT(*)` of each | 963 and 963 (proves PRD A.7: every part has a recommendation) |
| AC-F07-2 | Given the job ran, when reading both golden examples (proves PRD A.7: worked examples) | `test_f07_ac2_golden_examples` | `('8200','1240-730-01')`, `('8200','1300-337-01')` | both `recommended_route='REWORK'` |
| AC-F07-3 | Given the job ran twice, when comparing counts | `test_f07_ac3_idempotent` | counts of T-01 to T-06 taken after run 1 and run 2 (the test reads current counts and the PR records the first) | T-01 963; T-05 963; T-06 7704; run 2 equals run 1 |
| AC-F07-4 | Given T-12, when computing the agreement share (proves PRD A.7: agreement reported) | `test_f07_ac4_agreement_reported` | `SELECT SUM(parts_agree), SUM(parts_with_bu_label) FROM agg_bu_agreement` | `parts_with_bu_label = 610` (963 minus 353 not-decided labels) and `parts_agree` between 0 and 610; the value is printed |

Integration / evaluation checks (human, dev): `databricks bundle validate -t dev` exits 0; the job's run duration in the Jobs UI is under 15 minutes; paste the agreement share (`parts_agree / parts_with_bu_label`) and the route table of v1/F-05 §8 in the pull request.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** the app resource in the bundle (v2 / F-01); a `prod` target; unpausing the schedule; cost reports.

**How a human tests it:** 1) `databricks bundle validate -t dev`. 2) Run the job twice. 3) `pytest -m integration tests/integration/test_f07_golden.py` and paste the output in the pull request.

---

## 5. Change log

| Date | Change | Features | Source (PRD / CR) | Approved by |
|---|---|---|---|---|
| 2026-12-03 | Initial set | all | PRD-001 | |
