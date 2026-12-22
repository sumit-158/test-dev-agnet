# Feature Set v2 — Risk Inventory Disposition Intelligence (EODISP-001) — MEs review end to end

| Field | Value |
|---|---|
| Feature set | v2 — PoC: MEs review end to end in the app |
| TSD version | TSD-EODISP-001 v1.0 |
| Source PRD(s) | PRD v3.2 FR-002, FR-003, FR-005, FR-006, FR-008, FR-009; Addendum A.2, A.6, A.8 |
| Status | Draft |
| Approved by / date | |
| Depends on sets | v1 merged |
| Context library version | 2026.12.15-1 |

## 1. What this feature set delivers

**Goal:** v2 — PoC: an ME opens the worklist, opens a part, sees the recommendation and the checks and evidence of all
four routes, records Accept / Change / Reject with a comment (kept append-only in Lakebase), and IC follows progress;
deployed to `sandbox_others` by CI.

**Builds on (already exists before this set):** T-06…T-14 in `gold_eo` (v1), PL-01 / JOB-01, bundle (v1/F-01).

**Adds:** T-15, JOB-05 `eo_setup`, `eo_core` (constants, decision rules, queries, SQL runner), APP `oi-eo`
(API-01…API-06, SCR-01…SCR-03), CI pipeline, grants.

| In scope | Out of scope (later set or never) |
|---|---|
| Lakebase decision store, UC grants, setup job | Assistant panel and chat API (v3) |
| API-01…API-06, SCR-01…SCR-03 (desktop) | Decision replica to Delta, alerts (v4) |
| CI: lint, unit tests, bundle validate, deploy `poc` | GPM routing, execution tracking (PRD, deferred) |

## 2. Set exit criteria

| ID | The set is done when… | Checked by |
|---|---|---|
| EX-v2-1 | CI deploys bundle target `poc` from `main` and the app `oi-eo` returns 200 on `GET /api/progress` | CI run + test `test_f04_ac2_deploy_smoke` |
| EX-v2-2 | Recording Accept on 8200 \| 1240-730-01 creates one row in T-15 and SCR-02 shows it in the history; SCR-03 counts 1 reviewed | manual step in v2/F-09 "How a human tests it" |
| EX-v2-3 | API-02 + API-03 for 8200 \| 1240-730-01 answer in ≤ 5 s p95 over 10 calls | test `test_f06_ac4_latency` |
| EX-v2-4 | All unit tests of v2 pass in CI | CI |

## 3. Build order

| # | Feature | Title | Module | Depends on / related to | Size | Status | PR |
|---|---|---|---|---|---|---|---|
| 1 | v2/F-01 | Create the Lakebase decision store, grants and setup job | `sql_objects` | v1/F-09 | M | To do | |
| 2 | v2/F-02 | Add core constants, decision rules, queries and SQL runner | `eo_core` | v1/F-07, v1/F-08, v1/F-09 | M | To do | |
| 3 | v2/F-03 | Create the app backend skeleton and repositories | `app_backend` | v2/F-01, v2/F-02 | M | To do | |
| 4 | v2/F-04 | Deploy the app, Lakebase and setup job with CI | `bundle` | v2/F-01, v2/F-03, v1/F-01 | M | To do | |
| 5 | v2/F-05 | Serve the worklist and progress (API-01, API-06) | `app_backend` | v2/F-03 | M | To do | |
| 6 | v2/F-06 | Serve the part review and route evidence (API-02, API-03) | `app_backend` | v2/F-03 | M | To do | |
| 7 | v2/F-07 | Record and list decisions (API-04, API-05) | `app_backend` | v2/F-03, v2/F-02 | S | To do | |
| 8 | v2/F-08 | Build the app shell and worklist screen (SCR-01) | `app_frontend` | v2/F-05 | M | To do | |
| 9 | v2/F-09 | Build the part review screen (SCR-02) | `app_frontend` | v2/F-06, v2/F-07, v2/F-08 | M | To do | |
| 10 | v2/F-10 | Build the review progress screen (SCR-03) | `app_frontend` | v2/F-05, v2/F-08 | S | To do | |

Status: To do → In progress → In review → Human testing → Done (Blocked, Dropped). Only a human sets Done.

---

## 4. Features

### v2/F-01 — Create the Lakebase decision store, grants and setup job

| Field | Value |
|---|---|
| Module / layer | `sql_objects` — sql, jobs (TSD §4) |
| Type | table |
| Size | M |
| Depends on / related to | v1/F-09 (related: gold views to grant) |
| PRD refs | FR-006, FR-008, A.6 (only write is the ME decision), PRD §9 audit |
| TSD refs | §5.2 T-15, §8, JOB-05, D-11, D-15, D-18, Q-02 |
| Standards applied | BR-12, BR-09, skill:gops_oi_architecture references/data_placement.md, references/naming.md (Lakebase, business ID) |

#### 1. Context
ME decisions are records born one at a time and changed by people: their system of record is Lakebase, insert only,
apart from the recommendation (BR-12). This feature creates the schema, table, sequence and Postgres roles, the UC
grants, and the job `eo_setup` (JOB-05) that applies both.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-09 | v1 | related | views `gold_eo.fact_sell_back`, `fact_bom_component`, `fact_rework_target` (granted here) | To do |
| v1/F-07 | v1 | related | route codes `REWORK`, `SELL_BACK_CM`, `KEEP_FUTURE_DEMAND`, `SCRAP` | To do |

**Rules carried over from those features:** route codes as in v1/F-07; `SELL_BACK_VENDOR` allowed only as a final disposition (D-15).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/sql/lakebase/001_disposition_decision.sql` | schemas `app`, `audit`; sequence; table T-15; roles |
| create | `EODISP-001/sql/grants/poc_grants.sql` | UC grants of TSD §8 |
| create | `EODISP-001/jobs/eo_setup.py` | JOB-05: applies Lakebase migrations in order and runs the grants |
| create | `EODISP-001/tests/unit/jobs/test_f01_eo_setup.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-15 `eo_application_db.audit.disposition_decision` | — | `decision_id` TEXT PK, `plant` TEXT, `material` TEXT, `recommended_disposition` TEXT, `rule_id` TEXT, `rules_version` TEXT, `recommendation_reason` TEXT, `me_decision` TEXT, `final_disposition` TEXT NULL, `selected_candidate_pn` TEXT NULL, `decision_comments` TEXT, `decided_by` TEXT, `review_started_at` TIMESTAMPTZ, `decided_at` TIMESTAMPTZ, `idempotency_key` TEXT UNIQUE | insert only (DDL here) |

**Joins (this feature):** none.

#### 5. Interfaces

```python
def apply_migrations(conn: "psycopg.Connection", folder: str, role_map: dict[str, str]) -> list[str]:
    """Run every *.sql file in folder in name order once; returns the files applied. Raises RuntimeError on SQL error."""
def run_uc_grants(statement_runner: "Callable[[str], None]", sql_text: str, catalog: str) -> int:
    """Split sql_text on ';', replace ${catalog}, run each non-empty statement; returns the count."""
```

| Input | Output |
|---|---|
| folder with `001_disposition_decision.sql`, empty table `app.schema_migration` | `["001_disposition_decision.sql"]`; second call returns `[]` |

#### 6. Implementation steps

1. `001_disposition_decision.sql`:

```sql
CREATE SCHEMA IF NOT EXISTS app;
CREATE SCHEMA IF NOT EXISTS audit;
CREATE TABLE IF NOT EXISTS app.schema_migration (file_name TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now());
CREATE SEQUENCE IF NOT EXISTS audit.decision_seq START 1;
CREATE TABLE IF NOT EXISTS audit.disposition_decision (
  decision_id TEXT PRIMARY KEY DEFAULT ('EO-' || lpad(nextval('audit.decision_seq')::text, 6, '0')),
  plant TEXT NOT NULL, material TEXT NOT NULL,
  recommended_disposition TEXT NOT NULL CHECK (recommended_disposition IN ('REWORK','SELL_BACK_CM','KEEP_FUTURE_DEMAND','SCRAP')),
  rule_id TEXT NOT NULL CHECK (rule_id IN ('R1','R2','R3','R4')), rules_version TEXT NOT NULL,
  recommendation_reason TEXT NOT NULL,
  me_decision TEXT NOT NULL CHECK (me_decision IN ('ACCEPTED','MODIFIED','REJECTED')),
  final_disposition TEXT NULL CHECK (final_disposition IN ('REWORK','SELL_BACK_CM','SELL_BACK_VENDOR','KEEP_FUTURE_DEMAND','SCRAP')),
  selected_candidate_pn TEXT NULL, decision_comments TEXT NOT NULL DEFAULT '' CHECK (length(decision_comments) <= 2000),
  decided_by TEXT NOT NULL, review_started_at TIMESTAMPTZ NULL, decided_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  idempotency_key TEXT NOT NULL UNIQUE,
  CHECK ((me_decision = 'REJECTED') = (final_disposition IS NULL))
);
CREATE INDEX IF NOT EXISTS disposition_decision_part_idx ON audit.disposition_decision (plant, material, decided_at DESC);
DO $$ BEGIN CREATE ROLE oi_eo_app NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE ROLE oi_eo_agent_read NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
DO $$ BEGIN CREATE ROLE oi_eo_ops NOLOGIN; EXCEPTION WHEN duplicate_object THEN NULL; END $$;
GRANT USAGE ON SCHEMA app, audit TO oi_eo_app, oi_eo_agent_read, oi_eo_ops;
GRANT SELECT, INSERT ON audit.disposition_decision TO oi_eo_app;
GRANT USAGE ON SEQUENCE audit.decision_seq TO oi_eo_app;
GRANT SELECT ON audit.disposition_decision TO oi_eo_agent_read, oi_eo_ops;
GRANT oi_eo_app TO "{app_role}";
```

   `{app_role}` is replaced by `apply_migrations` from `role_map["app_role"]` (the Postgres role of the app service
   principal, job parameter `app_role`). No UPDATE or DELETE is granted on T-15 to anyone (append-only, BR-12).
2. `poc_grants.sql` (statements separated by `;`):
   `GRANT USE SCHEMA, SELECT ON SCHEMA ${catalog}.gold_eo TO \`oi-eo-reviewers\``;
   `GRANT USE SCHEMA ON SCHEMA ${catalog}.silver_eo TO \`sp-oi-eo-poc\``;
   `GRANT USE SCHEMA, SELECT ON SCHEMA ${catalog}.eo_disposition_poc TO \`sp-oi-eo-poc\``.
   (SELECT on `gops_oi_dev.published_erp_sap` is prerequisite P-01, not granted here.)
3. `jobs/eo_setup.py` (Python script task): parameters `catalog`, `lakebase_instance`, `lakebase_database`, `app_role`;
   gets a Postgres OAuth credential with `WorkspaceClient().database.generate_database_credential(instance_names=[lakebase_instance])`,
   connects with `psycopg.connect(host=<instance read_write_dns>, dbname=lakebase_database, user=<current principal>, password=<token>, sslmode="require")`,
   runs `apply_migrations(conn, "sql/lakebase", {"app_role": app_role})` (records each file in `app.schema_migration`),
   then `run_uc_grants` with a runner that calls `WorkspaceClient().statement_execution.execute_statement` on
   `WAREHOUSE_ID` (job parameter `warehouse_id`).

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Migration already applied | file in `app.schema_migration` | skipped |
| SQL error in a migration | broken file | transaction rolled back, `RuntimeError("Migration 001_disposition_decision.sql failed: …")`, job fails |
| Update attempt by the app role | `UPDATE audit.disposition_decision …` | Postgres `permission denied` |
| Reject with a final disposition | insert `REJECTED`, `SCRAP` | CHECK violation |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/unit/jobs/test_f01_eo_setup.py` · fixtures: fake connection class in the test file (records executed SQL; `app.schema_migration` rows as a list)

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F01-1 | Given an empty migration log, when applied twice | `test_f01_ac1_migrations_once` | folder with `001_disposition_decision.sql`; role_map `{"app_role": "app-sp-1"}` | first call `["001_disposition_decision.sql"]`, executed SQL contains `GRANT oi_eo_app TO "app-sp-1"`; second call `[]` |
| AC-F01-2 | Given the migration text, then no UPDATE / DELETE grant exists on T-15 (proves BR-12) | `test_f01_ac2_append_only` | file text | regex `GRANT[^;]*(UPDATE|DELETE)[^;]*disposition_decision` finds nothing |
| AC-F01-3 | Given `poc_grants.sql` and catalog `sandbox_others`, when run | `test_f01_ac3_grants` | recording runner | 3 statements; first = ``GRANT USE SCHEMA, SELECT ON SCHEMA sandbox_others.gold_eo TO `oi-eo-reviewers` `` |

Integration / evaluation checks (run by a human in dev): after JOB-05 runs, `SELECT count(*) FROM audit.disposition_decision` in the Lakebase SQL editor returns 0.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** chat table (v3/F-06); writes to `eo_disposition_poc.disposition_decision`; any UPDATE path.

**How a human tests it:** run job `eo_setup` once; in the Lakebase editor insert a REJECTED row with `final_disposition` = 'SCRAP' and see the CHECK error.

---

### v2/F-02 — Add core constants, decision rules, queries and SQL runner

| Field | Value |
|---|---|
| Module / layer | `eo_core` — core |
| Type | API (library) |
| Size | M |
| Depends on / related to | v1/F-07, v1/F-08, v1/F-09 (related: gold columns) |
| PRD refs | FR-006 (accept / change / reject), A.3 (vendor sell-back only by change), A.8 |
| TSD refs | §4 `eo_core/*`, §11.1 layer rule, D-15 |
| Standards applied | BR-12, BR-15, skill:gops_oi_architecture §1 principle 4 (one core package) |

#### 1. Context
The app (v2) and the assistant tools (v3) run the same SQL and the same decision rules; they live once in `eo_core`.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-07 | v1 | related | `gold_eo.fact_worklist` columns (v1/F-07 §4) | To do |
| v1/F-06 | v1 | related | `gold_eo.fact_route_check` (`route`, `check_no`, `check_name`, `result`, `detail`) | To do |
| v1/F-08 | v1 | related | `gold_eo.fact_consumption_month`, `fact_scrap_request`, `dim_source_date` columns | To do |
| v1/F-09 | v1 | related | `gold_eo.fact_sell_back`, `fact_bom_component`, `fact_rework_target` columns | To do |

**Rules carried over from those features:** route and result codes of v1/F-06, v1/F-07.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/eo_core/__init__.py` | empty |
| create | `EODISP-001/eo_core/constants.py` | constants below |
| create | `EODISP-001/eo_core/decision_rules.py` | `validate_decision` |
| create | `EODISP-001/eo_core/queries.py` | `QUERIES` dict |
| create | `EODISP-001/eo_core/sql_runner.py` | `SqlRunner` protocol, `WarehouseSqlRunner` |
| create | `EODISP-001/tests/conftest.py` | fixture `fake_sql_runner` (TSD §12) |
| create | `EODISP-001/tests/unit/eo_core/test_f02_decision_rules.py` | tests |
| create | `EODISP-001/tests/unit/eo_core/test_f02_queries.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-06…T-14 | through `QUERIES` (below) | — | — |

**Joins (this feature):** none (each query reads one gold object).

#### 5. Interfaces

```python
# constants.py
ROUTES = ("REWORK", "SELL_BACK_CM", "KEEP_FUTURE_DEMAND", "SCRAP")
FINAL_DISPOSITIONS = ROUTES + ("SELL_BACK_VENDOR",)
ROUTE_LABELS = {"REWORK": "Rework", "SELL_BACK_CM": "Sell back to CM", "KEEP_FUTURE_DEMAND": "Keep for future demand",
                "SCRAP": "Scrap", "SELL_BACK_VENDOR": "Sell back to vendor"}
ME_DECISIONS = ("ACCEPTED", "MODIFIED", "REJECTED")
REVIEW_STATUS = {"ACCEPTED": "ACCEPTED", "MODIFIED": "CHANGED", "REJECTED": "REJECTED"}  # no decision -> "OPEN"
COMMENT_MAX = 2000
PAGE_SIZE_MAX = 200
GOLD_TIMEOUT_S = 5
MB51_WINDOW_END = "2026-06-01"    # months window ends with May 2026 (MB51 extract 2026-05-25)
PLANTS = ("8200", "2900")

# decision_rules.py
@dataclass(frozen=True)
class Decision:
    me_decision: str; final_disposition: str | None; selected_candidate_pn: str | None; decision_comments: str
def validate_decision(recommended_route: str, me_decision: str, final_disposition: str | None,
                      selected_candidate_pn: str | None, decision_comments: str,
                      targets_with_demand: set[str]) -> Decision:
    """Apply D-15. Raises ValueError with the exact messages in §7."""

# sql_runner.py
class SqlRunner(Protocol):
    def run(self, query_name: str, params: dict[str, object]) -> list[dict]: ...
class WarehouseSqlRunner:
    def __init__(self, host: str, warehouse_id: str, access_token: str, catalog: str, timeout_s: int = GOLD_TIMEOUT_S): ...
    def run(self, query_name: str, params: dict[str, object]) -> list[dict]:
        """QUERIES[query_name] with {catalog} filled; named parameters; TimeoutError after timeout_s."""
```

`QUERIES` (exact names; all `FROM {catalog}.gold_eo.<object>`; parameters `:plant`, `:material`, …):

| Name | Object | Filter / order |
|---|---|---|
| `worklist_rows` | `fact_worklist` | `(:plant IS NULL OR plant = :plant) AND (:route IS NULL OR recommended_route = :route) AND (:q IS NULL OR lower(material) LIKE concat('%', lower(:q), '%') OR lower(material_desc) LIKE concat('%', lower(:q), '%'))`; columns: v1/F-07 T-08 list |
| `part_row` | `fact_worklist` | `plant = :plant AND material = :material` |
| `route_checks` | `fact_route_check` | part; `ORDER BY CASE route WHEN 'REWORK' THEN 1 WHEN 'SELL_BACK_CM' THEN 2 WHEN 'KEEP_FUTURE_DEMAND' THEN 3 ELSE 4 END, check_no` |
| `source_dates` | `dim_source_date` | all; `ORDER BY source_key` |
| `bom_components` | `fact_bom_component` | part; `ORDER BY component_rank`; `LIMIT :limit` (10 or 10000) |
| `rework_targets` | `fact_rework_target` | part; `(:with_demand = false OR has_demand)`; `ORDER BY target_rank NULLS LAST, share_of_target DESC NULLS LAST, target_material` |
| `sell_back_rows` | `fact_sell_back` | part; `ORDER BY price_row_no` |
| `consumption_months` | `fact_consumption_month` | part; `movement_month >= add_months(DATE'2026-06-01', -:months)`; `ORDER BY movement_month, plant_scope` |
| `scrap_requests` | `fact_scrap_request` | part; `ORDER BY created_date DESC, request_id` |
| `route_totals` | `fact_worklist` | `(:plant IS NULL OR plant = :plant)`; `GROUP BY recommended_route` → `parts`, `excess_value_eur` |
| `differs_from_bu` | `fact_worklist` | `bu_agrees = false AND (:plant IS NULL OR plant = :plant)`; `ORDER BY excess_value_eur DESC LIMIT 50` |

#### 6. Implementation steps

1. Write the constants and `QUERIES` exactly as §5; every query lists its columns (no `SELECT *`).
2. `validate_decision` (D-15): strip the comment; `ACCEPTED` → final = recommended (a given final must equal it);
   `MODIFIED` → final in `FINAL_DISPOSITIONS`, ≠ recommended, comment required; `REJECTED` → final must be None,
   comment required; `selected_candidate_pn` allowed only when the final route is `REWORK` and the value is in
   `targets_with_demand`; comment ≤ `COMMENT_MAX`.
3. `WarehouseSqlRunner.run`: `databricks.sql.connect(server_hostname=host, http_path=f"/sql/1.0/warehouses/{warehouse_id}", access_token=access_token)`, `cursor.execute(QUERIES[name].format(catalog=catalog), params)`, rows as dicts; `catalog` must match `^[a-z_]+$` (else `ValueError`); `KeyError` for an unknown query name; a query longer than `timeout_s` → `cursor.cancel()` and `TimeoutError`.
4. `tests/conftest.py`: `FakeSqlRunner(rows_by_query)` returning `rows_by_query.get(name, [])` and recording `.calls`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Unknown decision | `me_decision="APPROVED"` | `ValueError("me_decision must be one of ACCEPTED, MODIFIED, REJECTED")` |
| Change to the same route | recommended `REWORK`, `MODIFIED`, final `REWORK` | `ValueError("A change must select a different route than the recommendation")` |
| Change or reject without comment | `MODIFIED`, comment `"  "` | `ValueError("A comment is required when you change or reject the recommendation")` |
| Reject with route | `REJECTED`, final `SCRAP` | `ValueError("A rejection has no final route")` |
| Target not with demand | `selected_candidate_pn="1272-083-01"` | `ValueError("Rework target 1272-083-01 is not a target with demand for this part")` |
| Comment too long | 2,001 characters | `ValueError("Comment must be at most 2000 characters")` |

#### 8. Acceptance criteria and tests

Test files: `tests/unit/eo_core/test_f02_decision_rules.py`, `test_f02_queries.py` · fixtures: `fake_sql_runner`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F02-1 | Given recommended `REWORK`, when accepted with target 1265-550-01 | `test_f02_ac1_accept_rework` | targets `{"1265-550-01","1276-172-01"}`, comment `""` | `Decision("ACCEPTED","REWORK","1265-550-01","")` |
| AC-F02-2 | Given recommended `REWORK`, when changed to `SELL_BACK_VENDOR` with comment | `test_f02_ac2_change_vendor` | comment `"Vendor accepts return"` | `Decision("MODIFIED","SELL_BACK_VENDOR",None,"Vendor accepts return")` |
| AC-F02-3 | Each edge case of §7 | `test_f02_ac3_rejects_invalid` | §7 inputs | the exact messages of §7 |
| AC-F02-4 | Given `QUERIES`, then every text has `{catalog}.gold_eo.` and no `SELECT *` | `test_f02_ac4_queries_gold_only` | `QUERIES` | 11 names; all pass |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** assistant tools and suggested questions (v3/F-03); Lakebase access (repositories, v2/F-03); queries on silver tables.

**How a human tests it:** run `pytest tests/unit/eo_core`; all pass.

---

### v2/F-03 — Create the app backend skeleton and repositories

| Field | Value |
|---|---|
| Module / layer | `app_backend` — main, config, models, repositories |
| Type | API |
| Size | M |
| Depends on / related to | v2/F-01, v2/F-02 (depends on) |
| PRD refs | A.1 (Databricks App), A.6 (5 s), PRD §9 RBAC |
| TSD refs | §3 app framework, §6.1 auth, §6.2 EXT-03, EXT-04, §10 config keys, §11.1 |
| Standards applied | BR-09, skill:gops_oi_architecture references/codebase.md, skill:ui_ux_design §10 |

#### 1. Context
The FastAPI app factory, settings, Pydantic models, the two repositories (UC as the signed-in user; Lakebase), and the
error mapping every router uses.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-02 | v2 | depends on | `eo_core.sql_runner.WarehouseSqlRunner`, `SqlRunner`; `eo_core.constants.GOLD_TIMEOUT_S` | To do |
| v2/F-01 | v2 | depends on | Lakebase `audit.disposition_decision` columns (v2/F-01 §4); role `oi_eo_app` | To do |

**Rules carried over from those features:** the user comes only from headers; no UPDATE on T-15.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/app/app.yaml` | `command: ["uvicorn", "app.backend.main:app", "--host", "0.0.0.0", "--port", "8000"]`; env from resources |
| create | `EODISP-001/app/__init__.py`, `app/backend/__init__.py` | packages |
| create | `EODISP-001/app/backend/config.py` | `Settings` |
| create | `EODISP-001/app/backend/main.py` | `create_app()`, `app`; static files; error handlers |
| create | `EODISP-001/app/backend/models.py` | Pydantic models of API-01…API-06 |
| create | `EODISP-001/app/backend/deps.py` | `current_user`, `get_sql_runner`, `get_decision_repository` |
| create | `EODISP-001/app/backend/repositories/__init__.py`, `gold_repository.py`, `decision_repository.py` | repositories |
| create | `EODISP-001/tests/unit/app/test_f03_skeleton.py` | tests |
| modify | `EODISP-001/tests/conftest.py` | add fixtures `fake_decision_store`, `client` (TSD §12) |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-15 | all (v2/F-01 §4) | all except `decision_id`, `decided_at` (defaults) | INSERT |
| T-06…T-14 | through `SqlRunner` | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

```python
class Settings(BaseSettings):   # env names = field names upper case; missing required -> app fails at start
    catalog: str; warehouse_id: str; databricks_host: str
    lakebase_instance: str = "oi-eo"; lakebase_database: str = "eo_application_db"
    pghost: str; pguser: str; pgport: int = 5432
@dataclass(frozen=True)
class User: user_id: str; access_token: str
def current_user(x_forwarded_user: str = Header(...), x_forwarded_access_token: str = Header(...)) -> User: ...
class GoldRepository:
    def __init__(self, runner: SqlRunner): ...
    def query(self, name: str, **params) -> list[dict]: ...   # maps TimeoutError -> GoldTimeout, permission text -> PermissionError
class DecisionRepository:   # psycopg_pool.ConnectionPool, min 1, max 5; password = fresh OAuth credential every 50 min
    def insert(self, row: dict) -> dict: ...                    # returns {"decision_id", "decided_at"}
    def find_by_idempotency_key(self, key: str) -> dict | None: ...
    def list_for_part(self, plant: str, material: str) -> list[dict]: ...      # newest first
    def latest_by_part(self) -> dict[tuple[str, str], dict]: ...               # DISTINCT ON (plant, material) ORDER BY decided_at DESC
```

Error mapping in `main.py` (body `{"detail": "<message>"}`): `ValueError` → 422; `LookupError` → 404; `PermissionError`
→ 403 `You do not have access to the disposition worklist. Ask Inventory Control to add you to oi-eo-reviewers.`;
`GoldTimeout` → 504 `Part data is slow to load. Try again.`; `psycopg.OperationalError` → 503 `Decisions cannot be saved right now. Try again in a minute.`

#### 6. Implementation steps

1. `config.py`, `deps.py` as §5; `get_sql_runner(user)` builds `WarehouseSqlRunner(settings.databricks_host, settings.warehouse_id, user.access_token, settings.catalog)` per request (queries run as the user, TSD §3).
2. `decision_repository.py`: SQL `INSERT INTO audit.disposition_decision (plant, material, recommended_disposition, rule_id, rules_version, recommendation_reason, me_decision, final_disposition, selected_candidate_pn, decision_comments, decided_by, review_started_at, idempotency_key) VALUES (%(plant)s, …) RETURNING decision_id, decided_at`; `latest_by_part`: `SELECT DISTINCT ON (plant, material) plant, material, me_decision, final_disposition, decided_at FROM audit.disposition_decision ORDER BY plant, material, decided_at DESC`.
3. `main.py`: `create_app()` registers routers present in `app.backend.routers` (none yet), the error handlers, and serves `app/backend/static/` at `/` with `index.html` fallback for client routes.
4. `models.py`: models used by API-01…API-06 (names: `WorklistItem`, `RouteTotal`, `WorklistSummary`, `WorklistResponse`, `PartFacts`, `RouteOutcome`, `RouteCheck`, `SourceDate`, `PartResponse`, `RouteEvidenceResponse`, `DecisionIn`, `DecisionCreated`, `DecisionItem`, `DecisionList`, `ProgressResponse`); fields = the response fields listed in v2/F-05…F-07 §5.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Missing identity header | no `X-Forwarded-User` | 401 `{"detail": "Sign in through the Databricks App."}` |
| Missing setting | no `WAREHOUSE_ID` | app start fails with `ValidationError` naming `warehouse_id` |
| UC permission denied | runner raises error text containing `PERMISSION_DENIED` | 403 with the message in §5 |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/unit/app/test_f03_skeleton.py` · fixtures: `client`, `fake_sql_runner`, `fake_decision_store`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F03-1 | Given no identity headers, when `GET /api/anything` | `test_f03_ac1_requires_identity` | client without headers | 401, message of §7 |
| AC-F03-2 | Given a runner raising `TimeoutError`, when the repository queries | `test_f03_ac2_timeout_504` | test route calling `GoldRepository.query("part_row")` | 504 `Part data is slow to load. Try again.` |
| AC-F03-3 | Given `GET /parts/8200/1240-730-01` (client route) | `test_f03_ac3_spa_fallback` | static `index.html` with text `oi-eo` | 200, body contains `oi-eo` |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** routers and services (v2/F-05…F-07); chat (v3); caching of gold data.

**How a human tests it:** run `uvicorn app.backend.main:app` locally with the settings in env and open `/`.

---

### v2/F-04 — Deploy the app, Lakebase and setup job with CI

| Field | Value |
|---|---|
| Module / layer | `bundle` — bundle |
| Type | job |
| Size | M |
| Depends on / related to | v1/F-01 (extends), v2/F-01, v2/F-03 (depends on) |
| PRD refs | A.1 (Databricks App), PRD §9 RBAC |
| TSD refs | §2.2 APP, JOB-05, §8, §10, D-17 |
| Standards applied | skill:gops_oi_architecture references/codebase.md (CI), references/ops_cost_rules.md (Lakebase scale to zero), §4 tags |

#### 1. Context
Adds the Databricks App, the Lakebase instance and database, JOB-05 and the CI pipeline, so every later feature is
deployed from `main` to `sandbox_others`.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-01 | v1 | extends | `databricks.yml` variables `catalog`, `warehouse_id`; `resources/jobs.yml` | To do |
| v2/F-01 | v2 | depends on | `jobs/eo_setup.py` parameters `catalog`, `lakebase_instance`, `lakebase_database`, `app_role`, `warehouse_id` | To do |
| v2/F-03 | v2 | depends on | `app/app.yaml`; settings `CATALOG`, `WAREHOUSE_ID`, `DATABRICKS_HOST`, `PGHOST`, `PGUSER` | To do |

**Rules carried over from those features:** tags of v1/F-01.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/resources/app.yml` | app `oi-eo` |
| create | `EODISP-001/resources/lakebase.yml` | database instance `oi-eo`, database `eo_application_db` |
| modify | `EODISP-001/resources/jobs.yml` | add job `eo_setup` (JOB-05) |
| create | `EODISP-001/azure-pipelines.yml` | CI |
| create | `EODISP-001/tests/integration/test_v2_f04_deploy.py` | smoke test |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| — | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

- `resources/app.yml`: `apps.oi_eo`: `name: oi-eo`, `source_code_path: ../app`, resources: `sql_warehouse` (id
  `${var.warehouse_id}`, permission `CAN_USE`), `database` (instance `oi-eo`, database `eo_application_db`, permission
  `CAN_CONNECT_AND_CREATE`); `user_api_scopes: ["sql"]`; permissions `CAN_USE` to group `oi-eo-reviewers`, `CAN_MANAGE`
  to `oi-eo-owners`; env `CATALOG: ${var.catalog}`, `WAREHOUSE_ID: ${var.warehouse_id}`.
- `resources/lakebase.yml`: `database_instances.oi_eo` (`name: oi-eo`, `capacity: CU_1`, `enable_pg_native_login: false`, stopped when idle per the instance setting), `database_catalogs`: none.
- JOB-05 `eo_setup`: one `spark_python_task` `python_file: ../jobs/eo_setup.py`, serverless environment with `psycopg[binary]==3.2.10`, `databricks-sdk==0.67.0`; parameters `--catalog ${var.catalog} --lakebase_instance oi-eo --lakebase_database eo_application_db --app_role ${resources.apps.oi_eo.service_principal_client_id} --warehouse_id ${var.warehouse_id}`; no schedule; tags.
- `azure-pipelines.yml`: trigger `main` and pull requests, path `EODISP-001/*`; stages: `lint` (`ruff check .`),
  `unit` (`pytest -m "not integration"`; `npm ci && npm test` in `app/frontend`), `validate` (`databricks bundle validate -t poc`);
  on `main` only: `build` (`npm run build` → copy `app/frontend/dist/` to `app/backend/static/`), `deploy`
  (`databricks bundle deploy -t poc`, `databricks bundle run eo_setup -t poc`, `databricks bundle run oi_eo -t poc`).
  Authentication: service connection with `sp-oi-eo-poc` (OAuth M2M, variables `DATABRICKS_HOST`, `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET` from the pipeline's secret variable group `oi-eo`).

#### 6. Implementation steps

1. Write the two resource files and the job as §5; tags on app, instance and job.
2. Write `azure-pipelines.yml` as §5.
3. `test_v2_f04_deploy.py` (integration): `WorkspaceClient().apps.get("oi-eo")` status `RUNNING`; `GET {app_url}/api/progress` with the CI principal's token returns 200 (after v2/F-05; before it, 404 is accepted and the test is marked `xfail` with reason "API-06 arrives in v2/F-05").

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Lakebase not allowed in workspace | P-02 open | deploy fails at `database_instances`; feature Blocked, reported to Platform Lead |
| Pull request | not `main` | no build / deploy stages |

#### 8. Acceptance criteria and tests

Test files: `tests/integration/test_v2_f04_deploy.py`; CI run · fixtures: none

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F04-1 | Given a merge to `main`, when CI runs | CI run | — | stages lint, unit, validate, build, deploy succeed |
| AC-F04-2 | Given the deployed app | `test_f04_ac2_deploy_smoke` | app `oi-eo` | status `RUNNING`; `/api/progress` 200 (after v2/F-05) |
| AC-F04-3 | Given JOB-05 ran | `test_f04_ac3_setup_ran` | run list of `eo_setup` | last run `SUCCESS` |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** targets `dev` / `prod` deployment; agent endpoint (v3/F-04); alerts (v4/F-03).

**How a human tests it:** merge to `main`; open the app URL from the Apps page; the shell loads.

---

### v2/F-05 — Serve the worklist and progress (API-01, API-06)

| Field | Value |
|---|---|
| Module / layer | `app_backend` — routers, services |
| Type | API |
| Size | M |
| Depends on / related to | v2/F-03 (depends on), v2/F-02 |
| PRD refs | FR-002, FR-009, A.2 (progress view), A.8 Worklist and Progress |
| TSD refs | §6.1 API-01, API-06, T-08, T-15 |
| Standards applied | BR-12, skill:data_engineering references/delivery-specs.md §1 (gold only) |

#### 1. Context
The worklist summary, list and filters, and the IC progress numbers, merging gold rows with the latest decision per part.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-03 | v2 | depends on | `GoldRepository.query`, `DecisionRepository.latest_by_part`, `current_user`, models `WorklistResponse`, `ProgressResponse` | To do |
| v2/F-02 | v2 | depends on | queries `worklist_rows`, `route_totals`, `differs_from_bu`; `REVIEW_STATUS`, `PAGE_SIZE_MAX`, `ROUTES` | To do |

**Rules carried over from those features:** review status `OPEN` when no decision; `CHANGED` = `MODIFIED`.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/app/backend/routers/parts.py` | `GET /api/parts` |
| create | `EODISP-001/app/backend/routers/progress.py` | `GET /api/progress` |
| create | `EODISP-001/app/backend/services/worklist_service.py` | `get_worklist` |
| create | `EODISP-001/app/backend/services/progress_service.py` | `get_progress` |
| modify | `EODISP-001/app/backend/main.py` | register the two routers |
| modify | `EODISP-001/tests/conftest.py` | add fixture `worklist_rows_10` |
| create | `EODISP-001/tests/unit/app/test_f05_worklist_progress.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-08 | T-08 columns | — | — |
| T-15 | `plant`, `material`, `me_decision`, `final_disposition`, `decided_at` | — | — |

**Joins (this feature):** in the service: T-08 rows LEFT JOIN `latest_by_part()` on (`plant`, `material`) → one item per part; no decision → `review_status = "OPEN"`.

#### 5. Interfaces

**API-01** `GET /api/parts?plant=&route=&status=&q=&sort=excess_value_eur&order=desc&page=1&page_size=50` →
`200 {summary: {total_excess_eur, parts, reviewed, by_route: [{route, parts, excess_value_eur}]}, items: [{plant, material, material_desc, stock_qty, excess_value_eur, recommended_route, rule_id, possible_routes: [..], bu_disposition, bu_route, bu_agrees, review_status}], total}`.
`summary` ignores `route`, `status` and paging (it reflects `plant` and `q` only), so the route cards keep their totals.
Errors: 422 `plant must be 8200 or 2900`, `route must be one of REWORK, SELL_BACK_CM, KEEP_FUTURE_DEMAND, SCRAP`, `status must be OPEN, ACCEPTED, CHANGED or REJECTED`, `page_size must be 1 to 200`, `sort must be material, stock_qty or excess_value_eur`.

**API-06** `GET /api/progress?plant=` → `200 {totals: {parts, reviewed, open, accepted, changed, rejected}, agreement: {labelled, agree, agree_pct}, me_differs: {from_recommendation, from_bu_label}, by_route: [{route, parts, excess_value_eur, reviewed}], differs: [{plant, material, material_desc, excess_value_eur, recommended_route, bu_route, review_status}]}`; `me_differs.from_bu_label` counts decisions whose `final_disposition` ≠ `bu_route` where both are not NULL.

| Input | Output |
|---|---|
| fixture `worklist_rows_10`, no decisions, `GET /api/parts?sort=excess_value_eur&order=desc&page_size=3` | items 1089-829-06 (SCRAP), MC106S10200 (SCRAP), MC106S10100 (SCRAP); summary parts 11 |

#### 6. Implementation steps

1. `get_worklist(runner, decisions, plant, route, status, q, sort, order, page, page_size)`: validate inputs; run
   `worklist_rows` with `plant`, `q`, `route=None` once; merge decisions; build `summary` from all merged rows;
   then filter by `route` and `status`, sort (ties by `worklist_rank`), page; `possible_routes` = routes whose
   `*_possible` flag is true, in `ROUTES` order.
2. `get_progress(runner, decisions, plant)`: `route_totals`, `differs_from_bu` (merge status), counts from the merged
   worklist rows; `agree_pct` = ROUND(100 × agree / labelled, 1).
3. Routers: only parse query params, call the service, return the model.

`worklist_rows_10` fixture (T-08 subset; `plant, material, material_desc, stock_qty, excess_value_eur, recommended_route, bu_route`):
`8200, 1089-829-06, ASSY-EMERALD G0 V6.0, 3, 1004814.28, SCRAP, KEEP_FUTURE_DEMAND` · `2900, MC106S10200, MC106S10200, 52, 1001951.08, SCRAP, SCRAP` ·
`2900, MC106S10100, MC106S10100, 52, 819777.92, SCRAP, SCRAP` · `8200, 1300-337-01, INSTL-GP 2HCL/3ETCH/1DEP/2DOP, 7, 676411.45, REWORK, REWORK` ·
`8200, 1199-933-01, ASSY-DUAL HIG P3000 VC G1 V2, 6, 638081.67, KEEP_FUTURE_DEMAND, KEEP_FUTURE_DEMAND` ·
`8200, 1239-158-01, HEATER- ALN330 ESC GEN2 IMPVT4 ASSY, 20, 594145.62, SCRAP, SELL_BACK_CM` · `8200, 1249-417-01, KIT-XP8-300/QCM PEALD GENERIC, 2, 559854.13, SCRAP, NULL` ·
`8200, 1253-174-01, ASSY-REFLECTOR UPPER ESA, 18, 462059.91, REWORK, KEEP_FUTURE_DEMAND` · `8200, 1255-146-01, QTZ PEDESTAL ATM-HT, 33, 453980.45, KEEP_FUTURE_DEMAND, KEEP_FUTURE_DEMAND` ·
`8200, 1174-943-01, GOLD - PLATING MATERIAL 99% PURE, 5.055, 440425.94, KEEP_FUTURE_DEMAND, NULL` · `8200, 1240-730-01, INSTL-GP 3HCL/3ETCH/5DEP/2DOP ES, 3, 337324.76, REWORK, REWORK`;
`bu_agrees` = `bu_route = recommended_route` (NULL when `bu_route` NULL); `worklist_rank` 1–10 in this order, 1240-730-01 rank 33.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No rows | filter `q=zzz` | 200, `items: []`, `total: 0` |
| Invalid plant | `plant=1000` | 422 `plant must be 8200 or 2900` |
| Permission | runner raises PERMISSION_DENIED | 403 (v2/F-03) |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/unit/app/test_f05_worklist_progress.py` · fixtures: `client`, `fake_sql_runner`, `fake_decision_store`, `worklist_rows_10`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F05-1 | Given 11 rows, when sorted by excess value desc, page_size 3 | `test_f05_ac1_worklist_sorted` | §5 input | §5 output; `total` 11 |
| AC-F05-2 | Given route filter `REWORK` | `test_f05_ac2_route_filter_keeps_summary` | — | items 1300-337-01, 1253-174-01, 1240-730-01; `summary.parts` 11; `by_route` REWORK parts 3 |
| AC-F05-3 | Given one ACCEPTED decision on 8200 / 1240-730-01, when `status=OPEN` | `test_f05_ac3_status_filter` | decision store with that row | `total` 10; `summary.reviewed` 1 |
| AC-F05-4 | Given the same, when `GET /api/progress` | `test_f05_ac4_progress` | — | `totals.reviewed` 1, `accepted` 1, `open` 10; `agreement.labelled` 9, `agree` 6, `agree_pct` 66.7; `differs` = 1089-829-06, 1239-158-01, 1253-174-01 |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** filters by KPU, supplier, commodity (FR-009 limited, A.2); export; trend charts.

**How a human tests it:** in the deployed app call `/api/parts?plant=2900&page_size=5` and `/api/progress`; numbers match T-08.

---

### v2/F-06 — Serve the part review and route evidence (API-02, API-03)

| Field | Value |
|---|---|
| Module / layer | `app_backend` — routers, services |
| Type | API |
| Size | M |
| Depends on / related to | v2/F-03 (depends on), v2/F-02 |
| PRD refs | FR-003, FR-005, A.6 (5 s, source dates), A.8 Part review |
| TSD refs | §6.1 API-02, API-03; T-06…T-14; D-07, D-08 |
| Standards applied | BR-09, BR-15, skill:ui_ux_design §5 review / approve |

#### 1. Context
The part page needs, in ≤ 5 s, the facts, recommendation, four outcomes, 8 checks and source dates (API-02), and the
evidence of the selected route (API-03).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-03 | v2 | depends on | `GoldRepository.query`, models `PartResponse`, `RouteEvidenceResponse` | To do |
| v2/F-02 | v2 | depends on | queries `part_row`, `route_checks`, `source_dates`, `bom_components`, `rework_targets`, `sell_back_rows`, `consumption_months`, `scrap_requests`; `ROUTE_LABELS` | To do |

**Rules carried over from those features:** gold only; prices in local currency carry their `currency`.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EODISP-001/app/backend/routers/parts.py` | add two routes |
| create | `EODISP-001/app/backend/services/part_service.py` | `get_part`, `get_route_evidence` |
| modify | `EODISP-001/tests/conftest.py` | add fixture `part_1240_730_01` |
| create | `EODISP-001/tests/unit/app/test_f06_part.py` | unit tests |
| create | `EODISP-001/tests/integration/test_v2_f06_latency.py` | latency test |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-08, T-06, T-11, T-13, T-14, T-12, T-09, T-10 | through the queries of v2/F-02 | — | — |

**Joins (this feature):** none (one query per object; the service assembles).

#### 5. Interfaces

**API-02** `GET /api/parts/{plant}/{material}` → `200 {part: {plant, material, material_desc, stock_qty, excess_value_eur, standard_price_lc, currency, standard_price_eur, procurement_type, demand_qty_plant, demand_qty_all_plants, last_consumption_month, x_plant_material_status, is_eol, kpu, vendor_desc, lead_time_days, bu_disposition, bu_route, bu_agrees}, recommendation: {route, label, rule_id, reason_text, rules_version}, outcomes: [{route, label, possible, value_eur, note}], checks: [{route, check_no, check_name, result, detail}], sources: [{source_key, source_name, data_date}]}`; `404 {"detail": "Part 8200 / X not in scope"}`.
Outcomes (A.8, D-07): REWORK `value_eur` = `rework_value_kept_eur`, note `Excess value kept, minus a rework cost that needs a supplier quote`; SELL_BACK_CM `value_eur` = NULL, note `Price-list price x stock: see Sell back` when on the list, `Not on the CM price list` otherwise (the money value is only in API-03, masked by T-12); KEEP `keep_value_held_eur`, `Excess value held`; SCRAP `scrap_writeoff_eur`, `Excess value written off`.

**API-03** `GET /api/parts/{plant}/{material}/routes/{route}?components=top10&targets=with_demand&months=12` → `200 {route, checks: [...], evidence}` with evidence per route:
REWORK `{components: [...T-13 rows], components_total: n, targets: [...T-14 rows], targets_total_all: n}`;
SELL_BACK_CM `{on_price_list: bool, rows: [...T-12 rows], price_visible: bool, price_currency_note: "Currency not stated in the CM price list"}`;
KEEP_FUTURE_DEMAND `{months: [...T-09 rows], has_extract: bool, last_consumption_month, demand_qty_plant, demand_qty_all_plants, months_of_stock}`;
SCRAP `{requests: [...T-10 rows], writeoff_eur}`. 422 for other values of `route`, `components`, `targets`, `months`.

| Input | Output |
|---|---|
| `part_1240_730_01`, API-03 `REWORK` top10 with_demand | 10 components (first `1213-418-01`, `is_significant` true), `components_total` 51, 9 targets first `1210-801-01`, `targets_total_all` 44 |

#### 6. Implementation steps

1. `get_part`: run `part_row` (empty → `LookupError("Part {plant} / {material} not in scope")`), `route_checks`, `source_dates`; for the SELL_BACK note use `sell_back_possible`.
2. `get_route_evidence`: `bom_components` with `limit` 10 / 10000 plus a count from the same call when `all`; `rework_targets` with `with_demand` true / false; `sell_back_rows`; `consumption_months` with `months` 12 / 24; `scrap_requests`.
3. Run the queries of one request concurrently (`concurrent.futures.ThreadPoolExecutor(max_workers=4)`).

Fixture `part_1240_730_01`: T-08 row (`8200, 1240-730-01, INSTL-GP 3HCL/3ETCH/5DEP/2DOP ES, stock 3, excess 337324.76, REWORK, R1, standard_price_lc 167921.010, SGD, standard_price_eur 112456.70, procurement F, lead 56, demand 0 / 0, last consumption 2025-03-01, x-plant `Pending Change (design)`, kpu EPI, bu REWORK, rework_value_kept_eur 337324.76`), its 8 T-06 rows from v1/F-06 AC-F06-3, T-13 top 2 rows of v1/F-03 §5 plus 8 rows with rank 3–10, T-14 9 with-demand rows of v1/F-05 AC-F05-2.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Unknown part | `8200/0000-000-00` | 404 `Part 8200 / 0000-000-00 not in scope` |
| Bad route | `routes/VENDOR` | 422 `route must be one of REWORK, SELL_BACK_CM, KEEP_FUTURE_DEMAND, SCRAP` |
| No MB51 extract | KEEP for 1240-730-01 | `has_extract` false, `months` [] |
| Prices masked | non-procurement user | `price_visible` false, `unit_price_2025` null |

#### 8. Acceptance criteria and tests

Test files: `tests/unit/app/test_f06_part.py`, `tests/integration/test_v2_f06_latency.py` · fixtures: `client`, `fake_sql_runner`, `part_1240_730_01`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F06-1 | Given golden example 1, when API-02 | `test_f06_ac1_part_payload` | `part_1240_730_01` | recommendation REWORK / R1; 4 outcomes, REWORK value 337324.76; 8 checks |
| AC-F06-2 | Given API-03 REWORK | `test_f06_ac2_rework_evidence` | same | §5 output |
| AC-F06-3 | Given §7 cases | `test_f06_ac3_errors` | — | 404 / 422 messages of §7 |
| AC-F06-4 | Given the deployed app, when API-02 + API-03 REWORK called 10 times | `test_f06_ac4_latency` | 8200 / 1240-730-01 | p95 ≤ 5.0 s (A.6) |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** decision history (v2/F-07); unmasking prices in code; caching.

**How a human tests it:** open `/api/parts/8200/1300-337-01/routes/REWORK` in the deployed app; the first five targets show `is_reviewed_before` true.

---

### v2/F-07 — Record and list decisions (API-04, API-05)

| Field | Value |
|---|---|
| Module / layer | `app_backend` — routers, services |
| Type | API |
| Size | S |
| Depends on / related to | v2/F-03, v2/F-02 (depends on) |
| PRD refs | FR-006, FR-008, AIR-005, A.6, A.7 (review time) |
| TSD refs | §6.1 API-04, API-05; T-15; D-11, D-15, D-18 |
| Standards applied | BR-12, skill:gops_oi_architecture references/ai_hosting.md (typed actions: user from token, idempotency key, audit) |

#### 1. Context
The only write of the product: one insert per ME decision with the recommendation it answers, the user from the
identity header, and an idempotency key.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-02 | v2 | depends on | `validate_decision`, `Decision`; queries `part_row`, `rework_targets` | To do |
| v2/F-03 | v2 | depends on | `DecisionRepository.insert`, `find_by_idempotency_key`, `list_for_part`; `current_user`; models `DecisionIn`, `DecisionCreated`, `DecisionList` | To do |

**Rules carried over from those features:** D-15 messages of v2/F-02 §7; no UPDATE.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/app/backend/routers/decisions.py` | API-04, API-05 |
| create | `EODISP-001/app/backend/services/decision_service.py` | `record_decision`, `list_decisions` |
| modify | `EODISP-001/app/backend/main.py` | register router |
| create | `EODISP-001/tests/unit/app/test_f07_decisions.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-08 | `recommended_route`, `rule_id`, `rules_version`, `reason_text` | — | — |
| T-14 | `target_material` where `has_demand` | — | — |
| T-15 | all | v2/F-03 insert columns | INSERT |

**Joins (this feature):** none.

#### 5. Interfaces

**API-04** `POST /api/parts/{plant}/{material}/decisions` body `{me_decision, final_disposition?, selected_candidate_pn?, decision_comments, review_started_at (ISO 8601), idempotency_key (UUID)}` → `201 {decision_id, decided_at}`; same `idempotency_key` again → `200` with the stored row; 422 messages of v2/F-02 §7 plus `review_started_at must not be in the future`; 404 part not in scope; 503 Lakebase down.
**API-05** `GET /api/parts/{plant}/{material}/decisions` → `200 {items: [{decision_id, me_decision, final_disposition, selected_candidate_pn, decision_comments, decided_by, decided_at, recommended_disposition, rule_id}]}` newest first.

| Input | Output |
|---|---|
| ACCEPTED, target 1265-550-01, comment "Rework into 1265-550-01, demand 11", user 1001, empty store | 201 `decision_id` `EO-000001`; stored `recommended_disposition` REWORK, `rule_id` R1, `rules_version` R2026.12-1, `decided_by` `1001` |

#### 6. Implementation steps

1. `record_decision(runner, repo, user, plant, material, body)`: existing row for `idempotency_key` → return it (200); load `part_row` (404 if empty) and `rework_targets` with `with_demand=true`; `validate_decision(...)`; insert with `decided_by = user.user_id`, recommendation fields from T-08; return 201.
2. `list_decisions` → `repo.list_for_part`.
3. Log `decision recorded decision_id=<id> route=<final>` without user id or comment.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Replay | same key twice | second call 200, one row stored |
| User in body | `decided_by` field sent | ignored (not in `DecisionIn`) |
| Lakebase down | insert raises `OperationalError` | 503, nothing stored |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/unit/app/test_f07_decisions.py` · fixtures: `client`, `fake_sql_runner`, `fake_decision_store`, `part_1240_730_01`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F07-1 | Given §5 input | `test_f07_ac1_record_accept` | — | §5 output; API-05 returns 1 item |
| AC-F07-2 | Given the same key again | `test_f07_ac2_idempotent` | key `8b4f0c1e-0000-4000-8000-000000000001` | 200; store holds 1 row |
| AC-F07-3 | Given MODIFIED to SCRAP without comment | `test_f07_ac3_change_needs_comment` | comment `""` | 422 `A comment is required when you change or reject the recommendation`; store empty |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** editing or deleting a decision; GPM approval; execution outcome (FR-007).

**How a human tests it:** in the deployed app record a decision on 1240-730-01 and read it back with API-05.

---

### v2/F-08 — Build the app shell and worklist screen (SCR-01)

| Field | Value |
|---|---|
| Module / layer | `app_frontend` — frontend |
| Type | app page |
| Size | M |
| Depends on / related to | v2/F-05 (depends on) |
| PRD refs | FR-002, FR-009, A.8 Worklist |
| TSD refs | §4 screens SCR-01; API-01 |
| Standards applied | skill:ui_ux_design §3 tokens, §4 layout, §5 list / overview, §6 states, §8 copy |

#### 1. Context
The start page: route summary cards with a small bar chart (click a route to filter, click again for all), then the
sortable, filterable list. Matches `plan/wireframe.html#SCR-01`.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-05 | v2 | depends on | `GET /api/parts` (params and response of v2/F-05 §5) | To do |
| v2/F-03 | v2 | related | static files served from `app/backend/static/` with SPA fallback | To do |

**Rules carried over from those features:** route codes and labels of `eo_core.constants.ROUTE_LABELS`; review status `OPEN` / `ACCEPTED` / `CHANGED` / `REJECTED` shown as Open / Accepted / Changed / Rejected.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/app/frontend/package.json`, `vite.config.ts`, `tsconfig.json`, `tailwind.config.js`, `postcss.config.js`, `index.html` | project (libraries of TSD §3 only) |
| create | `EODISP-001/app/frontend/src/main.tsx`, `src/App.tsx` | router: `/` SCR-01, `/parts/:plant/:material` SCR-02, `/progress` SCR-03 |
| create | `EODISP-001/app/frontend/src/index.css` | Tailwind layers, `--asm-*` tokens, classes `btn-primary`, `btn-outline`, `btn-ghost`, `card`, `chip-ok`, `chip-warn`, `chip-err`, `chip-mute` |
| create | `EODISP-001/app/frontend/src/api.ts` | typed `fetch` wrappers for API-01…API-06 |
| create | `EODISP-001/app/frontend/src/components/AppHeader.tsx`, `RouteChip.tsx`, `SourceDates.tsx`, `States.tsx` | shared parts |
| create | `EODISP-001/app/frontend/src/pages/Worklist.tsx` | SCR-01 |
| create | `EODISP-001/app/frontend/src/pages/Worklist.test.tsx` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| — (through API-01) | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

Layout (desktop 1440 × 900): header `asm.navy` 56 px "Risk inventory disposition" with tabs Worklist / Progress;
page title "Risk inventory worklist"; KPI row: "Excess value at risk" EUR total + parts, four route cards (Rework, Sell
back to CM, Keep for future demand, Scrap) with parts and EUR, "Reviewed" n of N; horizontal bar chart (inline SVG,
`asm.cyan` bars, value labels) of excess value by route; filters: Plant (All / 8200 / 2900), Route, Status, search
"Search part or description"; table columns: Plant, Part (JetBrains Mono), Description, Stock, Excess value EUR,
Recommended, Possible routes (four small chips, filled = possible), BU label + agree icon, Status chip; sortable Part,
Stock, Excess value; 50 rows per page; row click → `/parts/{plant}/{material}`. Source dates line under the title
(SourceDates). States: skeleton rows; empty "No parts match these filters. Clear filters to see all 963 parts."; error
"The worklist could not be loaded. Check your connection and try again." + Retry; 403 message of v2/F-03.

#### 6. Implementation steps

1. Build the shell and tokens: CSS variables from skill `ui_ux_design` §3 (`--asm-ink #1A1F36`, `--asm-navy #003B5C`, `--asm-blue #0E5CAD`, `--asm-cyan #00B4D8`, `--asm-mist #E6EEF5`, `--asm-paper #F7F9FC`, `--asm-line #D7DEE8`, `--asm-muted #6B7280`, `--asm-ok #10B981`, `--asm-warn #F59E0B`, `--asm-err #EF4444`) mapped in `tailwind.config.js` as `asm.*`.
2. `Worklist.tsx`: state from URL query (`plant`, `route`, `status`, `q`, `sort`, `order`, `page`); clicking a route card or bar sets `route`, clicking the active one clears it; search debounced 300 ms.
3. Route chip colours: Rework `asm.blue` tint, Sell back `asm.cyan` tint, Keep `asm.ok` tint (emerald-700 text), Scrap `asm.err` tint (red-700 text), always with the route word.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Empty result | `q=zzz` | empty state text of §5 with "Clear filters" button |
| API 403 | — | permission message, no table |
| Long description | 60 characters | truncated with `title` tooltip |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/app/frontend/src/pages/Worklist.test.tsx` · fixtures: mocked `fetch` returning v2/F-05 AC-F05-1 / AC-F05-2 payloads

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F08-1 | Given the 11-row payload, when rendered | `test_f08_ac1_renders_cards_and_rows` | AC-F05-1 payload with page_size 50 | 4 route cards; first row part `1089-829-06`, excess `1,004,814` |
| AC-F08-2 | Given the page, when the Rework card is clicked twice | `test_f08_ac2_route_toggle` | — | first fetch has `route=REWORK`, second has no `route` |
| AC-F08-3 | Given an empty payload | `test_f08_ac3_empty_state` | `{items: [], total: 0}` | text "No parts match these filters. Clear filters to see all 963 parts." |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** assistant panel (v3/F-08); tablet layout (PRD names no device); export; bulk actions.

**How a human tests it:** open the app; click "Scrap" card — list shows Scrap parts only; click again — all parts.

---

### v2/F-09 — Build the part review screen (SCR-02)

| Field | Value |
|---|---|
| Module / layer | `app_frontend` — frontend |
| Type | app page |
| Size | M |
| Depends on / related to | v2/F-06, v2/F-07 (depends on), v2/F-08 (extends shell) |
| PRD refs | FR-003…FR-006, FR-008, AIR-005, A.8 Part review, A.7 (review time) |
| TSD refs | §4 screens SCR-02; API-02…API-05; D-15, D-18 |
| Standards applied | BR-09, skill:ui_ux_design §5 review / approve, §6, §7 (one bold element: the decision panel), §8 |

#### 1. Context
The review page: recommendation with rule and reason next to the BU label, four outcome cards (click opens that
route's analysis), key facts, the route view with its checks and data, and a sticky decision panel with history.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-06 | v2 | depends on | API-02, API-03 (v2/F-06 §5) | To do |
| v2/F-07 | v2 | depends on | API-04, API-05 (v2/F-07 §5); 422 messages of v2/F-02 §7 | To do |
| v2/F-08 | v2 | extends | `App.tsx` route `/parts/:plant/:material`; `api.ts`; `AppHeader`, `RouteChip`, `SourceDates`, `States` | To do |

**Rules carried over from those features:** route labels; status chips; tokens.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/app/frontend/src/pages/PartReview.tsx` | SCR-02 |
| create | `EODISP-001/app/frontend/src/components/RouteViews.tsx` | Rework / Sell back / Keep / Scrap views |
| create | `EODISP-001/app/frontend/src/components/DecisionPanel.tsx` | decision form + history |
| modify | `EODISP-001/app/frontend/src/api.ts` | add API-02…API-05 wrappers |
| create | `EODISP-001/app/frontend/src/pages/PartReview.test.tsx` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| — (through API-02…API-05) | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

Layout: breadcrumb "Worklist / 8200 / 1240-730-01"; header with part (mono), description, plant, status chip; left
column (2/3): recommendation card ("Recommended: Rework · R1" + reason; "BU label: Rework — agrees"); outcome cards
(4, selected = recommended, each with EUR value or note); key facts grid (stock, excess value, standard price local and
EUR, procurement type, demand this plant / all plants, last consumption, cross-plant status, end-of-life, KPU,
supplier, lead time); tabs Rework / Sell back / Keep / Scrap with check list (PASS = check icon + "Pass", FAIL = cross +
"Fail", NOT_REACHED = dash + "Not reached") and data: Rework → components table (top 10, "Show all 51") with significant
row highlighted `asm.mist` + "Significant" chip, targets table with switch "With demand (9) / All (44)", columns Target,
Demand, Covers our stock ("All 3" / "1 of 3"), Share of target price, Reviewed before; Sell back → rows or "Not on the CM
price list"; price cells "Restricted" when `price_visible` false; Keep → monthly table this plant / other plants with
12 / 24 switch, totals, last consumption, demand, months of stock, or "No goods-movement extract for this part";
Scrap → requests table and "Written off: EUR …". Right column (1/3, sticky): decision panel — radio Accept / Change /
Reject; Change shows a route select (5 final dispositions minus the recommended); Rework target select (targets with
demand) when the final route is Rework; comment (required for Change / Reject, counter 2000); primary button
"Record decision"; success toast "Decision recorded"; history list under it. `review_started_at` = time the page
loaded; `idempotency_key` = `crypto.randomUUID()` per submit attempt.

#### 6. Implementation steps

1. Fetch API-02 and API-03 for the recommended route in parallel; switching tabs fetches that route once and caches it in component state.
2. Decision panel validation mirrors D-15 messages client-side; the server answer (422 text) is shown under the field.
3. Disable "Record decision" while submitting; on 503 keep the form and show "Decisions cannot be saved right now. Try again in a minute."

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Unknown part | 404 | "This part is not in the PoC scope." + link back to worklist |
| Change without comment | — | inline "A comment is required when you change or reject the recommendation"; no request |
| Lakebase down | 503 | message above; input kept |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/app/frontend/src/pages/PartReview.test.tsx` · fixtures: mocked `fetch` with the v2/F-06 `part_1240_730_01` payloads

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F09-1 | Given golden example 1 | `test_f09_ac1_recommendation_and_routes` | API-02 payload | text "Recommended: Rework · R1"; 4 outcome cards; Rework tab shows `1213-418-01` with "Significant" |
| AC-F09-2 | Given Accept with target 1265-550-01 | `test_f09_ac2_record_accept` | — | POST body `me_decision` ACCEPTED, `selected_candidate_pn` 1265-550-01, has `review_started_at` and `idempotency_key`; toast "Decision recorded" |
| AC-F09-3 | Given Change without comment | `test_f09_ac3_change_requires_comment` | — | no POST; inline message of §7 |
| AC-F09-4 | Given `price_visible` false on Sell back | `test_f09_ac4_price_restricted` | API-03 SELL_BACK_CM payload with 1 row, price null | cell text "Restricted" |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** assistant panel (v3/F-08); editing past decisions; rework cost entry.

**How a human tests it:** open 8200 / 1240-730-01, check the Rework tab, accept with target 1265-550-01; the history shows the new decision.

---

### v2/F-10 — Build the review progress screen (SCR-03)

| Field | Value |
|---|---|
| Module / layer | `app_frontend` — frontend |
| Type | app page |
| Size | S |
| Depends on / related to | v2/F-05 (depends on), v2/F-08 (extends shell) |
| PRD refs | A.2 (progress view), A.7 (BU agreement), A.8 Progress |
| TSD refs | §4 screens SCR-03; API-06 |
| Standards applied | skill:ui_ux_design §5 overview, §6, §8 |

#### 1. Context
IC sees reviewed and open parts, ME changes and rejections, agreement with the BU label, value by route, and the parts
whose recommendation differs from the BU label (click opens SCR-02).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-05 | v2 | depends on | `GET /api/progress` (v2/F-05 §5) | To do |
| v2/F-08 | v2 | extends | route `/progress`, `api.ts`, `AppHeader`, `RouteChip`, `States` | To do |

**Rules carried over from those features:** none.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/app/frontend/src/pages/Progress.tsx` | SCR-03 |
| modify | `EODISP-001/app/frontend/src/api.ts` | add API-06 wrapper |
| create | `EODISP-001/app/frontend/src/pages/Progress.test.tsx` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| — (through API-06) | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

KPI row: Reviewed n of N (progress bar blue-to-cyan), Open, Accepted, Changed, Rejected; "Agreement with BU label":
agree of labelled (pct); "ME decision differs from recommendation": n; "ME decision differs from BU label": n; table
"Excess value by route" (route, parts, EUR, reviewed); table "Recommendation differs from BU label" (plant, part,
description, excess EUR, recommended, BU label, status) — row click → SCR-02; plant filter All / 8200 / 2900.

#### 6. Implementation steps

1. Fetch API-06 on load and on plant change; render as §5; numbers with tabular figures, right-aligned.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No decisions yet | reviewed 0 | KPI "0 of 963"; text "No parts reviewed yet." under the KPIs |
| API error | 500 | "Progress could not be loaded. Try again." + Retry |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/app/frontend/src/pages/Progress.test.tsx` · fixtures: mocked `fetch` with the v2/F-05 AC-F05-4 payload

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F10-1 | Given the payload | `test_f10_ac1_kpis` | AC-F05-4 payload | "1 of 11" reviewed; agreement "6 of 9 (66.7%)" |
| AC-F10-2 | Given the differs table, when row 1089-829-06 is clicked | `test_f10_ac2_open_part` | — | navigates to `/parts/8200/1089-829-06` |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** E&O trend charts (FR-010 deferred); review-time report (v4/F-05).

**How a human tests it:** after recording a decision on SCR-02, open Progress; "Reviewed" shows 1.

---

## 5. Change log

| Date | Change | Features | Source (PRD / CR) | Approved by |
|---|---|---|---|---|
| 2026-12-22 | Initial set | all | PRD v3.2 | |
