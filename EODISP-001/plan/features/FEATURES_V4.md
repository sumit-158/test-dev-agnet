# Feature Set v4 — Risk Inventory Disposition Intelligence (EODISP-001) — PoC operations and report

| Field | Value |
|---|---|
| Feature set | v4 — PoC: operated and measured |
| TSD version | TSD-EODISP-001 v1.0 |
| Source PRD(s) | PRD v3.2 §9 (security, audit), A.6, A.7 (review time), B.6 (trace retention), B.7 (cost), B.8 (usage with MEs) |
| Status | Draft |
| Approved by / date | |
| Depends on sets | v3 merged |
| Context library version | 2026.12.15-1 |

## 1. What this feature set delivers

**Goal:** v4 — PoC: decisions and chat usage are copied to the Lakehouse within 15 minutes, every job writes a run
log, alerts fire on failures, errors and cost, old chat turns and traces are deleted after 90 days, the PoC report
gives review time per part and assistant use, and a runbook exists.

**Builds on (already exists before this set):** T-15, T-16, AG-01, JOB-01, JOB-03, JOB-05, APP (v1–v3).

**Adds:** T-17, T-19, T-20, T-21; `eo_core/run_log.py`; JOB-02, JOB-04; production trace scoring; PoC report and
alert queries; alert, schedule and tag resources; `RUNBOOK.md`.

| In scope | Out of scope (later set or never) |
|---|---|
| Replica, run log, alerts, retention, report, runbook | Prod deployment, SLAs, support hand-over (Prod stage) |
| Trace scoring on a weekly sample | Loading the PoC uploads into `bronze_files_*` (MVP) |

## 2. Set exit criteria

| ID | The set is done when… | Checked by |
|---|---|---|
| EX-v4-1 | A decision recorded on SCR-02 appears in `silver_eo.disposition_decision` within 15 minutes in working hours | test `test_f03_ac3_lag` |
| EX-v4-2 | A forced JOB-02 failure sends the alert e-mail to `oi-eo-owners` | manual step v4/F-07 |
| EX-v4-3 | `sql/reports/poc_report.sql` returns review time per part and assistant use for the test decisions | test `test_f06_ac1_report` |
| EX-v4-4 | `RUNBOOK.md` exists with the sections of v4/F-08 | review in the pull request |

## 3. Build order

| # | Feature | Title | Module | Depends on / related to | Size | Status | PR |
|---|---|---|---|---|---|---|---|
| 1 | v4/F-01 | Create replica and run-log tables (T-17, T-19…T-21) | `sql_objects` | v2/F-01 | S | To do | |
| 2 | v4/F-02 | Add the run-log writer | `eo_core` | v4/F-01 | S | To do | |
| 3 | v4/F-03 | Copy decisions and chat usage to the Lakehouse (JOB-02) | `ops` | v4/F-01, v4/F-02 | M | To do | |
| 4 | v4/F-04 | Delete chat turns and traces after 90 days (JOB-04) | `ops` | v4/F-02, v3/F-07 | S | To do | |
| 5 | v4/F-05 | Score a weekly sample of production traces | `eval_chat` | v3/F-06, v4/F-02 | S | To do | |
| 6 | v4/F-06 | Write the PoC report and alert queries | `sql_objects` | v4/F-03, v1/F-10 | M | To do | |
| 7 | v4/F-07 | Deploy jobs, schedules and alerts | `bundle` | v4/F-03…F-06 | M | To do | |
| 8 | v4/F-08 | Write the runbook | `ops` (docs) | v4/F-07 | S | To do | |

---

## 4. Features

### v4/F-01 — Create replica and run-log tables (T-17, T-19…T-21)

| Field | Value |
|---|---|
| Module / layer | `sql_objects` — sql, jobs |
| Type | table |
| Size | S |
| Depends on / related to | v2/F-01 (extends `eo_setup`) |
| PRD refs | FR-008 (history), A.7, B.8 |
| TSD refs | §5.2 T-17, T-19, T-20, T-21; §13 |
| Standards applied | skill:gops_oi_architecture references/data_placement.md (Lakebase → silver within 15 min), references/ops_cost_rules.md (run / item), skill:data_engineering §6 (audit columns, comments, clustering) |

#### 1. Context
Delta tables for the decision replica, chat usage without text, and run status, created by `eo_setup` from SQL files.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-01 | v2 | extends | `jobs/eo_setup.py` (`run_uc_grants` runner); T-15 columns | To do |
| v3/F-07 | v3 | related | T-16 columns | To do |

**Rules carried over from those features:** statements separated by `;`, `${catalog}` replaced.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/sql/silver/001_replica.sql` | T-17, T-21 |
| create | `EODISP-001/sql/configops/001_run_item.sql` | T-19, T-20 |
| modify | `EODISP-001/jobs/eo_setup.py` | run `sql/silver/*.sql` and `sql/configops/*.sql` (name order) before the grants |
| create | `EODISP-001/tests/unit/jobs/test_v4_f01_ddl.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-17 `silver_eo.disposition_decision` | — | T-15 columns (same names and order) + `_run_id`, `_ingested_at`, `_source`; `CLUSTER BY (plant, material)` | DDL |
| T-21 `silver_eo.chat_usage` | — | `turn_id` BIGINT, `conversation_id`, `user_id`, `role`, `plant`, `material`, `tool_calls` INT, `input_tokens` INT, `output_tokens` INT, `latency_ms` INT, `status`, `created_at` TIMESTAMP, audit (no `content`) | DDL |
| T-19 `configops_eo.run` | — | `run_id` STRING, `job_name` STRING, `started_at`, `ended_at` TIMESTAMP, `status` (`RUNNING`/`SUCCESS`/`FAILED`), `items_ok` INT, `items_failed` INT, `error` STRING, `watermark` TIMESTAMP | DDL |
| T-20 `configops_eo.item` | — | `run_id`, `item_key` STRING, `status`, `error`, `duration_ms` INT, `logged_at` TIMESTAMP | DDL |

**Joins (this feature):** none.

#### 5. Interfaces

No functions added beyond the file order in step 2.

| Input | Output |
|---|---|
| empty catalog schemas | four tables created; second run creates nothing |

#### 6. Implementation steps

1. `CREATE TABLE IF NOT EXISTS ${catalog}.<schema>.<table> (…) COMMENT '…' TBLPROPERTIES ('delta.enableRowTracking' = 'true')` for each table, column comments inline; never `CREATE OR REPLACE`.
2. `eo_setup.py`: after Lakebase migrations, run each `sql/silver/*.sql` and `sql/configops/*.sql` file with `run_uc_grants` (same splitter), then `sql/grants/poc_grants.sql`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Table exists | rerun | `IF NOT EXISTS`, no change |
| SQL error | broken file | job fails with the file name |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/unit/jobs/test_v4_f01_ddl.py` · fixtures: recording statement runner

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F01-1 | Given the files, when `eo_setup` runs with catalog `sandbox_others` | `test_f01_ac1_order` | recording runner | statements for `silver_eo.disposition_decision`, `silver_eo.chat_usage`, `configops_eo.item`, `configops_eo.run` (name order), then 3 grants |
| AC-F01-2 | Given T-21 DDL | `test_f01_ac2_no_text` | file | no column named `content` |
| AC-F01-3 | Given all DDL | `test_f01_ac3_no_replace` | files | no `CREATE OR REPLACE` |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** grants to `oi-eo-reviewers` on silver (none); chat text in Delta.

**How a human tests it:** run `eo_setup`; `SHOW TABLES IN sandbox_others.configops_eo` lists `run`, `item`.

---

### v4/F-02 — Add the run-log writer

| Field | Value |
|---|---|
| Module / layer | `eo_core` — core |
| Type | API (library) |
| Size | S |
| Depends on / related to | v4/F-01 (depends on) |
| PRD refs | A.6 (preparation time per part), §9 audit |
| TSD refs | §5.2 T-19, T-20; §13 |
| Standards applied | skill:gops_oi_architecture references/ops_cost_rules.md |

#### 1. Context
JOB-02, JOB-03 and JOB-04 record one run row and one row per item with status, error and timings.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v4/F-01 | v4 | depends on | T-19, T-20 columns | To do |
| v2/F-02 | v2 | related | `eo_core` package | To do |

**Rules carried over from those features:** none.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/eo_core/run_log.py` | `RunLog` |
| create | `EODISP-001/tests/unit/eo_core/test_v4_f02_run_log.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-19 | `job_name`, `status`, `watermark`, `ended_at` | all | INSERT then MERGE on `run_id` |
| T-20 | — | all | INSERT |

**Joins (this feature):** none.

#### 5. Interfaces

```python
class RunLog:
    def __init__(self, execute: Callable[[str, dict], list[dict]], catalog: str, job_name: str): ...
    def start(self) -> str: ...                                   # run_id = f"{job_name}-{utc yyyyMMddHHmmss}"
    def item(self, item_key: str, status: str, error: str | None, duration_ms: int) -> None: ...
    def finish(self, status: str, watermark: datetime | None, error: str | None = None) -> None: ...
    def last_watermark(self) -> datetime | None: ...              # latest SUCCESS run of job_name
```

| Input | Output |
|---|---|
| start → 2 items ok → finish SUCCESS with watermark 2026-12-22T10:00Z | T-19 row `items_ok` 2, `items_failed` 0, `status` SUCCESS; `last_watermark()` = 2026-12-22T10:00Z |

#### 6. Implementation steps

1. Parametrised SQL via `execute(sql, params)`; no f-strings for values.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No previous run | first run | `last_watermark()` None |
| Status not allowed | `"DONE"` | `ValueError("status must be RUNNING, SUCCESS or FAILED")` |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/unit/eo_core/test_v4_f02_run_log.py` · fixtures: in-memory `execute`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F02-1 | Given §5 input | `test_f02_ac1_run_cycle` | — | §5 output |
| AC-F02-2 | Given status DONE | `test_f02_ac2_invalid_status` | — | `ValueError` message of §7 |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** pipeline PL-01 logging (its event log is used).

**How a human tests it:** `pytest tests/unit/eo_core/test_v4_f02_run_log.py`.

---

### v4/F-03 — Copy decisions and chat usage to the Lakehouse (JOB-02)

| Field | Value |
|---|---|
| Module / layer | `ops` — jobs |
| Type | job |
| Size | M |
| Depends on / related to | v4/F-01, v4/F-02 (depends on) |
| PRD refs | FR-008, A.7, B.8 |
| TSD refs | §2.2 JOB-02; §5.2 T-15, T-16, T-17, T-21; §8 role `oi_eo_ops` |
| Standards applied | BR-12, skill:gops_oi_architecture references/data_placement.md (copy job incremental on a timestamp), skill:data_engineering §5 (MERGE with dedup) |

#### 1. Context
A small Python job copies new rows of T-15 and T-16 (metadata only) since the last watermark into Delta, so the PoC
report and cost alerts can run in SQL.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v4/F-01 | v4 | depends on | T-17, T-21 | To do |
| v4/F-02 | v4 | depends on | `RunLog` | To do |
| v2/F-01 | v2 | related | T-15; role `oi_eo_ops`; Lakebase credential pattern of `jobs/eo_setup.py` | To do |
| v3/F-07 | v3 | related | T-16 columns | To do |

**Rules carried over from those features:** append-only source; never update T-15.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/jobs/eo_decision_sync.py` | JOB-02 |
| create | `EODISP-001/tests/unit/jobs/test_v4_f03_sync.py` | unit tests |
| create | `EODISP-001/tests/integration/test_v4_f03_lag.py` | lag test |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-15 | all, `WHERE decided_at > :watermark - interval '5 minutes'` | — | — |
| T-16 | all except `content`, `WHERE created_at > :watermark - interval '5 minutes'` | — | — |
| T-17 | — | all | MERGE on `decision_id` (insert only when not matched) |
| T-21 | — | all | MERGE on `turn_id` (insert only when not matched) |

**Joins (this feature):** none.

#### 5. Interfaces

Parameters: `--catalog`, `--lakebase_instance oi-eo`, `--lakebase_database eo_application_db`. Rows go to Delta with
`spark.createDataFrame` (≤ 5,000 rows per run: plain-Python reading is safe at this size, TSD §3) and
`MERGE INTO ${catalog}.silver_eo.disposition_decision t USING src s ON t.decision_id = s.decision_id WHEN NOT MATCHED THEN INSERT *`;
same for T-21 on `turn_id`. Watermark = MAX(`decided_at`, `created_at`) copied; the 5-minute overlap is safe because of the MERGE.

| Input | Output |
|---|---|
| T-15 rows EO-000001, EO-000002; watermark None | T-17 has 2 rows; T-19 SUCCESS with watermark = latest `decided_at` |

#### 6. Implementation steps

1. `RunLog.start()`; read watermark; read Lakebase rows as role `oi_eo_ops`; MERGE; `RunLog.item("decisions", "SUCCESS", None, ms)` and `item("chat_usage", …)`; `finish("SUCCESS", watermark)`; on any exception `finish("FAILED", None, str(e))` and re-raise.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Nothing new | no rows | SUCCESS, 0 items, watermark unchanged |
| Same row twice (overlap) | EO-000002 again | MERGE inserts nothing |
| Lakebase down | connect error | FAILED, job e-mail |

#### 8. Acceptance criteria and tests

Test files: `tests/unit/jobs/test_v4_f03_sync.py`, `tests/integration/test_v4_f03_lag.py` · fixtures: fake Lakebase reader, recording `execute`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F03-1 | Given §5 input | `test_f03_ac1_first_copy` | 2 decisions | §5 output |
| AC-F03-2 | Given a rerun with an overlap row | `test_f03_ac2_idempotent` | EO-000002 again | T-17 count stays 2 |
| AC-F03-3 | Given a decision recorded in the deployed app at time t | `test_f03_ac3_lag` | 8200 / 1240-730-01 | row in T-17 before t + 15 min (JOB-02 every 15 min in working hours) |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** chat text in Delta; deletes in T-17; Lakebase synced tables.

**How a human tests it:** record a decision; run JOB-02; `SELECT * FROM sandbox_others.silver_eo.disposition_decision ORDER BY decided_at DESC LIMIT 1`.

---

### v4/F-04 — Delete chat turns and traces after 90 days (JOB-04)

| Field | Value |
|---|---|
| Module / layer | `ops` — jobs |
| Type | job |
| Size | S |
| Depends on / related to | v4/F-02 (depends on), v3/F-07 (T-16) |
| PRD refs | B.6 (traces kept for the PoC period) |
| TSD refs | JOB-04; D-13; §8 role `oi_eo_ops` |
| Standards applied | BR-10, skill:ai_agents §5 (tracing) |

#### 1. Context
Chat text and traces are kept 90 days (D-13). JOB-04 deletes older T-16 turns and MLflow traces of `/Shared/oi/eo/chat`.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v4/F-02 | v4 | depends on | `RunLog` | To do |
| v3/F-07 | v3 | related | T-16 `created_at`; role `oi_eo_ops` (`DELETE`) | To do |

**Rules carried over from those features:** none.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/jobs/eo_chat_retention.py` | JOB-04 |
| create | `EODISP-001/tests/unit/jobs/test_v4_f04_retention.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-16 | `created_at` | — | `DELETE FROM app.chat_turn WHERE created_at < now() - interval '90 days'` |

**Joins (this feature):** none.

#### 5. Interfaces

Constant `RETENTION_DAYS = 90`. Traces: `mlflow.delete_traces(experiment_id=<id of /Shared/oi/eo/chat>, max_timestamp_millis=<now − 90 days>)`.

| Input | Output |
|---|---|
| turns aged 91 and 10 days | 1 deleted; T-19 item `chat_turn` SUCCESS |

#### 6. Implementation steps

1. RunLog start; delete turns; delete traces; items for both; finish.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Nothing old | — | SUCCESS, 0 deleted |
| Experiment missing | — | FAILED with "Experiment /Shared/oi/eo/chat not found" |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/unit/jobs/test_v4_f04_retention.py` · fixtures: fake connection, fake mlflow

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F04-1 | Given §5 input | `test_f04_ac1_deletes_old` | 2 turns | §5 output; `delete_traces` called with 90-day cutoff |
| AC-F04-2 | Given the script text, then T-15 is never touched | `test_f04_ac2_decisions_untouched` | source text | no `disposition_decision` |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** deleting decisions; deleting T-21 metadata (kept for the PoC report).

**How a human tests it:** run JOB-04 once; T-19 shows a SUCCESS row for `eo_chat_retention`.

---

### v4/F-05 — Score a weekly sample of production traces

| Field | Value |
|---|---|
| Module / layer | `eval_chat` — eval |
| Type | evaluation set (monitoring) |
| Size | S |
| Depends on / related to | v3/F-06 (extends), v4/F-02 |
| PRD refs | B.8 |
| TSD refs | §13; JOB-03 |
| Standards applied | skill:ai_agents references/eval-and-ops.md §5 (same scorers on production traces) |

#### 1. Context
The same code scorers run weekly on up to 50 production traces of the past 7 days; results go to the experiment and T-19.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v3/F-06 | v3 | extends | `eval/chat/scorers.py` (`no_invented_part_numbers`, `tool_call_limit`, `sources_cited`), `run_eval.py` | To do |
| v4/F-02 | v4 | depends on | `RunLog` | To do |

**Rules carried over from those features:** no expectations exist for production traces: only scorers that need none run.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EODISP-001/eval/chat/run_eval.py` | add `--mode production --sample 50 --days 7` |
| create | `EODISP-001/tests/unit/eval/test_v4_f05_production.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| traces in `/Shared/oi/eo/chat` | request, response, tool spans | — | — |
| T-19 | — | one row `eo_chat_eval` | INSERT |

**Joins (this feature):** none.

#### 5. Interfaces

Production mode scorers: `no_invented_part_numbers`, `tool_call_limit`, and "answer cites a gold table" (`gold_eo.` appears). Exit 1 when `no_invented_part_numbers` < 1.00 (alert by job e-mail).

| Input | Output |
|---|---|
| 3 traces, one answer naming a part absent from its tool results | invented rate 0.33 → exit 1 |

#### 6. Implementation steps

1. `mlflow.search_traces(experiment_ids=[…], filter_string="timestamp_ms > <now − 7 days>", max_results=50)`; `mlflow.genai.evaluate(data=traces, scorers=[…])`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No traces | quiet week | SUCCESS with 0 items |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/unit/eval/test_v4_f05_production.py` · fixtures: 3 literal traces

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F05-1 | Given §5 input | `test_f05_ac1_flags_invented` | §5 | exit code 1 |
| AC-F05-2 | Given 0 traces | `test_f05_ac2_empty_week` | — | exit 0; T-19 `items_ok` 0 |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** LLM judges on production traces; user feedback buttons.

**How a human tests it:** run JOB-03 with `--mode production`; open the run in `/Shared/oi/eo/chat`.

---

### v4/F-06 — Write the PoC report and alert queries

| Field | Value |
|---|---|
| Module / layer | `sql_objects` — sql |
| Type | table (queries) |
| Size | M |
| Depends on / related to | v4/F-03 (depends on), v1/F-10 (related: `bu_agreement.sql`) |
| PRD refs | A.7 (all four criteria), B.7 (cost), B.8 (assistant use, review time with and without) |
| TSD refs | §5.2 T-08, T-17, T-19, T-21; §13 alerts; D-10, D-18 |
| Standards applied | skill:data_engineering references/delivery-specs.md §4 |

#### 1. Context
SQL files the PoC owner runs for the report, and the queries behind the SQL alerts.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v4/F-03 | v4 | depends on | T-17 (`plant`, `material`, `decided_by`, `review_started_at`, `decided_at`, `me_decision`), T-21 (`user_id`, `plant`, `material`, `role`, `created_at`, `input_tokens`, `output_tokens`, `status`) | To do |
| v1/F-10 | v1 | related | `sql/reports/bu_agreement.sql` | To do |
| v4/F-02 | v4 | related | T-19 (`job_name`, `status`, `ended_at`) | To do |

**Rules carried over from those features:** user ids only, no names (D-11).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/sql/reports/poc_report.sql` | four result sets of §5 |
| create | `EODISP-001/sql/alerts/token_usage.sql` | daily tokens vs cap |
| create | `EODISP-001/sql/alerts/sync_lag.sql` | JOB-02 freshness |
| create | `EODISP-001/sql/alerts/gateway_errors.sql` | gateway error rate |
| create | `EODISP-001/tests/integration/test_v4_f06_report.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-08, T-17, T-21, T-19, `` `oi-eo-llm-chat_payload` `` (`status_code`, `request_time`) | as §2 | — | — |

**Joins (this feature):** first decision per part (T-17, `ROW_NUMBER() OVER (PARTITION BY plant, material ORDER BY decided_at) = 1`) LEFT JOIN T-21 user turns ON `u.plant = d.plant AND u.material = d.material AND u.user_id = d.decided_by AND u.created_at BETWEEN d.review_started_at AND d.decided_at AND u.role = 'user'` → one row per reviewed part with `used_assistant` flag.

#### 5. Interfaces

`poc_report.sql` result sets (parameter `:catalog`):
1. Coverage: `SELECT COUNT(*) parts, COUNT(reason_text) with_reason FROM fact_worklist` (A.7: expect 963 / 963).
2. Review time: per `decided_by` and overall: parts reviewed, median and p90 of minutes `(decided_at − review_started_at)`, split by `used_assistant` (A.7, B.8; target about 5 minutes).
3. Assistant use: turns per user per day, share of reviewed parts with ≥ 1 question.
4. BU agreement: the rows of `bu_agreement.sql`.
Alerts: `token_usage.sql` returns `pct_of_cap` = 100 × SUM(tokens today UTC) / 2000000 (alert at ≥ 80); `sync_lag.sql` returns minutes since the last SUCCESS of `eo_decision_sync` (alert at > 30, Monday–Friday 00:00–17:59 UTC); `gateway_errors.sql` returns the share of requests with `status_code` ≥ 500 in the last 24 h (alert at > 5 %).

| Input | Output |
|---|---|
| T-17: one decision with `review_started_at` 10:00, `decided_at` 10:06; one T-21 user turn at 10:02 for that part and user | review time 6.0 min, `used_assistant` true |

#### 6. Implementation steps

1. Write the four files with explicit columns; durations as `(unix_timestamp(decided_at) − unix_timestamp(review_started_at)) / 60.0`; decisions with NULL `review_started_at` excluded from review time.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No decisions | empty T-17 | review time rows empty; coverage still returned |
| Negative duration | clock issue | excluded (`decided_at >= review_started_at`) |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/integration/test_v4_f06_report.py` · fixtures: `sql_rows`; temporary views `tmp_decision`, `tmp_chat` with the §5 rows

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F06-1 | Given §5 input | `test_f06_ac1_report` | temp views | review time 6.0, `used_assistant` true; coverage 963 / 963 |
| AC-F06-2 | Given tokens today 1,700,000 | `test_f06_ac2_token_alert_value` | temp rows | `pct_of_cap` 85.0 |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** a dashboard (the PRD asks for none in the PoC); names of MEs.

**How a human tests it:** run `poc_report.sql` in the SQL editor after the ME sessions; copy the four results into the PoC report.

---

### v4/F-07 — Deploy jobs, schedules and alerts

| Field | Value |
|---|---|
| Module / layer | `bundle` — bundle |
| Type | job |
| Size | M |
| Depends on / related to | v4/F-03, v4/F-04, v4/F-05, v4/F-06 (depends on); v3/F-01 (extends JOB-03) |
| PRD refs | A.6, B.7 |
| TSD refs | §2.2 JOB-02, JOB-04; §9 cost; §13; D-12; P-03 |
| Standards applied | skill:gops_oi_architecture references/ops_cost_rules.md (≤ every 15 min in working hours, tags, budget 80 %), skill:data_engineering §9 |

#### 1. Context
Declares JOB-02 (every 15 minutes in working hours), JOB-04 (daily), the weekly production-scoring task, and three SQL
alerts with e-mail to `oi-eo-owners`.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v4/F-03 | v4 | depends on | `jobs/eo_decision_sync.py` parameters | To do |
| v4/F-04 | v4 | depends on | `jobs/eo_chat_retention.py` | To do |
| v4/F-05 | v4 | depends on | `run_eval.py --mode production --sample 50 --days 7` | To do |
| v4/F-06 | v4 | depends on | `sql/alerts/token_usage.sql`, `sync_lag.sql`, `gateway_errors.sql` | To do |
| v3/F-01 | v3 | extends | job `eo_chat_eval` | To do |

**Rules carried over from those features:** tags of v1/F-01.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EODISP-001/resources/jobs.yml` | JOB-02, JOB-04; weekly task on JOB-03 |
| create | `EODISP-001/resources/alerts.yml` | three SQL alerts |
| create | `EODISP-001/tests/unit/bundle/test_v4_f07_ops_resources.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| — | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

- JOB-02 `eo_decision_sync`: `schedule.quartz_cron_expression: "0 0/15 0-17 ? * MON-FRI"`, `timezone_id: UTC` (working hours of plants 8200 and 2900, D-19); `max_concurrent_runs: 1`; `timeout_seconds: 600`.
- JOB-04 `eo_chat_retention`: `"0 0 2 * * ?"` UTC.
- JOB-03 schedule `"0 0 3 ? * MON"` UTC running a third task `--mode production --sample 50 --days 7`.
- Alerts (`alerts.yml`, warehouse `${var.warehouse_id}`, e-mail `oi-eo-owners`): `eo_token_usage` (`pct_of_cap >= 80`, every hour), `eo_sync_lag` (`minutes > 30`, every 30 min), `eo_gateway_errors` (`error_pct > 5`, every hour).
- Budget: tag `oi_app = eo` on all resources; the budget of USD 1,200 / month with an 80 % alert is set by the Platform Lead in the account console (P-03).

#### 6. Implementation steps

1. Add the jobs and alerts as §5 with tags and failure e-mails.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Job runs long | > 15 min | `max_concurrent_runs: 1` skips the overlapping run |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/unit/bundle/test_v4_f07_ops_resources.py` · fixtures: none (text checks)

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F07-1 | Given `jobs.yml` | `test_f07_ac1_sync_schedule` | text | `0 0/15 0-17 ? * MON-FRI`, `UTC`, `max_concurrent_runs: 1` |
| AC-F07-2 | Given `alerts.yml` | `test_f07_ac2_alerts` | text | 3 alerts with thresholds 80, 30, 5 and recipient `oi-eo-owners` |

Integration / evaluation checks (run by a human in dev): pause the Lakebase instance, run JOB-02, receive the failure e-mail; resume.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Slack or Teams channels; prod targets.

**How a human tests it:** after deploy, the Jobs page shows the three schedules; the Alerts page shows three alerts.

---

### v4/F-08 — Write the runbook

| Field | Value |
|---|---|
| Module / layer | `ops` — docs |
| Type | test-only (document) |
| Size | S |
| Depends on / related to | v4/F-07 (depends on) |
| PRD refs | §9 availability |
| TSD refs | §13 runbook |
| Standards applied | skill:gops_oi_architecture references/ops_cost_rules.md (one runbook page per app) |

#### 1. Context
One page so the team can run, check and recover the PoC.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v4/F-07 | v4 | depends on | jobs `eo_disposition`, `eo_decision_sync`, `eo_chat_eval`, `eo_chat_retention`, `eo_setup`; alerts `eo_token_usage`, `eo_sync_lag`, `eo_gateway_errors` | To do |

**Rules carried over from those features:** none.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EODISP-001/RUNBOOK.md` | runbook |
| create | `EODISP-001/tests/unit/test_v4_f08_runbook.py` | section check |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| — | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

Sections (exact headings): `## What runs where`, `## Daily checks`, `## When an alert fires`, `## Refreshing the data`, `## Assistant is unavailable`, `## Rolling back a prompt`, `## Access requests`, `## Contacts`.

#### 6. Implementation steps

1. Write the eight sections; each alert of v4/F-07 has its first three actions; prompt rollback = move alias `production` to the previous version.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Missing section | — | test fails naming it |

#### 8. Acceptance criteria and tests

Test file: `EODISP-001/tests/unit/test_v4_f08_runbook.py` · fixtures: the file

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F08-1 | Given `RUNBOOK.md` | `test_f08_ac1_sections` | file | the eight headings of §5 in order |

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] Every Unity Catalog name follows skill `gops_oi_architecture`; SAP is read only from `published_erp_sap`
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** support hand-over (Prod stage).

**How a human tests it:** read `RUNBOOK.md` in the pull request and follow "When an alert fires" for `eo_sync_lag`.

---

## 5. Change log

| Date | Change | Features | Source (PRD / CR) | Approved by |
|---|---|---|---|---|
| 2026-12-22 | Initial set | all | PRD v3.2 | |
