# Feature Set v1 — Risk Inventory Disposition Intelligence (EODISP-001) — Rules engine on real data

| Field | Value |
|---|---|
| Feature set | v1 — PoC: rules engine on real data |
| TSD version | TSD-EODISP-001 v1.0 |
| Source PRD(s) | PRD v3.2 §6 FR-001…FR-005, Addendum A.2–A.7, A.9 |
| Status | Draft |
| Approved by / date | |
| Depends on sets | — |
| Context library version | 2026.12.15-1 |

## 1. What this feature set delivers

**Goal:** v1 — PoC: every one of the 963 risk parts in scope has a rules-based recommendation (R1–R4), reasons, eight
route checks and the evidence behind every route in `sandbox_others.gold_eo`, built from the real PoC uploads and the
published SAP views; both A.4 worked examples give the expected result.

**Builds on (already exists before this set):** SRC-01…SRC-09 (read only).

**Adds:** bundle and PL-01 / JOB-01; T-01…T-14; integration tests.

| In scope | Out of scope (later set or never) |
|---|---|
| Pipeline `eo_disposition` (T-01…T-11), gold views T-12…T-14, JOB-01 with table-update trigger | App, APIs, screens (v2) |
| Rule constants D-03, dominance rule D-04, outcome values D-07 | Decisions, Lakebase (v2) |
| Integration tests incl. A.4 examples and BU agreement (A.7) | Assistant (v3); alerts, run log (v4) |

## 2. Set exit criteria

| ID | The set is done when… | Checked by |
|---|---|---|
| EX-v1-1 | `SELECT COUNT(*), COUNT(DISTINCT plant_part) FROM sandbox_others.gold_eo.fact_worklist` returns 963, 963 | test `test_f07_ac1_one_row_per_part` |
| EX-v1-2 | 8200 \| 1240-730-01 and 8200 \| 1300-337-01 are `REWORK` / `R1` with the A.4 targets | tests `test_f10_ac1_worked_example_1`, `test_f10_ac2_worked_example_2` |
| EX-v1-3 | Route counts REWORK 16, SELL_BACK_CM 30, KEEP_FUTURE_DEMAND 369, SCRAP 548; BU-labelled 610, agree 282 | test `test_f10_ac3_route_counts_and_bu_agreement` |
| EX-v1-4 | A user outside `oi-eo-procurement` reads `unit_price_2025` = NULL in T-12 | test `test_f09_ac2_price_masked` |

## 3. Build order

| # | Feature | Title | Module | Depends on / related to | Size | Status | PR |
|---|---|---|---|---|---|---|---|
| 1 | v1/F-01 | Create the bundle, schemas, pipeline and job | `bundle` | — | M | To do | |
| 2 | v1/F-02 | Build the scope of risk parts (T-01) | `pipeline_disposition` | v1/F-01 | S | To do | |
| 3 | v1/F-03 | Build direct components with price shares (T-02) | `pipeline_disposition` | v1/F-02 | M | To do | |
| 4 | v1/F-04 | Build part evidence and CM price matches (T-03, T-04) | `pipeline_disposition` | v1/F-02 | M | To do | |
| 5 | v1/F-05 | Build rework targets (T-05) | `pipeline_disposition` | v1/F-03 | M | To do | |
| 6 | v1/F-06 | Build route checks (T-06) | `pipeline_disposition` | v1/F-03, F-04, F-05 | M | To do | |
| 7 | v1/F-07 | Build recommendation and worklist (T-07, T-08) | `pipeline_disposition` | v1/F-06 | M | To do | |
| 8 | v1/F-08 | Build Keep / Scrap evidence and source dates (T-09…T-11) | `pipeline_disposition` | v1/F-03, F-04 | S | To do | |
| 9 | v1/F-09 | Create gold views with price masking (T-12…T-14) | `sql_objects` | v1/F-03, F-04, F-05 | S | To do | |
| 10 | v1/F-10 | Prove the worked examples and BU agreement | `pipeline_disposition` (tests only) | v1/F-07, F-09 | S | To do | |

Feature references are written `v{set}/F-{nn}`. Status: To do → In progress → In review → Human testing → Done
(Blocked, Dropped). Only a human sets Done.

---

## 4. Features

### v1/F-01 — Create the bundle, schemas, pipeline and job

| Field | Value |
|---|---|
| Module / layer | `bundle` — bundle (TSD §4, §11.1) |
| Type | job |
| Size | M |
| Depends on / related to | — |
| PRD refs | FR-001, A.5, A.6 |
| TSD refs | §3, §10, §2.2 PL-01, JOB-01, D-03, D-17 |
| Standards applied | BR-07 (table trigger), skill:gops_oi_architecture §2, §4 (tags), skill:data_engineering §2, §9, references/ops_cost_rules.md |

#### 1. Context
Every later feature deploys through this bundle. It declares the `poc` target, the schemas `silver_eo` and `gold_eo`,
the pipeline PL-01 with the rule constants of D-03, and JOB-01 that runs PL-01 and then the gold views SQL file.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| — | — | — | — | — |

**Rules carried over from those features:** None.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/databricks.yml` | bundle `gops-oi-eo`, variables, targets `poc` / `dev` / `prod`, includes `resources/*.yml` |
| create | `EODISP-001/resources/pipeline.yml` | pipeline `eo_disposition` (PL-01) |
| create | `EODISP-001/resources/jobs.yml` | job `eo_disposition` (JOB-01) |
| create | `EODISP-001/pipelines/eo_disposition/README.md` | one paragraph: file order and configuration keys |
| create | `EODISP-001/sql/gold/views.sql` | placeholder `SELECT 1;` (content in v1/F-09) |
| create | `EODISP-001/pyproject.toml` | ruff (line length 100), pytest markers `integration` |
| create | `EODISP-001/requirements.txt` | the Python pins of TSD §3 |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| — | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

Bundle variables: `catalog` (default `sandbox_others`), `sap_catalog` (`gops_oi_dev`), `source_schema`
(`eo_disposition_poc`), `warehouse_id` (no default; set in target `poc`), `owner_group` (`oi-eo-owners`).
Target `poc`: `default: true`, `mode: production`, `run_as: service_principal_name: sp-oi-eo-poc`, `oi_env` = `poc`.
Targets `dev` (`catalog: gops_oi_dev`) and `prod` (`catalog: gops_oi_prod`) are declared only.

Resources:
- `schemas`: `silver_eo` and `gold_eo` in `${var.catalog}`, comment "EODISP-001 risk inventory disposition".
- `pipelines.eo_disposition`: `name: eo_disposition`, `catalog: ${var.catalog}`, `schema: silver_eo`, `serverless: true`,
  `continuous: false`, `channel: CURRENT`, libraries = the eight files `pipelines/eo_disposition/01_scope_part.sql` …
  `08_evidence.sql` (globs `pipelines/eo_disposition/*.sql`), `configuration` exactly:

```yaml
eo.catalog: ${var.catalog}
eo.sap_catalog: ${var.sap_catalog}
eo.source_schema: ${var.source_schema}
eo.plants: "8200,2900"
eo.min_excess_eur: "10000"
eo.min_share: "0.40"
eo.min_ratio: "1.4"
eo.consumed_from: "2024-05-01"
eo.consumed_to: "2026-04-30"
eo.rules_version: "R2026.12-1"
```

- `jobs.eo_disposition`: task `refresh_pipeline` (`pipeline_task: pipeline_id: ${resources.pipelines.eo_disposition.id}`,
  `full_refresh: false`); task `gold_views` (depends on `refresh_pipeline`; `sql_task: file: path: ../sql/gold/views.sql,
  source: WORKSPACE`, `warehouse_id: ${var.warehouse_id}`, `parameters: catalog: ${var.catalog}`); `max_retries: 1`,
  `timeout_seconds: 3600`; `email_notifications.on_failure: [oi-eo-owners]`; `trigger.table_update` with
  `condition: ANY_UPDATED`, `min_time_between_triggers_seconds: 3600`, `table_names` = the seven tables
  `${var.catalog}.${var.source_schema}.le_202604`, `supply_demand_202605`, `rework_old_new_part`, `cm_price_list_2025`,
  `teamcenter_eol_parts`, `scrap_history`, `consumption_mb51`.
- Tags on bundle, pipeline and job: `oi_app: eo`, `oi_env: poc`, `oi_owner: operations-intelligence`, `project_id: EODISP-001`.

#### 6. Implementation steps

1. Write `databricks.yml` with `bundle.name: gops-oi-eo`, `include: [resources/*.yml]`, the variables and targets above.
2. Write `resources/pipeline.yml` and `resources/jobs.yml` exactly as §5.
3. Write `sql/gold/views.sql` containing `SELECT 1;` and the pipeline README.
4. `pyproject.toml`: `[tool.ruff] line-length = 100`; `[tool.pytest.ini_options] markers = ["integration: needs sandbox_others"]`, `testpaths = ["tests"]`.
5. `requirements.txt`: the Python packages of TSD §3, one per line, pinned with `==`.

Constants: as in §5 (pipeline configuration).

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Missing warehouse id | `warehouse_id` unset in `poc` | `databricks bundle validate -t poc` fails with "variable warehouse_id is not set" |
| Pipeline files not yet present | v1/F-01 alone | `bundle validate` passes; deploy of the pipeline is done after v1/F-02 |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/unit/bundle/test_f01_bundle.py` · fixtures: none

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F01-1 | Given `resources/pipeline.yml`, when parsed as YAML, then `configuration` has exactly the ten keys of §5 | `test_f01_ac1_pipeline_configuration` | file in repo | keys = {`eo.catalog`, `eo.sap_catalog`, `eo.source_schema`, `eo.plants`, `eo.min_excess_eur`, `eo.min_share`, `eo.min_ratio`, `eo.consumed_from`, `eo.consumed_to`, `eo.rules_version`}; `eo.min_share` = `"0.40"` |
| AC-F01-2 | Given `resources/jobs.yml`, when parsed, then the trigger lists 7 tables and task `gold_views` depends on `refresh_pipeline` | `test_f01_ac2_job_trigger_and_order` | file in repo | 7 table names; `depends_on[0].task_key` = `refresh_pipeline` |
| AC-F01-3 | Given every resource, when parsed, then the four tags are present | `test_f01_ac3_tags` | files in repo | `oi_app=eo`, `oi_env=poc`, `oi_owner=operations-intelligence`, `project_id=EODISP-001` |

The test reads the YAML files as text (no YAML library is in TSD §3) and checks each literal line above with a
regular expression.

Integration / evaluation checks (run by a human in dev): `databricks bundle validate -t poc` → exit code 0.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** the app, Lakebase and agent resources (v2, v3); a `configops_eo` schema (v3); CI pipeline (v2/F-10).

**How a human tests it:** run `databricks bundle validate -t poc` in `EODISP-001/`; check the job shows the table trigger in the UI after deploy.

---

### v1/F-02 — Build the scope of risk parts (T-01)

| Field | Value |
|---|---|
| Module / layer | `pipeline_disposition` — pipelines (TSD §4) |
| Type | pipeline |
| Size | S |
| Depends on / related to | v1/F-01 (depends on) |
| PRD refs | FR-001, FR-002, A.2 |
| TSD refs | §5.2 SRC-01, T-01; D-03, D-14 |
| Standards applied | BR-11 (BU label map), skill:data_engineering §2, §6, §7, references/delivery-specs.md §4 |

#### 1. Context
T-01 fixes the PoC population once: risk lines of the April 2026 LE report at plants 8200 and 2900 with excess value
EUR 10,000 or more, ranked by excess value. Every later table joins on its key `plant` + `material`.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-01 | v1 | depends on | pipeline configuration `${eo.catalog}`, `${eo.source_schema}`, `${eo.plants}`, `${eo.min_excess_eur}` | To do |

**Rules carried over from those features:** constants come only from pipeline configuration (TSD §11.2).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/pipelines/eo_disposition/01_scope_part.sql` | MV `silver_eo.scope_part` |
| create | `EODISP-001/tests/integration/conftest.py` | fixture `sql_rows` |
| create | `EODISP-001/tests/integration/test_v1_f02_scope_part.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| SRC-01 `eo_disposition_poc.le_202604` | `plant`, `material`, `material_desc`, `main_category`, `total_valuated_stock_qty`, `excess_qty_18_months_demand`, `excess_value_18_months_demand`, `item_value`, `12_mths_consumption`, `bu_disposition`, `x_plant_material_status`, `kpu_description`, `vendor`, `vendor_desc` | — | — |
| T-01 `silver_eo.scope_part` | — | `plant` STRING, `material` STRING, `plant_part` STRING, `material_desc` STRING, `stock_qty` DECIMAL(38,6), `excess_qty` DECIMAL(38,6), `excess_value_eur` DECIMAL(38,2), `item_value_eur` DOUBLE, `consumption_12m` DOUBLE, `bu_disposition` STRING, `bu_route` STRING, `x_plant_material_status` STRING, `kpu` STRING, `vendor` STRING, `vendor_desc` STRING, `is_assembly` BOOLEAN, `worklist_rank` INT, `_run_id` STRING, `_ingested_at` TIMESTAMP, `_source` STRING | materialized view (full refresh) |

**Joins (this feature):** none.

#### 5. Interfaces

Materialized view `${eo.catalog}.silver_eo.scope_part`, grain one row per `plant` + `material`, key `plant_part`.

| Input | Output |
|---|---|
| LE line 8200 / 1240-730-01, Risk, excess EUR 337,325 | row `plant_part` = `8200|1240-730-01`, `is_assembly` = true, `bu_route` = `REWORK` |

#### 6. Implementation steps

1. Write `01_scope_part.sql`:

```sql
CREATE MATERIALIZED VIEW ${eo.catalog}.silver_eo.scope_part (
  CONSTRAINT key_not_null EXPECT (plant IS NOT NULL AND material IS NOT NULL) ON VIOLATION FAIL UPDATE
)
COMMENT 'EODISP-001 PoC scope: Risk lines of LE April 2026, plants 8200 and 2900, excess value EUR 10,000 or more'
AS SELECT
  le.plant, le.material, concat(le.plant, '|', le.material) AS plant_part, le.material_desc,
  le.total_valuated_stock_qty AS stock_qty, le.excess_qty_18_months_demand AS excess_qty,
  CAST(le.excess_value_18_months_demand AS DECIMAL(38,2)) AS excess_value_eur,
  le.item_value AS item_value_eur, le.`12_mths_consumption` AS consumption_12m,
  le.bu_disposition,
  CASE le.bu_disposition
    WHEN 'Opportunity for Future Demand' THEN 'KEEP_FUTURE_DEMAND' WHEN 'Rework' THEN 'REWORK'
    WHEN 'Sell to CM' THEN 'SELL_BACK_CM' WHEN 'Sell to Vendor' THEN 'SELL_BACK_VENDOR'
    WHEN 'Proposed to Scrap' THEN 'SCRAP' END AS bu_route,
  le.x_plant_material_status, le.kpu_description AS kpu, le.vendor, le.vendor_desc,
  (upper(le.material_desc) LIKE '%ASSY%' OR upper(le.material_desc) LIKE '%INSTL%') AS is_assembly,
  CAST(ROW_NUMBER() OVER (ORDER BY le.excess_value_18_months_demand DESC, le.plant, le.material) AS INT) AS worklist_rank,
  concat('eo_disposition_', date_format(current_timestamp(), 'yyyyMMddHHmm')) AS _run_id,
  current_timestamp() AS _ingested_at,
  '${eo.source_schema}.le_202604' AS _source
FROM ${eo.catalog}.${eo.source_schema}.le_202604 le
WHERE le.main_category = 'Risk'
  AND array_contains(split('${eo.plants}', ','), le.plant)
  AND le.excess_value_18_months_demand >= CAST('${eo.min_excess_eur}' AS DECIMAL(38,2));
```

2. Put a comment on every column in the column list of the `CREATE` (`plant STRING COMMENT 'SAP plant code'`, one
   per column, text = the column meaning in §4, types exactly as §4).
3. `tests/integration/conftest.py`: fixture `sql_rows` (session scope) opening `databricks.sql.connect` with
   `server_hostname` = `Config().host` without `https://`, `http_path` = `/sql/1.0/warehouses/{WAREHOUSE_ID}`,
   `credentials_provider` from `databricks.sdk.core.Config` (`Config().authenticate`), and returning a function
   `run(query: str) -> list[dict]` that replaces `{catalog}` with env `CATALOG` (default `sandbox_others`). Mark all
   tests `@pytest.mark.integration`.

Constants: from pipeline configuration (v1/F-01).

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Null key in source | a Risk row with `plant` NULL | update fails (`FAIL UPDATE`), job e-mail to `oi-eo-owners` |
| Label not one of the five | `Pending Review` | `bu_route` NULL (BR-11) |
| Same material at both plants | 12 materials | two rows, keys differ by plant |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/integration/test_v1_f02_scope_part.py` · fixtures: `sql_rows`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F02-1 | Given the refreshed T-01, when counted, then grain is unique and keys not null (DQ a, b, c) | `test_f02_ac1_grain` | `SELECT COUNT(*) n, COUNT(DISTINCT plant_part) d, SUM(CASE WHEN plant IS NULL OR material IS NULL THEN 1 ELSE 0 END) z FROM {catalog}.silver_eo.scope_part` | n = 963, d = 963, z = 0 |
| AC-F02-2 | Given T-01, when grouped by plant, then counts and value match the data check | `test_f02_ac2_by_plant` | `SELECT plant, COUNT(*), ROUND(SUM(excess_value_eur),0), SUM(CASE WHEN is_assembly THEN 1 ELSE 0 END) FROM … GROUP BY plant` | 8200: 729, 32285674, 183; 2900: 234, 11171073, 0 |
| AC-F02-3 | Given T-01, when reading rank 1 and worked example 1 (golden example) | `test_f02_ac3_rank_and_golden` | `WHERE worklist_rank = 1 OR plant_part = '8200|1240-730-01'` | rank 1 = `8200|1089-829-06` (EUR 1,004,814.28); `8200|1240-730-01` stock 3, `bu_route` `REWORK`, `is_assembly` true |

Integration / evaluation checks (run by a human in dev): run JOB-01 task `refresh_pipeline`; event log shows 0 failed expectations for `key_not_null`.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** other LE columns; other plants; previous-month columns; any copy of the full LE report.

**How a human tests it:** run the pipeline; in SQL editor run AC-F02-1 and AC-F02-3 queries; compare with the expected values.

---

### v1/F-03 — Build direct components with price shares (T-02)

| Field | Value |
|---|---|
| Module / layer | `pipeline_disposition` — pipelines |
| Type | pipeline |
| Size | M |
| Depends on / related to | v1/F-02 (depends on) |
| PRD refs | A.3 R1 steps 1–2, A.6 (BOM filtered), A.8 Rework view, A.9 |
| TSD refs | §5.2 SRC-08, SRC-09, T-02; D-03, D-04 |
| Standards applied | BR-01, BR-13, BR-14, BR-15, skill:gops_oi_architecture §4, skill:data_engineering §2, §7, references/spark-and-python.md §3 |

#### 1. Context
Rule R1 needs, for each in-scope assembly, its direct components (BOM LEVEL 1 under the part's own `TOP_LEVEL_ID`)
with value and share of the part's own standard price at its plant, and which component is significant (D-04).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-02 | v1 | depends on | `silver_eo.scope_part` (`plant`, `material`, `is_assembly`) | To do |
| v1/F-01 | v1 | depends on | config `${eo.sap_catalog}`, `${eo.min_share}` = 0.40, `${eo.min_ratio}` = 1.4 | To do |

**Rules carried over from those features:** key `plant` + `material`; audit columns as in v1/F-02.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/pipelines/eo_disposition/02_bom_component.sql` | MV `silver_eo.bom_component` |
| create | `EODISP-001/tests/integration/test_v1_f03_bom_component.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-01 `silver_eo.scope_part` | `plant`, `material`, `is_assembly` | — | — |
| SRC-08 `published_erp_sap.fact_bom` | `TOP_LEVEL_ID`, `PARENT_ID`, `CHILD_ID`, `LEVEL`, `CHILD_QUANTITY`, `ETL_LOADDATE` | — | — |
| SRC-09 `published_erp_sap.dim_material_plant` | `PLANT`, `PLANT_MATERIAL_KEY`, `STANDARD_PRICE`, `CURRENCY` | — | — |
| T-02 `silver_eo.bom_component` | — | `plant` STRING, `material` STRING, `component` STRING, `component_qty` DECIMAL(17,3), `component_price_lc` DECIMAL(17,3), `component_value_lc` DECIMAL(32,3), `part_price_lc` DECIMAL(17,3), `currency` STRING, `share_of_part` DECIMAL(12,6), `component_rank` INT, `is_significant` BOOLEAN, `bom_load_date` DATE, audit columns | MV |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| T-01 s | SRC-08 b (grouped) | INNER | `b.TOP_LEVEL_ID = s.material` | `s.is_assembly`, `b.LEVEL = 1` | one row per part + component |
| result | SRC-09 cp | LEFT | `cp.PLANT = s.plant AND cp.PLANT_MATERIAL_KEY = b.CHILD_ID` | key not null / not empty | price may be NULL |
| result | SRC-09 pp | LEFT | `pp.PLANT = s.plant AND pp.PLANT_MATERIAL_KEY = s.material` | same | part price |

#### 5. Interfaces

| Input | Output |
|---|---|
| 8200 / 1240-730-01 | 51 rows; rank 1 `1213-418-01` qty 1, price SGD 79,502.740, share 0.473453, `is_significant` true; rank 2 `1183-709-01` qty 9, value 54,169.650, share 0.322590 |

#### 6. Implementation steps

1. Write `02_bom_component.sql`:

```sql
CREATE MATERIALIZED VIEW ${eo.catalog}.silver_eo.bom_component (
  CONSTRAINT key_not_null EXPECT (plant IS NOT NULL AND material IS NOT NULL AND component IS NOT NULL) ON VIOLATION FAIL UPDATE
)
COMMENT 'Direct components (BOM LEVEL 1 under the part) of in-scope assemblies with share of the part standard price (BR-14, BR-15)'
AS WITH a AS (
  SELECT plant, material FROM ${eo.catalog}.silver_eo.scope_part WHERE is_assembly
), b AS (   -- BR-14: filtered on TOP_LEVEL_ID, de-duplicated on the 4 keys
  SELECT TOP_LEVEL_ID, PARENT_ID, CHILD_ID, LEVEL, MAX(CHILD_QUANTITY) AS CHILD_QUANTITY, MAX(ETL_LOADDATE) AS ETL_LOADDATE
  FROM ${eo.sap_catalog}.published_erp_sap.fact_bom
  WHERE TOP_LEVEL_ID IN (SELECT material FROM a) AND LEVEL = 1
  GROUP BY TOP_LEVEL_ID, PARENT_ID, CHILD_ID, LEVEL
), mp AS (
  SELECT PLANT, PLANT_MATERIAL_KEY, STANDARD_PRICE, CURRENCY
  FROM ${eo.sap_catalog}.published_erp_sap.dim_material_plant
  WHERE array_contains(split('${eo.plants}', ','), PLANT)
    AND PLANT_MATERIAL_KEY IS NOT NULL AND PLANT_MATERIAL_KEY <> ''
), v AS (
  SELECT a.plant, a.material, b.CHILD_ID AS component, b.CHILD_QUANTITY AS component_qty,
         cp.STANDARD_PRICE AS component_price_lc,
         CAST(b.CHILD_QUANTITY * coalesce(cp.STANDARD_PRICE, 0) AS DECIMAL(32,3)) AS component_value_lc,
         pp.STANDARD_PRICE AS part_price_lc, pp.CURRENCY AS currency,
         to_date(b.ETL_LOADDATE) AS bom_load_date
  FROM a JOIN b ON b.TOP_LEVEL_ID = a.material
  LEFT JOIN mp cp ON cp.PLANT = a.plant AND cp.PLANT_MATERIAL_KEY = b.CHILD_ID
  LEFT JOIN mp pp ON pp.PLANT = a.plant AND pp.PLANT_MATERIAL_KEY = a.material
), r AS (
  SELECT v.*,
    CASE WHEN part_price_lc > 0 THEN CAST(component_value_lc / part_price_lc AS DECIMAL(12,6)) END AS share_of_part,
    CAST(ROW_NUMBER() OVER (PARTITION BY plant, material ORDER BY component_value_lc DESC, component) AS INT) AS component_rank
  FROM v
)
SELECT r.plant, r.material, r.component, r.component_qty, r.component_price_lc, r.component_value_lc,
  r.part_price_lc, r.currency, r.share_of_part, r.component_rank,
  coalesce(r.component_rank = 1
    AND r.share_of_part >= CAST('${eo.min_share}' AS DECIMAL(12,6))
    AND r.share_of_part >= CAST('${eo.min_ratio}' AS DECIMAL(12,6)) * coalesce(
        MAX(CASE WHEN r.component_rank = 2 THEN r.share_of_part END) OVER (PARTITION BY r.plant, r.material), 0), false)
    AS is_significant,
  r.bom_load_date,
  concat('eo_disposition_', date_format(current_timestamp(), 'yyyyMMddHHmm')) AS _run_id,
  current_timestamp() AS _ingested_at,
  'published_erp_sap.fact_bom, published_erp_sap.dim_material_plant, silver_eo.scope_part' AS _source
FROM r;
```

2. Column comments in the column list as in v1/F-02 step 2. Engine: Spark SQL; the small side `a` (183 rows) is a
   semi-join filter; no broadcast hint.

Constants: `eo.min_share` = 0.40, `eo.min_ratio` = 1.4 (D-04).

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Component without price | `CHILD_ID` not in SRC-09 at the plant | `component_price_lc` NULL, value 0, kept in the list |
| Part without price | `part_price_lc` NULL or 0 | `share_of_part` NULL, `is_significant` false |
| Only one component | rank 2 missing | second share = 0; significant when share ≥ 0.40 |
| Duplicate BOM lines (plant `UNKNOWN`) | same 4 keys twice | one row (BR-14) |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/integration/test_v1_f03_bom_component.py` · fixtures: `sql_rows`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F03-1 | Given T-02, when checked, then grain unique and keys not null | `test_f03_ac1_grain` | `SELECT COUNT(*) n, COUNT(DISTINCT plant, material, component) d FROM {catalog}.silver_eo.bom_component` | n > 0, n = d |
| AC-F03-2 | Given 1240-730-01 (golden example 1, proves BR-15 share rule) | `test_f03_ac2_golden_1240` | `WHERE plant='8200' AND material='1240-730-01' AND component_rank <= 2` + count | count 51; rank 1 `1213-418-01` `ROUND(share_of_part,3)` 0.473 significant; rank 2 `1183-709-01` 0.323 |
| AC-F03-3 | Given 1300-337-01 | `test_f03_ac3_golden_1300` | same for 1300-337-01 | count 47; rank 1 `1213-418-01` `ROUND(share_of_part,3)` 0.551 significant; rank 2 0.209 |
| AC-F03-4 | Given T-02, when counting parts with a significant component, then D-04 yields 40 | `test_f03_ac4_significant_count` | `SELECT COUNT(DISTINCT plant, material) FROM … WHERE is_significant` | 40 |

Integration / evaluation checks (run by a human in dev): `EXPLAIN` of the `b` CTE shows a filter on `TOP_LEVEL_ID` and `LEVEL`.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** BOM levels 2 and deeper under the part; `fact_bom.PLANT`; `v_bom`; any unfiltered aggregation of `fact_bom`.

**How a human tests it:** run the pipeline; query AC-F03-2 and compare the top two rows with SAP CS12 for 1240-730-01 at plant 8200.

---

### v1/F-04 — Build part evidence and CM price matches (T-03, T-04)

| Field | Value |
|---|---|
| Module / layer | `pipeline_disposition` — pipelines |
| Type | pipeline |
| Size | M |
| Depends on / related to | v1/F-02 (depends on) |
| PRD refs | A.3 R2, R3; A.8 key facts, Sell back view |
| TSD refs | §5.2 SRC-02, SRC-04, SRC-05, SRC-09, T-03, T-04; D-06, D-07 |
| Standards applied | BR-09, BR-15, skill:data_engineering §2, §7 |

#### 1. Context
R2 and R3 and the part's key facts need demand, last consumption, end-of-life status, prices and the CM price-list
rows. T-04 holds confidential prices; only T-12 (v1/F-09) exposes it, masked.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-02 | v1 | depends on | `silver_eo.scope_part` (`plant`, `material`, `stock_qty`) | To do |
| v1/F-01 | v1 | depends on | config `${eo.source_schema}`, `${eo.sap_catalog}`, `${eo.plants}` | To do |

**Rules carried over from those features:** key `plant` + `material`; audit columns as in v1/F-02.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/pipelines/eo_disposition/03_part_evidence.sql` | MV `silver_eo.part_evidence` |
| create | `EODISP-001/pipelines/eo_disposition/04_cm_price_match.sql` | MV `silver_eo.cm_price_match` |
| create | `EODISP-001/tests/integration/test_v1_f04_evidence.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| SRC-02 `supply_demand_202605` | `plant` (LONG), `material`, `quantity_required_demand`, `month_year_last_consumption`, `standard_price_eur` | — | — |
| SRC-05 `teamcenter_eol_parts` | `id` | — | — |
| SRC-09 `dim_material_plant` | `PLANT`, `PLANT_MATERIAL_KEY`, `STANDARD_PRICE`, `CURRENCY`, `PROCUREMENT_TYPE`, `PDT`, `ETL_LOADDATE` | — | — |
| SRC-04 `cm_price_list_2025` | `asm_part_no`, `mfr`, `product`, `structure`, `description`, `unit_price_2025`, `lead_time` | — | — |
| T-03 `silver_eo.part_evidence` | — | `plant`, `material`, `standard_price_lc` DECIMAL(17,3), `currency` STRING, `procurement_type` STRING, `lead_time_days` DECIMAL(17,3), `standard_price_eur` DOUBLE, `demand_qty_plant` DOUBLE, `demand_qty_all_plants` DOUBLE, `last_consumption_month` DATE, `is_eol` BOOLEAN, `material_master_date` DATE, audit | MV |
| T-04 `silver_eo.cm_price_match` | — | `plant`, `material`, `price_row_no` INT, `mfr`, `product`, `structure`, `description`, `unit_price_2025` DECIMAL(18,4), `lead_time` BIGINT, `stock_qty` DECIMAL(38,6), `sell_back_value` DECIMAL(38,2), `price_list_date` DATE, audit | MV |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| T-01 s | SRC-02 grouped per plant + material (`sdp`) | LEFT | `CAST(sdp.plant AS STRING) = s.plant AND sdp.material = s.material` | — | one row per part |
| T-01 s | SRC-02 grouped per material (`sda`) | LEFT | `sda.material = s.material` | — | demand all plants |
| T-01 s | SRC-09 mp | LEFT | `mp.PLANT = s.plant AND mp.PLANT_MATERIAL_KEY = s.material` | key not empty | one row |
| T-01 s | SRC-05 distinct `id` | LEFT | `e.id = s.material` | — | `is_eol` |
| T-01 s | SRC-04 c | INNER | `c.asm_part_no = s.material` | — | one row per price-list row (31 parts) |

#### 5. Interfaces

| Input | Output |
|---|---|
| 8200 / 1240-730-01 | T-03: price SGD 167,921.010, EUR 112,456.70, procurement `F`, lead time 56, demand 0 / 0, last consumption 2025-03-01, `is_eol` false, master date 2026-11-03 |
| 8200 / 1300-337-01 | T-03: price SGD 144,308.190, EUR 96,643.19, last consumption 2025-01-01 |

#### 6. Implementation steps

1. `03_part_evidence.sql`:

```sql
CREATE MATERIALIZED VIEW ${eo.catalog}.silver_eo.part_evidence (
  CONSTRAINT key_not_null EXPECT (plant IS NOT NULL AND material IS NOT NULL) ON VIOLATION FAIL UPDATE
)
COMMENT 'Key facts per in-scope part: prices, procurement, lead time, demand, last consumption, end of life'
AS WITH sd AS (
  SELECT CAST(plant AS STRING) AS plant, material,
    SUM(quantity_required_demand) AS demand_qty,
    MAX(standard_price_eur) AS standard_price_eur,
    MAX(CASE WHEN month_year_last_consumption > 0 THEN make_date(
      CAST(round((month_year_last_consumption - floor(month_year_last_consumption)) * 10000) AS INT),
      CAST(floor(month_year_last_consumption) AS INT), 1) END) AS last_consumption_month   -- D-06
  FROM ${eo.catalog}.${eo.source_schema}.supply_demand_202605 GROUP BY CAST(plant AS STRING), material
), sda AS (
  SELECT material, SUM(quantity_required_demand) AS demand_qty_all_plants
  FROM ${eo.catalog}.${eo.source_schema}.supply_demand_202605 GROUP BY material
), mp AS (
  SELECT PLANT, PLANT_MATERIAL_KEY, STANDARD_PRICE, CURRENCY, PROCUREMENT_TYPE, PDT, ETL_LOADDATE
  FROM ${eo.sap_catalog}.published_erp_sap.dim_material_plant
  WHERE array_contains(split('${eo.plants}', ','), PLANT) AND PLANT_MATERIAL_KEY IS NOT NULL AND PLANT_MATERIAL_KEY <> ''
), eol AS (SELECT DISTINCT id FROM ${eo.catalog}.${eo.source_schema}.teamcenter_eol_parts)
SELECT s.plant, s.material, mp.STANDARD_PRICE AS standard_price_lc, mp.CURRENCY AS currency,
  mp.PROCUREMENT_TYPE AS procurement_type, mp.PDT AS lead_time_days, sd.standard_price_eur,
  coalesce(sd.demand_qty, 0) AS demand_qty_plant, coalesce(sda.demand_qty_all_plants, 0) AS demand_qty_all_plants,
  sd.last_consumption_month, (eol.id IS NOT NULL) AS is_eol, mp.ETL_LOADDATE AS material_master_date,
  concat('eo_disposition_', date_format(current_timestamp(), 'yyyyMMddHHmm')) AS _run_id, current_timestamp() AS _ingested_at,
  'supply_demand_202605, teamcenter_eol_parts, published_erp_sap.dim_material_plant' AS _source
FROM ${eo.catalog}.silver_eo.scope_part s
LEFT JOIN sd ON sd.plant = s.plant AND sd.material = s.material
LEFT JOIN sda ON sda.material = s.material
LEFT JOIN mp ON mp.PLANT = s.plant AND mp.PLANT_MATERIAL_KEY = s.material
LEFT JOIN eol ON eol.id = s.material;
```

2. `04_cm_price_match.sql`:

```sql
CREATE MATERIALIZED VIEW ${eo.catalog}.silver_eo.cm_price_match (
  CONSTRAINT price_parsed EXPECT (unit_price_2025 IS NOT NULL)
)
COMMENT 'CM price-list rows of in-scope parts. Confidential - Commercial (BR-09): read only through gold_eo.fact_sell_back'
AS SELECT s.plant, s.material,
  CAST(ROW_NUMBER() OVER (PARTITION BY s.plant, s.material
       ORDER BY CAST(replace(c.unit_price_2025, ',', '') AS DECIMAL(18,4)), c.mfr, c.product) AS INT) AS price_row_no,
  c.mfr, c.product, c.structure, c.description,
  CAST(replace(c.unit_price_2025, ',', '') AS DECIMAL(18,4)) AS unit_price_2025, c.lead_time, s.stock_qty,
  CAST(CAST(replace(c.unit_price_2025, ',', '') AS DECIMAL(18,4)) * s.stock_qty AS DECIMAL(38,2)) AS sell_back_value,
  DATE'2025-11-04' AS price_list_date,
  concat('eo_disposition_', date_format(current_timestamp(), 'yyyyMMddHHmm')) AS _run_id, current_timestamp() AS _ingested_at,
  'cm_price_list_2025' AS _source
FROM ${eo.catalog}.silver_eo.scope_part s
JOIN ${eo.catalog}.${eo.source_schema}.cm_price_list_2025 c ON c.asm_part_no = s.material;
```

3. Column comments in the column lists (v1/F-02 step 2). Table comment of T-04 as above; `price_row_no` = 1 is the
   lowest price (D-07).

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No supply/demand row | part missing in SRC-02 | demand 0, `last_consumption_month` NULL → R3 fails |
| `month_year_last_consumption` = 0 or NULL | — | NULL month |
| Price text not numeric | `n/a` | `unit_price_2025` NULL, row kept, expectation `price_parsed` counted as warning |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/integration/test_v1_f04_evidence.py` · fixtures: `sql_rows`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F04-1 | Given T-03, then one row per part (DQ a–c) | `test_f04_ac1_grain` | `SELECT COUNT(*), COUNT(DISTINCT plant, material) FROM {catalog}.silver_eo.part_evidence` | 963, 963 |
| AC-F04-2 | Given golden example 1, then facts match (proves D-06, BR-15) | `test_f04_ac2_golden_facts` | `WHERE plant='8200' AND material='1240-730-01'` | 167921.010, `SGD`, 112456.7, `F`, 56.000, 0, 0, 2025-03-01, false |
| AC-F04-3 | Given T-04, then 31 parts are on the CM list and keys unique | `test_f04_ac3_cm_parts` | `SELECT COUNT(DISTINCT plant, material), COUNT(*) = COUNT(DISTINCT plant, material, price_row_no) FROM {catalog}.silver_eo.cm_price_match` | 31, true |

Integration / evaluation checks (run by a human in dev): none beyond the tests.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** FX conversion; vendor return terms; `dim_material`; grants on T-04 to users.

**How a human tests it:** query AC-F04-2 in the SQL editor and compare with MM03 for 1240-730-01 at 8200.

---

### v1/F-05 — Build rework targets (T-05)

| Field | Value |
|---|---|
| Module / layer | `pipeline_disposition` — pipelines |
| Type | pipeline |
| Size | M |
| Depends on / related to | v1/F-03 (depends on) |
| PRD refs | A.3 R1 steps 3–4, A.4, A.8 where-used list |
| TSD refs | §5.2 SRC-02, SRC-03, SRC-08, SRC-09, T-05; D-05 |
| Standards applied | BR-13, BR-14, BR-15, skill:data_engineering §2, §7 |

#### 1. Context
For each part with a significant component, the other parts that use that component directly, with demand,
coverage of our stock, share of the target's price and "reviewed before" (rework list), ranked as in A.3 R1 step 4.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-03 | v1 | depends on | `silver_eo.bom_component` (`plant`, `material`, `component`, `component_price_lc`, `is_significant`) | To do |
| v1/F-02 | v1 | depends on | `silver_eo.scope_part` (`plant`, `material`, `stock_qty`) | To do |

**Rules carried over from those features:** BR-14 filter and de-duplication as in v1/F-03; prices at the risk part's plant.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/pipelines/eo_disposition/05_rework_target.sql` | MV `silver_eo.rework_target` |
| create | `EODISP-001/tests/integration/test_v1_f05_rework_target.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-02 | `plant`, `material`, `component`, `component_price_lc`, `is_significant` | — | — |
| SRC-08 `fact_bom` | `TOP_LEVEL_ID`, `PARENT_ID`, `CHILD_ID`, `LEVEL`, `CHILD_QUANTITY` | — | — |
| SRC-09 | `PLANT`, `PLANT_MATERIAL_KEY`, `STANDARD_PRICE` | — | — |
| SRC-02 | `plant`, `material`, `quantity_required_demand` | — | — |
| SRC-03 `rework_old_new_part` | `plant`, `old_pn`, `new_pn` | — | — |
| T-05 `silver_eo.rework_target` | — | `plant`, `material`, `component`, `target_material`, `target_component_qty` DECIMAL(17,3), `target_price_lc` DECIMAL(17,3), `share_of_target` DECIMAL(12,6), `demand_qty_target` DOUBLE, `has_demand` BOOLEAN, `stock_qty` DECIMAL(38,6), `covers_qty` DECIMAL(38,6), `covers_all_stock` BOOLEAN, `is_reviewed_before` BOOLEAN, `target_rank` INT, audit | MV |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| T-02 g (significant) | SRC-08 w (grouped) | INNER | `w.CHILD_ID = g.component AND w.TOP_LEVEL_ID <> g.material` | `w.LEVEL = 1` | one row per part + target |
| result | SRC-09 tp | LEFT | `tp.PLANT = g.plant AND tp.PLANT_MATERIAL_KEY = w.TOP_LEVEL_ID` | key not empty | target price |
| result | SRC-02 per plant + material | LEFT | `d.plant = g.plant AND d.material = w.TOP_LEVEL_ID` | — | demand (D-05) |
| result | SRC-03 | LEFT | `CAST(r.plant AS STRING) = g.plant AND r.old_pn = g.material AND r.new_pn = w.TOP_LEVEL_ID` | — | reviewed before |

#### 5. Interfaces

| Input | Output |
|---|---|
| 8200 / 1300-337-01 | 44 rows, 9 with demand; ranks 1–5 = 1210-288-01, 1265-550-01, 1223-482-01, 1281-196-01, 1316-789-01 (reviewed before); 6–9 = 1210-801-01, 1310-898-01, 1276-172-01, 1292-992-01 |

#### 6. Implementation steps

1. `05_rework_target.sql`:

```sql
CREATE MATERIALIZED VIEW ${eo.catalog}.silver_eo.rework_target (
  CONSTRAINT key_not_null EXPECT (plant IS NOT NULL AND material IS NOT NULL AND target_material IS NOT NULL) ON VIOLATION FAIL UPDATE
)
COMMENT 'Where-used (LEVEL 1) of the significant component of each in-scope part, with demand, coverage and reviewed-before'
AS WITH g AS (
  SELECT b.plant, b.material, b.component, b.component_price_lc, s.stock_qty
  FROM ${eo.catalog}.silver_eo.bom_component b
  JOIN ${eo.catalog}.silver_eo.scope_part s ON s.plant = b.plant AND s.material = b.material
  WHERE b.is_significant
), w AS (   -- BR-14: filtered on CHILD_ID
  SELECT CHILD_ID, TOP_LEVEL_ID, MAX(CHILD_QUANTITY) AS CHILD_QUANTITY
  FROM ${eo.sap_catalog}.published_erp_sap.fact_bom
  WHERE CHILD_ID IN (SELECT component FROM g) AND LEVEL = 1
  GROUP BY CHILD_ID, TOP_LEVEL_ID, PARENT_ID, LEVEL
), tp AS (
  SELECT PLANT, PLANT_MATERIAL_KEY, STANDARD_PRICE FROM ${eo.sap_catalog}.published_erp_sap.dim_material_plant
  WHERE array_contains(split('${eo.plants}', ','), PLANT) AND PLANT_MATERIAL_KEY IS NOT NULL AND PLANT_MATERIAL_KEY <> ''
), d AS (
  SELECT CAST(plant AS STRING) AS plant, material, SUM(quantity_required_demand) AS q
  FROM ${eo.catalog}.${eo.source_schema}.supply_demand_202605 GROUP BY CAST(plant AS STRING), material
), rl AS (
  SELECT DISTINCT CAST(plant AS STRING) AS plant, old_pn, new_pn FROM ${eo.catalog}.${eo.source_schema}.rework_old_new_part
), t AS (
  SELECT g.plant, g.material, g.component, w.TOP_LEVEL_ID AS target_material, MAX(w.CHILD_QUANTITY) AS target_component_qty,
    MAX(tp.STANDARD_PRICE) AS target_price_lc, MAX(g.component_price_lc) AS component_price_lc,
    coalesce(MAX(d.q), 0) AS demand_qty_target, MAX(g.stock_qty) AS stock_qty, MAX(rl.new_pn IS NOT NULL) AS is_reviewed_before
  FROM g JOIN w ON w.CHILD_ID = g.component AND w.TOP_LEVEL_ID <> g.material
  LEFT JOIN tp ON tp.PLANT = g.plant AND tp.PLANT_MATERIAL_KEY = w.TOP_LEVEL_ID
  LEFT JOIN d ON d.plant = g.plant AND d.material = w.TOP_LEVEL_ID
  LEFT JOIN rl ON rl.plant = g.plant AND rl.old_pn = g.material AND rl.new_pn = w.TOP_LEVEL_ID
  GROUP BY g.plant, g.material, g.component, w.TOP_LEVEL_ID
)
SELECT plant, material, component, target_material, target_component_qty, target_price_lc,
  CASE WHEN target_price_lc > 0 THEN CAST(target_component_qty * component_price_lc / target_price_lc AS DECIMAL(12,6)) END AS share_of_target,
  demand_qty_target, demand_qty_target > 0 AS has_demand, stock_qty,
  CASE WHEN demand_qty_target > 0 THEN LEAST(CAST(demand_qty_target AS DECIMAL(38,6)), stock_qty) ELSE 0 END AS covers_qty,
  demand_qty_target >= stock_qty AS covers_all_stock, is_reviewed_before,
  CASE WHEN demand_qty_target > 0 THEN CAST(ROW_NUMBER() OVER (PARTITION BY plant, material, demand_qty_target > 0
       ORDER BY is_reviewed_before DESC,
                CASE WHEN target_price_lc > 0 THEN target_component_qty * component_price_lc / target_price_lc END DESC NULLS LAST,
                target_material) AS INT) END AS target_rank,
  concat('eo_disposition_', date_format(current_timestamp(), 'yyyyMMddHHmm')) AS _run_id, current_timestamp() AS _ingested_at,
  'published_erp_sap.fact_bom, dim_material_plant, supply_demand_202605, rework_old_new_part, silver_eo.bom_component' AS _source
FROM t;
```

2. Column comments in the column list (v1/F-02 step 2).

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Component used only in the risk part | no other `TOP_LEVEL_ID` | no rows → R1 check 4 fails |
| Target without price | `target_price_lc` NULL | `share_of_target` NULL, ranked after priced targets |
| Target without demand | demand 0 | `has_demand` false, `target_rank` NULL, kept for the "all" switch |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/integration/test_v1_f05_rework_target.py` · fixtures: `sql_rows`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F05-1 | Given T-05, then grain unique (DQ a–c) | `test_f05_ac1_grain` | `SELECT COUNT(*), COUNT(DISTINCT plant, material, target_material) FROM {catalog}.silver_eo.rework_target` | equal, > 0 |
| AC-F05-2 | Given golden example 1 | `test_f05_ac2_golden_1240` | `WHERE material='1240-730-01'` | 44 rows; `has_demand` true for 9 incl. 1265-550-01 (demand 11, covers all 3) and 1276-172-01 (4, covers all); 1272-083-01 not with demand; 1292-992-01 covers_qty 1 |
| AC-F05-3 | Given golden example 2 | `test_f05_ac3_golden_1300` | `WHERE material='1300-337-01' AND has_demand ORDER BY target_rank` | target_material in order: 1210-288-01, 1265-550-01, 1223-482-01, 1281-196-01, 1316-789-01, 1210-801-01, 1310-898-01, 1276-172-01, 1292-992-01; first five `is_reviewed_before` true |
| AC-F05-4 | Given T-05, then 16 parts have at least one target with demand | `test_f05_ac4_parts_with_target` | `SELECT COUNT(DISTINCT plant, material) … WHERE has_demand` | 16 |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** where-used of non-significant components; targets from the rework list that do not use the component; demand at other plants.

**How a human tests it:** query AC-F05-3 and compare with the rework list and SAP CS15 for 1213-418-01.

---

### v1/F-06 — Build route checks (T-06)

| Field | Value |
|---|---|
| Module / layer | `pipeline_disposition` — pipelines |
| Type | pipeline |
| Size | M |
| Depends on / related to | v1/F-03, v1/F-04, v1/F-05 (depends on) |
| PRD refs | A.3 R1–R4, A.8 (checks pass / fail / not reached) |
| TSD refs | §5.2 T-06; D-03, D-04 |
| Standards applied | BR-11, skill:gops_oi_architecture §1 principle 5, skill:data_engineering §7 |

#### 1. Context
The part review screen and the assistant show every check of every route, not only the recommended one (A.8). T-06
holds the 8 checks per part with a plain-language detail naming the facts used.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-02 | v1 | depends on | T-01 `plant`, `material`, `material_desc`, `is_assembly` | To do |
| v1/F-03 | v1 | depends on | T-02 `component`, `share_of_part`, `component_rank`, `is_significant`, `part_price_lc`, `currency` | To do |
| v1/F-04 | v1 | depends on | T-03 `last_consumption_month`, `is_eol`; T-04 rows per part | To do |
| v1/F-05 | v1 | depends on | T-05 `has_demand`, `target_material` | To do |

**Rules carried over from those features:** route codes `REWORK`, `SELL_BACK_CM`, `KEEP_FUTURE_DEMAND`, `SCRAP`; results `PASS`, `FAIL`, `NOT_REACHED`.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/pipelines/eo_disposition/06_route_check.sql` | MV `gold_eo.fact_route_check` |
| create | `EODISP-001/tests/integration/test_v1_f06_route_check.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-01…T-05 | as §2 | — | — |
| T-06 `gold_eo.fact_route_check` | — | `plant`, `material`, `route` STRING, `check_no` INT, `check_name` STRING, `result` STRING, `detail` STRING, audit | MV |

**Joins (this feature):** T-01 s LEFT JOIN per-part aggregates of T-02 (`n_comp`, `part_price_lc`, `currency`, top component, share 1, share 2, `has_sig`), T-05 (`n_used`, `n_with_demand`), T-04 (`n_cm_rows`), T-03 (one row) — all on `plant` + `material`; expected result: one row per part, then `LATERAL VIEW` / `UNION ALL` into 8 rows per part.

#### 5. Interfaces

| route | check_no | check_name (exact) |
|---|---|---|
| REWORK | 1 | Description contains ASSY or INSTL |
| REWORK | 2 | Direct components and the part's standard price are known |
| REWORK | 3 | One component clearly dominates the part's price (at least 40% and 1.4 times the next) |
| REWORK | 4 | Another part uses that component and has demand |
| SELL_BACK_CM | 1 | The part is on the CM price list |
| KEEP_FUTURE_DEMAND | 1 | Consumed in the 24 months May 2024 to April 2026 at this plant |
| KEEP_FUTURE_DEMAND | 2 | Not end-of-life in Teamcenter |
| SCRAP | 1 | No other route applies |

Detail texts (exact templates; numbers with `format_number(x, 1)` for percentages, `format_number(x, 2)` for prices):
- R-1 PASS / FAIL: `Description: <material_desc>`
- R-2 PASS: `<n_comp> direct components; standard price <currency> <part_price_lc>`; FAIL: `Direct components or standard price at plant <plant> not found`
- R-3 PASS / FAIL: `<top component> is <share1×100>% of the part's standard price; next <second component> is <share2×100>%`
- R-4 PASS / FAIL: `Used directly in <n_used> other parts; <n_with_demand> have demand at plant <plant>`
- S-1 PASS: `<n_cm_rows> row(s) on the CM price list of 2025-11-04`; FAIL: `Not on the CM price list of 2025-11-04`
- K-1 PASS / FAIL: `Last consumed <MMM yyyy> at plant <plant>` or `No consumption recorded at plant <plant>`
- K-2 PASS: `Not on the Teamcenter end-of-life list`; FAIL: `On the Teamcenter end-of-life list`
- X-1 PASS: `Rework, Sell back and Keep do not apply`; FAIL: `Another route applies: <first of Rework / Sell back to CM / Keep for future demand that passes>`
- NOT_REACHED detail: `Not checked: an earlier check of this route failed`

#### 6. Implementation steps

1. In `06_route_check.sql` build CTE `p` (one row per T-01 part) with: `is_assembly`, `material_desc`; from T-02
   `n_comp = COUNT(*)`, `part_price_lc = MAX(part_price_lc)`, `currency = MAX(currency)`, `c1 = MAX_BY(component,
   -component_rank)` for rank 1, `s1` share of rank 1, `c2`, `s2` for rank 2, `has_sig = MAX(is_significant)`; from
   T-05 `n_used = COUNT(*)`, `n_dem = SUM(CASE WHEN has_demand THEN 1 ELSE 0 END)`; from T-04 `n_cm = COUNT(*)`; from
   T-03 `last_consumption_month`, `is_eol`.
2. Compute per part booleans: `r1 = is_assembly`; `r2 = r1 AND n_comp > 0 AND part_price_lc > 0`; `r3 = r2 AND has_sig`;
   `r4 = r3 AND n_dem > 0`; `s1 = n_cm > 0`; `k1 = last_consumption_month BETWEEN DATE'${eo.consumed_from}' AND
   DATE'${eo.consumed_to}'` (NULL → false); `k2 = k1 AND NOT is_eol`; `x1 = NOT r4 AND NOT s1 AND NOT k2`.
3. Emit 8 rows per part with `UNION ALL` (one SELECT per check). `result` = `PASS` when the check's own condition is
   true, `FAIL` when false, `NOT_REACHED` when the previous check of the same route is not `PASS` (R-2…R-4, K-2).
4. Expectation: `CONSTRAINT result_valid EXPECT (result IN ('PASS','FAIL','NOT_REACHED')) ON VIOLATION FAIL UPDATE`.
5. Audit columns and comments as in v1/F-02.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Not an assembly | 2900 / MC106S10200 | R-1 FAIL, R-2…R-4 NOT_REACHED |
| No consumption month | NULL | K-1 FAIL with "No consumption recorded at plant 2900", K-2 NOT_REACHED |
| Only one component | `c2` NULL | detail ends `next - is 0.0%` |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/integration/test_v1_f06_route_check.py` · fixtures: `sql_rows`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F06-1 | Given T-06, then 8 rows per part and unique key | `test_f06_ac1_grain` | `SELECT COUNT(*), COUNT(DISTINCT plant, material, route, check_no) FROM {catalog}.gold_eo.fact_route_check` | 7704, 7704 |
| AC-F06-2 | Given T-06, when PASS counted per check (proves D-04) | `test_f06_ac2_pass_counts` | `GROUP BY route, check_no` PASS count | REWORK 1: 183, 2: 162, 3: 40, 4: 16; SCRAP 1: 548 |
| AC-F06-3 | Given golden example 1 | `test_f06_ac3_golden_1240` | `WHERE material='1240-730-01' ORDER BY route, check_no` | REWORK 1–4 PASS; R-3 detail `1213-418-01 is 47.3% of the part's standard price; next 1183-709-01 is 32.3%`; R-4 detail `Used directly in 44 other parts; 9 have demand at plant 8200`; KEEP 1 PASS (`Last consumed Mar 2025 at plant 8200`); SCRAP 1 FAIL |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** the choice of the recommended route (v1/F-07); a check for Sell back to vendor; any model call.

**How a human tests it:** query AC-F06-3 and read the eight details for 1240-730-01.

---

### v1/F-07 — Build recommendation and worklist (T-07, T-08)

| Field | Value |
|---|---|
| Module / layer | `pipeline_disposition` — pipelines |
| Type | pipeline |
| Size | M |
| Depends on / related to | v1/F-06 (depends on), v1/F-04, v1/F-05 |
| PRD refs | A.3 (first rule that fits), A.7 (BU agreement), A.8 (outcomes, worklist columns) |
| TSD refs | §5.2 T-07, T-08; D-07 |
| Standards applied | BR-11, BR-12, BR-15, skill:data_engineering references/delivery-specs.md §2 |

#### 1. Context
The recommendation is the first route whose checks all pass, in the order R1 → R4, with a reason that names its facts
and an outcome value per route. T-08 is the one row per part that the worklist and the part page read.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-06 | v1 | depends on | T-06 `route`, `check_no`, `result`, `detail` | To do |
| v1/F-02 | v1 | depends on | T-01 all columns | To do |
| v1/F-04 | v1 | depends on | T-03 all columns; T-04 `n` rows per part | To do |
| v1/F-05 | v1 | depends on | T-05 `covers_qty`, `has_demand`, `target_rank`, `target_material` | To do |
| v1/F-03 | v1 | depends on | T-02 `component`, `share_of_part`, `is_significant` | To do |

**Rules carried over from those features:** route and result codes of v1/F-06.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/pipelines/eo_disposition/07_recommendation.sql` | MVs `gold_eo.fact_recommendation`, `gold_eo.fact_worklist` |
| create | `EODISP-001/tests/integration/test_v1_f07_recommendation.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-07 `gold_eo.fact_recommendation` | — | `plant`, `material`, `recommended_route`, `rule_id`, `reason_text`, `rework_possible`, `sell_back_possible`, `keep_possible`, `scrap_possible` BOOLEAN, `significant_component`, `significant_share` DECIMAL(12,6), `target_count` INT, `best_target` STRING, `rework_value_kept_eur` DECIMAL(38,2), `keep_value_held_eur` DECIMAL(38,2), `scrap_writeoff_eur` DECIMAL(38,2), `bu_route`, `bu_agrees` BOOLEAN, `rules_version`, audit | MV |
| T-08 `gold_eo.fact_worklist` | — | `plant`, `material`, `plant_part`, `worklist_rank`, `material_desc`, `stock_qty`, `excess_value_eur`, `recommended_route`, `rule_id`, `rework_possible`, `sell_back_possible`, `keep_possible`, `scrap_possible`, `bu_disposition`, `bu_route`, `bu_agrees`, `kpu`, `vendor_desc`, `x_plant_material_status`, `is_eol`, `standard_price_lc`, `currency`, `standard_price_eur`, `procurement_type`, `lead_time_days`, `demand_qty_plant`, `demand_qty_all_plants`, `last_consumption_month`, `consumption_12m`, `months_of_stock` DECIMAL(10,1), `rework_value_kept_eur`, `keep_value_held_eur`, `scrap_writeoff_eur`, `reason_text`, `significant_component`, `target_count`, `best_target`, `rules_version`, audit | MV |

**Joins (this feature):** T-01 s LEFT JOIN T-06 pivot (per part: `MAX(CASE WHEN route='REWORK' AND check_no=4 THEN result END)` = `rw`, same for `SELL_BACK_CM`/1 = `sb`, `KEEP_FUTURE_DEMAND`/2 = `kp`, details), T-02 (significant row), T-05 (aggregates: `target_count` = count with demand, `best_target` = `target_rank` 1, `max_cover` = MAX(`covers_qty`)), T-04 (`n_cm`), T-03 (one row) — all LEFT on `plant` + `material`; one row per part. T-08 = T-07 INNER JOIN T-01 INNER JOIN T-03 on `plant` + `material` (963 rows).

#### 5. Interfaces

Rule (exact): `recommended_route` = `REWORK`/`R1` when `rw = 'PASS'`; else `SELL_BACK_CM`/`R2` when `sb = 'PASS'`; else
`KEEP_FUTURE_DEMAND`/`R3` when `kp = 'PASS'`; else `SCRAP`/`R4`. Flags: `rework_possible = rw='PASS'`,
`sell_back_possible = sb='PASS'`, `keep_possible = kp='PASS'`, `scrap_possible = true`.

Reason templates (exact):
- R1: `Component <significant_component> is <share×100, 1 decimal>% of the part's standard price; used in <target_count> other parts that have demand at plant <plant>.`
- R2: `On the CM price list of 2025-11-04 (<n_cm> row(s)); the ME or buyer confirms the sell-back with the CM.`
- R3: `Last consumed in <MMM yyyy> at plant <plant>, within May 2024 to April 2026; not end-of-life in Teamcenter.`
- R4: `No other route applies: <rework reason>; not on the CM price list; <keep reason>.` with rework reason = `not an assembly` / `components or standard price not found` / `no dominant component` / `no other part with demand uses the significant component` (first failing R check) and keep reason = `not consumed in May 2024 to April 2026 at this plant` / `end-of-life in Teamcenter`.

Values (D-07): `rework_value_kept_eur` = `ROUND(excess_value_eur * LEAST(1, max_cover / stock_qty), 2)` when
`rework_possible` and `stock_qty` > 0, else NULL; `keep_value_held_eur` = `scrap_writeoff_eur` = `excess_value_eur`;
`bu_agrees` = NULL when `bu_route` NULL, else `bu_route = recommended_route`; `months_of_stock` =
`ROUND(stock_qty / (consumption_12m / 12), 1)` when `consumption_12m` > 0, else NULL; `rules_version` = `${eo.rules_version}`.

| Input | Output |
|---|---|
| 8200 / 1240-730-01 | `REWORK`, `R1`, reason `Component 1213-418-01 is 47.3% of the part's standard price; used in 9 other parts that have demand at plant 8200.`, `rework_value_kept_eur` = its `excess_value_eur` (EUR 337,325; coverage 3 of 3), `best_target` 1210-801-01, `bu_agrees` true |

#### 6. Implementation steps

1. In `07_recommendation.sql` create `fact_recommendation` with the joins of §4 and the rules of §5; expectation
   `CONSTRAINT route_valid EXPECT (recommended_route IN ('REWORK','SELL_BACK_CM','KEEP_FUTURE_DEMAND','SCRAP')) ON VIOLATION FAIL UPDATE`.
2. In the same file create `fact_worklist` selecting the §4 columns from T-07, T-01 and T-03; expectation
   `CONSTRAINT key_not_null EXPECT (plant_part IS NOT NULL) ON VIOLATION FAIL UPDATE`.
3. Comments on both MVs and every column; audit columns last.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Stock 0 | `stock_qty` = 0 | `rework_value_kept_eur` NULL |
| BU label not decided | `Pending Review` | `bu_agrees` NULL, excluded from agreement share |
| BU label Sell to Vendor | `SELL_BACK_VENDOR` | `bu_agrees` false (no vendor rule, A.3) |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/integration/test_v1_f07_recommendation.py` · fixtures: `sql_rows`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F07-1 | Given T-08, then one row per part (DQ a–c) | `test_f07_ac1_one_row_per_part` | `SELECT COUNT(*), COUNT(DISTINCT plant_part), SUM(CASE WHEN recommended_route IS NULL THEN 1 ELSE 0 END) FROM {catalog}.gold_eo.fact_worklist` | 963, 963, 0 |
| AC-F07-2 | Given T-07, when grouped by route | `test_f07_ac2_route_counts` | `SELECT recommended_route, COUNT(*), ROUND(SUM(excess_value_eur),0) … JOIN T-01` | REWORK 16 / 1877786; SELL_BACK_CM 30 / 1371405; KEEP_FUTURE_DEMAND 369 / 15832114; SCRAP 548 / 24375442 |
| AC-F07-3 | Given golden example 1 | `test_f07_ac3_golden_reason` | `WHERE plant_part='8200|1240-730-01'` | reason text exactly as §5; `target_count` 9; `rework_possible`, `keep_possible` true; `sell_back_possible` false |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** review status and decisions (Lakebase, v2); sell-back value (confidential, T-12); confidence scores (AIR-004 deferred).

**How a human tests it:** query AC-F07-2; open 1300-337-01 in T-08 and read its reason.

---

### v1/F-08 — Build Keep / Scrap evidence and source dates (T-09…T-11)

| Field | Value |
|---|---|
| Module / layer | `pipeline_disposition` — pipelines |
| Type | pipeline |
| Size | S |
| Depends on / related to | v1/F-02, v1/F-03, v1/F-04 (depends on) |
| PRD refs | A.3 R3 (MB51 as evidence), R4 (scrap history), A.6 (source dates), A.8 Keep / Scrap views |
| TSD refs | §5.2 SRC-06, SRC-07, T-09, T-10, T-11 |
| Standards applied | BR-09 (no user columns), skill:data_engineering §6, §7 |

#### 1. Context
The Keep and Scrap views show goods movements and scrap requests; every screen shows the date of each source.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-02 | v1 | depends on | T-01 `plant`, `material` | To do |
| v1/F-03 | v1 | depends on | T-02 `bom_load_date` | To do |
| v1/F-04 | v1 | depends on | T-03 `material_master_date` | To do |

**Rules carried over from those features:** audit columns as in v1/F-02.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/pipelines/eo_disposition/08_evidence.sql` | MVs T-09, T-10, T-11 |
| create | `EODISP-001/tests/integration/test_v1_f08_evidence.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| SRC-07 `consumption_mb51` | `material_key`, `plant_key`, `posting_date`, `quantity`, `debit_credit_ind_key` | — | — |
| SRC-06 `scrap_history` | `material`, `gsn_ia_request_id`, `items_no`, `plant`, `created_on`, `pstng_date`, `quantity`, `status_description`, `total_extended_cost_eur` | — | — |
| T-09 `gold_eo.fact_consumption_month` | — | `plant`, `material`, `movement_month` DATE, `plant_scope` STRING (`THIS_PLANT`/`OTHER_PLANTS`), `issued_qty` DECIMAL(38,3), `movement_count` BIGINT, audit | MV |
| T-10 `gold_eo.fact_scrap_request` | — | `plant`, `material`, `request_id`, `items_no`, `request_plant`, `created_date` DATE, `posting_date` DATE, `quantity` DECIMAL(38,6), `status`, `request_total_eur` DECIMAL(38,2), audit | MV |
| T-11 `gold_eo.dim_source_date` | — | `source_key`, `source_name`, `table_name`, `data_date` DATE, `date_basis`, audit | MV |

**Joins (this feature):** T-01 s INNER JOIN SRC-07 m ON `m.material_key = s.material` (filter `m.debit_credit_ind_key = 'H'`); T-01 s INNER JOIN SRC-06 h ON `h.material = s.material`.

#### 5. Interfaces

T-09: `movement_month = trunc(to_date(posting_date, 'dd-MMM-yy'), 'MM')`, `plant_scope = CASE WHEN CAST(plant_key AS STRING) = s.plant THEN 'THIS_PLANT' ELSE 'OTHER_PLANTS' END`, `issued_qty = SUM(ABS(quantity))`, grouped by plant, material, month, scope.
T-11 rows (exact):

| source_key | source_name | table_name | data_date | date_basis |
|---|---|---|---|---|
| `le` | LE report | `eo_disposition_poc.le_202604` | 2026-04-30 | report month April 2026 |
| `supply_demand` | Supply and demand | `eo_disposition_poc.supply_demand_202605` | 2026-05-01 | snapshot date in table comment |
| `rework_list` | Rework old-to-new list | `eo_disposition_poc.rework_old_new_part` | `MAX(date_added)` | latest pair added |
| `cm_price_list` | CM price list | `eo_disposition_poc.cm_price_list_2025` | 2025-11-04 | file date |
| `teamcenter_eol` | Teamcenter end-of-life list | `eo_disposition_poc.teamcenter_eol_parts` | 2026-05-25 | extract date |
| `scrap_history` | Scrap history | `eo_disposition_poc.scrap_history` | 2026-05-25 | extract date |
| `mb51` | Goods movements (MB51) | `eo_disposition_poc.consumption_mb51` | 2026-05-25 | extract date |
| `bom` | SAP BOM | `published_erp_sap.fact_bom` | `MAX(bom_load_date)` of T-02 | ETL load date |
| `material_plant` | SAP material master per plant | `published_erp_sap.dim_material_plant` | `MAX(material_master_date)` of T-03 | ETL load date |

#### 6. Implementation steps

1. `08_evidence.sql`: three `CREATE MATERIALIZED VIEW` statements as §4 / §5; T-11 as `UNION ALL` of nine SELECTs (constants
   as `DATE'…'`; computed dates from SRC-03, T-02, T-03 — never from `fact_bom` directly, BR-14).
2. T-10 never selects `created_by` or `pending_approver_user_id` (BR-09).
3. Expectations: T-09 `issued_qty >= 0`; T-11 `data_date IS NOT NULL ON VIOLATION FAIL UPDATE`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Part without MB51 rows | 953 parts | no T-09 rows; app shows "No goods-movement extract for this part" (R-08) |
| Unparseable posting date | text not `dd-MMM-yy` | row dropped by `movement_month IS NOT NULL` expectation (`ON VIOLATION DROP ROW`) |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/integration/test_v1_f08_evidence.py` · fixtures: `sql_rows`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F08-1 | Given T-11 | `test_f08_ac1_source_dates` | `SELECT source_key, data_date FROM {catalog}.gold_eo.dim_source_date` | 9 rows; `le` 2026-04-30, `rework_list` 2026-04-22, `bom` 2026-11-02, `material_plant` 2026-11-03 |
| AC-F08-2 | Given T-10 for 2900 / MC106S10200 | `test_f08_ac2_scrap_golden` | `WHERE material='MC106S10200'` | request `GSN0002709`, plant 2900, created 2026-05-13, qty 52, status `Pending`, total 1821729.00 |
| AC-F08-3 | Given T-10, then 73 rows and unique key | `test_f08_ac3_scrap_grain` | `SELECT COUNT(*), COUNT(DISTINCT plant, material, request_id, items_no)` | 73, 73 |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** user columns of MB51 and scrap history; use of MB51 in the rules (A.3 R3).

**How a human tests it:** query T-11 and compare the nine dates with the table comments.

---

### v1/F-09 — Create gold views with price masking (T-12…T-14)

| Field | Value |
|---|---|
| Module / layer | `sql_objects` — sql (TSD §4) |
| Type | table (views) |
| Size | S |
| Depends on / related to | v1/F-03, v1/F-04, v1/F-05 (depends on); v1/F-01 (JOB-01 task `gold_views`) |
| PRD refs | A.8 Rework and Sell back views, A.9 (BR-09) |
| TSD refs | §5.2 T-12, T-13, T-14; §8; D-08 |
| Standards applied | BR-09, skill:gops_oi_architecture §4 (gold is the interface), skill:data_engineering references/delivery-specs.md §2 |

#### 1. Context
Users read gold only. T-13 and T-14 expose the BOM and target lists; T-12 exposes CM rows with prices only for
`oi-eo-procurement` members, evaluated for the signed-in user.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-03 | v1 | depends on | T-02 columns (`plant`, `material`, `component`, `component_qty`, `component_price_lc`, `component_value_lc`, `part_price_lc`, `currency`, `share_of_part`, `component_rank`, `is_significant`) | To do |
| v1/F-04 | v1 | depends on | T-04 columns (`plant`, `material`, `price_row_no`, `mfr`, `product`, `structure`, `description`, `unit_price_2025`, `lead_time`, `stock_qty`, `sell_back_value`, `price_list_date`) | To do |
| v1/F-05 | v1 | depends on | T-05 columns (§4 of v1/F-05) | To do |
| v1/F-01 | v1 | extends | `sql/gold/views.sql` placeholder; job parameter `catalog` | To do |

**Rules carried over from those features:** none.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EODISP-001/sql/gold/views.sql` | replace placeholder with the three views |
| create | `EODISP-001/tests/integration/test_v1_f09_views.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-02, T-04, T-05 | as §2 | — | — |
| T-12 `gold_eo.fact_sell_back` | — | T-04 columns except `_run_id`, `_ingested_at`, `_source`; `unit_price_2025`, `sell_back_value` masked; plus `price_visible` BOOLEAN | view |
| T-13 `gold_eo.fact_bom_component` | — | T-02 columns without audit columns | view |
| T-14 `gold_eo.fact_rework_target` | — | T-05 columns without audit columns | view |

**Joins (this feature):** none.

#### 5. Interfaces

Views `gold_eo.fact_sell_back`, `gold_eo.fact_bom_component`, `gold_eo.fact_rework_target`; grain as their silver
source; created by JOB-01 task `gold_views` with parameter `catalog`.

| Input | Output |
|---|---|
| non-member reads 8200 rows of T-12 | `unit_price_2025` NULL, `price_visible` false |

#### 6. Implementation steps

```sql
USE CATALOG IDENTIFIER(:catalog);

CREATE OR REPLACE VIEW gold_eo.fact_sell_back
COMMENT 'CM price-list rows of in-scope parts. unit_price_2025 and sell_back_value only for oi-eo-procurement (BR-09)'
AS SELECT plant, material, price_row_no, mfr, product, structure, description, lead_time, stock_qty, price_list_date,
  CASE WHEN is_account_group_member('oi-eo-procurement') THEN unit_price_2025 END AS unit_price_2025,
  CASE WHEN is_account_group_member('oi-eo-procurement') THEN sell_back_value END AS sell_back_value,
  is_account_group_member('oi-eo-procurement') AS price_visible
FROM silver_eo.cm_price_match;

CREATE OR REPLACE VIEW gold_eo.fact_bom_component
COMMENT 'Direct components (BOM LEVEL 1) of in-scope assemblies with share of the part standard price'
AS SELECT plant, material, component, component_qty, component_price_lc, component_value_lc, part_price_lc, currency,
  share_of_part, component_rank, is_significant, bom_load_date FROM silver_eo.bom_component;

CREATE OR REPLACE VIEW gold_eo.fact_rework_target
COMMENT 'Where-used targets of the significant component, with demand, coverage and reviewed-before'
AS SELECT plant, material, component, target_material, target_component_qty, target_price_lc, share_of_target,
  demand_qty_target, has_demand, stock_qty, covers_qty, covers_all_stock, is_reviewed_before, target_rank
FROM silver_eo.rework_target;
```

Add column comments with `COMMENT ON COLUMN` is not available for views; put comments in the view column list
(`(plant COMMENT 'SAP plant code', …)`), one per column.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Reader in `oi-eo-procurement` | member | prices returned, `price_visible` true |
| Reader not a member | any other user, incl. `sp-oi-eo-poc` | prices NULL, `price_visible` false |
| Job reruns | second run | `CREATE OR REPLACE VIEW` idempotent |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/integration/test_v1_f09_views.py` · fixtures: `sql_rows` (runs as `sp-oi-eo-poc`, not a member)

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F09-1 | Given T-13, T-14, then row counts equal T-02, T-05 | `test_f09_ac1_counts_match` | `SELECT (SELECT COUNT(*) FROM gold_eo.fact_bom_component) = (SELECT COUNT(*) FROM silver_eo.bom_component)` and same for T-14 | true, true |
| AC-F09-2 | Given a non-member reader (proves BR-09) | `test_f09_ac2_price_masked` | `SELECT COUNT(*), COUNT(unit_price_2025), MAX(price_visible) FROM {catalog}.gold_eo.fact_sell_back` | n > 0, 0, false |

Integration / evaluation checks (run by a human in dev): a member of `oi-eo-procurement` runs the AC-F09-2 query and gets `COUNT(unit_price_2025)` = n.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** grants (v2/F-01); published views; column masks on silver tables.

**How a human tests it:** as yourself (not in `oi-eo-procurement`) run `SELECT * FROM sandbox_others.gold_eo.fact_sell_back LIMIT 5` and see NULL prices.

---

### v1/F-10 — Prove the worked examples and BU agreement

| Field | Value |
|---|---|
| Module / layer | `pipeline_disposition` — tests only |
| Type | test-only |
| Size | S |
| Depends on / related to | v1/F-07, v1/F-09 (depends on) |
| PRD refs | A.4 examples 1 and 2, A.7 |
| TSD refs | §14 v1 exit criteria; §18 queries |
| Standards applied | skill:data_engineering references/delivery-specs.md §4 |

#### 1. Context
The PoC passes when both worked examples give the expected result and the BU agreement share can be reported (A.7).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-07 | v1 | depends on | `gold_eo.fact_recommendation` (`recommended_route`, `rule_id`, `bu_route`, `bu_agrees`), `gold_eo.fact_worklist` | To do |
| v1/F-09 | v1 | depends on | `gold_eo.fact_rework_target` (`target_material`, `has_demand`, `is_reviewed_before`, `target_rank`) | To do |
| v1/F-02 | v1 | related | fixture `sql_rows` in `tests/integration/conftest.py` | To do |

**Rules carried over from those features:** none.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/tests/integration/test_v1_f10_worked_examples.py` | tests |
| create | `EODISP-001/sql/reports/bu_agreement.sql` | the A.7 agreement query (read by the test and by v4/F-05) |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-07, T-14 | as §2 | — | — |

`sql/reports/bu_agreement.sql`:

```sql
SELECT plant, COUNT(bu_route) AS labelled, SUM(CASE WHEN bu_agrees THEN 1 ELSE 0 END) AS agree,
  ROUND(100 * SUM(CASE WHEN bu_agrees THEN 1 ELSE 0 END) / COUNT(bu_route), 1) AS agree_pct
FROM IDENTIFIER(:catalog || '.gold_eo.fact_recommendation')
GROUP BY ROLLUP(plant);
```

**Joins (this feature):** T-07 r INNER JOIN T-14 t ON `t.plant = r.plant AND t.material = r.material` (tests of AC-F10-1/2 only).

#### 5. Interfaces

SQL file `sql/reports/bu_agreement.sql`, parameter `:catalog`; returns one row per plant and a total row.

| Input | Output |
|---|---|
| `catalog` = `sandbox_others` | total row labelled 610, agree 282, agree_pct 46.2 |

#### 6. Implementation steps

1. Write `sql/reports/bu_agreement.sql` as above.
2. In the test file, read the SQL file, execute it with `catalog` = env `CATALOG`, and assert the rows of AC-F10-3.
3. AC-F10-1 / 2 query T-07 and T-14 with the fixture `sql_rows`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Pipeline not refreshed | T-07 empty | tests fail with message "gold_eo.fact_recommendation is empty: run JOB-01" |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/integration/test_v1_f10_worked_examples.py` · fixtures: `sql_rows`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F10-1 | Given A.4 example 1, when reading T-07 and T-14 | `test_f10_ac1_worked_example_1` | `plant='8200' AND material='1240-730-01'` | `REWORK`, `R1`; targets with demand include 1265-550-01 and 1276-172-01; 1272-083-01 not among them |
| AC-F10-2 | Given A.4 example 2 | `test_f10_ac2_worked_example_2` | `material='1300-337-01'` | `REWORK`, `R1`; 1210-288-01, 1223-482-01, 1281-196-01, 1265-550-01, 1316-789-01 have `is_reviewed_before` true and `target_rank` 1–5 |
| AC-F10-3 | Given all parts, when route counts and `bu_agreement.sql` run | `test_f10_ac3_route_counts_and_bu_agreement` | query file with `catalog` | routes 16 / 30 / 369 / 548; total row: labelled 610, agree 282, agree_pct 46.2; 8200: 433 / 146; 2900: 177 / 136 |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** changing any pipeline file; tuning thresholds to make a test pass (a failing example is reported to the Planner).

**How a human tests it:** run `pytest -m integration tests/integration/test_v1_f10_worked_examples.py` with `WAREHOUSE_ID` set; all three pass.

---

## 5. Change log

| Date | Change | Features | Source (PRD / CR) | Approved by |
|---|---|---|---|---|
| 2026-12-22 | Initial set | all | PRD v3.2 | |
