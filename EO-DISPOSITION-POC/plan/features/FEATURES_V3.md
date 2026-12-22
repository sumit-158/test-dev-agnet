# Feature Set v3 — Risk Inventory Disposition Intelligence Platform, PoC (EO-DISPOSITION-POC) — PoC progress and hand-over

| Field | Value |
|---|---|
| Feature set | v3 — PoC progress and hand-over |
| TSD version | TSD-EO-DISPOSITION-POC v1.0 |
| Context library version | 2026.12.02-1 |
| Source PRD(s) | PRD-001 v3.1 A.2, A.6, A.7, A.8 Progress |
| Status | Approved |
| Approved by / date | Sumit / 22-12-2026 |
| Depends on sets | v2 merged |

## 1. What this feature set delivers

**Goal:** (PoC) IC sees reviewed and open parts, ME changes and rejections, agreement with the BU label, excess value by route and the parts that differ; the app is deployed to dev with its permissions; the PoC success report of PRD A.7 runs; a runbook explains operation and the review-time measurement.

**Builds on (already exists before this set):** APP-01 backend and frontend of v2 (`backend/main.py`, `backend/routers/parts.py`, `frontend/src/App.tsx`, `frontend/src/types.ts`, `components/Chip.tsx`, `components/Skeleton.tsx`), views T-08 `fact_worklist` and T-11 `agg_bu_agreement`, T-12, JOB-01 and `databricks.yml` (v1/F-06), `app.yaml` (v2/F-01).

**Adds:** API-08, SCR-03, `resources/app.yml`, `docs/grants.sql`, `nb_06_report_poc_acceptance`, `docs/RUNBOOK.md`.

| In scope | Out of scope (later set or never) |
|---|---|
| Progress counts, agreement with the BU label, excess by route, difference list | Trend charts, KPU or supplier views, FR-010 reporting (PRD A.2) |
| Dev deployment, grants file, acceptance report, runbook | A `prod` target, alerting beyond JOB-01 email, execution tracking |

## 2. Set exit criteria

| ID | The set is done when… | Checked by |
|---|---|---|
| EX-v3-1 | API-08 counts equal `SELECT review_status, COUNT(*) FROM fact_worklist GROUP BY 1` and the agreement equals `283 of 610` before any decision exists | v3/F-01 integration check |
| EX-v3-2 | An IC user opens SCR-03 and a click on a difference row opens SCR-02 | human test of v3/F-02 |
| EX-v3-3 | The app is deployed to dev by `databricks bundle deploy -t dev`; an ME, an IC user and a price viewer each see what their role allows | human test of v3/F-03 |
| EX-v3-4 | `nb_06_report_poc_acceptance` prints `ACCEPTANCE recommendations_with_reason=963/963`, both examples `PASS`, and the BU agreement | notebook output |

## 3. Build order

| # | Feature | Title | Module | Depends on / related to | Size | Status | PR |
|---|---|---|---|---|---|---|---|
| 1 | v3/F-01 | Progress API (API-08) | `progress` | v2/F-01, v2/F-03 | M | To do | |
| 2 | v3/F-02 | Progress screen (SCR-03) | `progress` | v3/F-01, v2/F-02 | M | To do | |
| 3 | v3/F-03 | App resource, permissions and grants | `deploy` | v2/F-01, v1/F-06 | S | To do | |
| 4 | v3/F-04 | PoC acceptance report | `deploy` | v1/F-04, v2/F-06 | S | To do | |
| 5 | v3/F-05 | Runbook and review-time protocol | `deploy` | v3/F-03, v3/F-04 | S | To do | |

Feature references are written `v{set}/F-{nn}`. Status: To do → In progress → In review → Human testing → Done (Blocked, Dropped). Only a human sets Done.

---

## 4. Features

### v3/F-01 — Progress API (API-08)

| Field | Value |
|---|---|
| Module / layer | `progress` — routers, services, repositories (TSD §4, §11.1) |
| Type | API |
| Size | M |
| Depends on / related to | v2/F-01, v2/F-03 |
| PRD refs | PRD-001 A.2 (progress view), A.8 Progress |
| TSD refs | §6.1 API-08; §5.2 T-08, T-11 |
| Standards applied | BR-09, BR-12, skill:data_engineering §8 |

#### 1. Context
One call gives IC the numbers of SCR-03, all computed from T-08 and T-11 (no new object).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-01 | v2 | depends on | `run_query`, `Settings.table`, `get_user_context` | To do |
| v2/F-03 | v2 | related | `ROUTE_ORDER = ["REWORK","SELL_BACK_CM","KEEP_FUTURE_DEMAND","SCRAP"]` in `backend/services/worklist_service.py`; model pattern in `backend/models.py` | To do |
| v1/F-05 | v1 | depends on | `fact_worklist` (cols `plant, material, material_desc, excess_value_eur, recommended_route, bu_disposition, bu_route, bu_agrees, review_status, final_disposition`), `agg_bu_agreement` (cols `plant, recommended_route, parts_with_bu_label, parts_agree`) | To do |

**Rules carried over from those features:** `review_status` is `OPEN`, `ACCEPTED`, `CHANGED` or `REJECTED`; `SELL_BACK_VENDOR` and `SELL_BACK_CM` both count as `SELL_BACK` against `bu_route` (TSD D-25).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EO-DISPOSITION-POC/backend/models.py` | add `Progress`, `RouteProgress`, `DifferenceItem` |
| create | `EO-DISPOSITION-POC/backend/repositories/progress_repository.py` | SQL |
| create | `EO-DISPOSITION-POC/backend/services/progress_service.py` | shaping |
| create | `EO-DISPOSITION-POC/backend/routers/progress.py` | API-08 |
| modify | `EO-DISPOSITION-POC/backend/main.py` | register `progress.router` |
| create | `EO-DISPOSITION-POC/tests/unit/services/test_v3f01_progress.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-08 `fact_worklist` | as in §2 | — | — |
| T-11 `agg_bu_agreement` | `parts_with_bu_label, parts_agree` | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

**API-08:** `GET /api/progress?limit=50` (`limit` 1 to 200, default 50; else `422 {"detail": "Invalid limit"}`) → 

```json
{"parts_total": 963, "reviewed": 0, "open": 963, "accepted": 0, "changed": 0, "rejected": 0,
 "agreement": {"parts_with_bu_label": 610, "parts_agree": 283, "share": 0.464},
 "excess_by_route": [{"route": "REWORK", "parts": 16, "excess_eur": 1877786.0, "reviewed_parts": 0}],
 "differences_total": 327,
 "differences": [{"plant": "8200", "material": "1089-829-06", "material_desc": "ASSY-EMERALD G0 V6.0", "excess_value_eur": 1004814.28,
                  "recommended_route": "SCRAP", "bu_disposition": "Opportunity for Future Demand", "review_status": "OPEN",
                  "final_route": null, "kinds": ["RECOMMENDATION_DIFFERS_FROM_BU"]}]}
```
`reviewed = accepted + changed + rejected`; `share = round(parts_agree / parts_with_bu_label, 3)` or `null` when the denominator is 0; `excess_by_route` has the four routes in the fixed order, zeros when absent. `kinds` holds any of `RECOMMENDATION_DIFFERS_FROM_BU` (`bu_agrees = false`), `ME_CHANGED_OR_REJECTED` (`review_status` in `CHANGED`, `REJECTED`), `ME_DIFFERS_FROM_BU` (status `ACCEPTED` or `CHANGED`, `bu_route` not null, and the final route family differs from `bu_route`). `differences` holds parts with at least one kind, ordered by `excess_value_eur` descending then `material`; `differences_total` counts all of them.

```python
def get_progress(limit: int) -> Progress:
    """Raises ValueError('Invalid limit') for a limit outside 1..200."""
```

#### 6. Implementation steps

1. Repository statements (four `run_query` calls):

```sql
SELECT COUNT(*) AS parts_total, COUNT_IF(review_status = 'OPEN') AS open, COUNT_IF(review_status = 'ACCEPTED') AS accepted,
       COUNT_IF(review_status = 'CHANGED') AS changed, COUNT_IF(review_status = 'REJECTED') AS rejected
FROM {gold}.fact_worklist;
SELECT SUM(parts_with_bu_label) AS parts_with_bu_label, SUM(parts_agree) AS parts_agree FROM {gold}.agg_bu_agreement;
SELECT recommended_route AS route, COUNT(*) AS parts, SUM(excess_value_eur) AS excess_eur,
       COUNT_IF(review_status <> 'OPEN') AS reviewed_parts
FROM {gold}.fact_worklist GROUP BY recommended_route;
WITH d AS (
  SELECT plant, material, material_desc, excess_value_eur, recommended_route, bu_disposition, review_status,
         final_disposition AS final_route,
         COALESCE(bu_agrees = false, false) AS k1,
         review_status IN ('CHANGED', 'REJECTED') AS k2,
         (review_status IN ('ACCEPTED', 'CHANGED') AND bu_route IS NOT NULL AND
          CASE WHEN final_disposition IN ('SELL_BACK_CM', 'SELL_BACK_VENDOR') THEN 'SELL_BACK' ELSE final_disposition END <> bu_route) AS k3
  FROM {gold}.fact_worklist)
SELECT *, COUNT(*) OVER () AS differences_total FROM d WHERE k1 OR k2 OR k3
ORDER BY excess_value_eur DESC, material LIMIT :limit
```
(the last statement lists the columns explicitly instead of `*`: `plant, material, material_desc, excess_value_eur, recommended_route, bu_disposition, review_status, final_route, k1, k2, k3, COUNT(*) OVER () AS differences_total`). When no row qualifies, `differences_total` is 0.
2. Service maps `k1`, `k2`, `k3` to `kinds` in this order and drops the flags.
3. Router `GET /api/progress`, dependency `get_user_context` (ME and IC both allowed).

Constants: `DEFAULT_LIMIT = 50`, `MAX_LIMIT = 200` in `backend/services/progress_service.py`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No decision yet | T-12 empty | `reviewed 0`, `open 963`, `rework…` zero reviewed |
| No BU label decided | `parts_with_bu_label 0` | `share null` |
| ME accepts a part whose BU label differs | `ACCEPTED`, `bu_route KEEP_FUTURE_DEMAND`, final `SCRAP` | kinds contain `ME_DIFFERS_FROM_BU` and `RECOMMENDATION_DIFFERS_FROM_BU` |
| `limit=0` | query | 422 `Invalid limit` |
| Warehouse error | connector fails | 503 `The data could not be read. Try again.` |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/services/test_v3f01_progress.py` · fixtures: `fake_sql_client`, `user_ic`.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F01-1 | Given counts `963, 963, 0, 0, 0`, when `get_progress(50)`, then reviewed and open | `test_v3f01_ac1_counts` | `{"parts_total":963,"open":963,"accepted":0,"changed":0,"rejected":0}` | `reviewed == 0`, `open == 963` |
| AC-F01-2 | Given agreement `610`, `283`, then share 0.464 | `test_v3f01_ac2_agreement_share` | as stated | `share == 0.464` |
| AC-F01-3 | Given agreement `0`, `0`, then `share is None` | `test_v3f01_ac3_no_bu_label` | zeros | `None` |
| AC-F01-4 | Given route rows for REWORK only, then four routes in the fixed order | `test_v3f01_ac4_routes_order` | one row | order as stated |
| AC-F01-5 | Given a difference row with `k1 true`, `k2 false`, `k3 true`, then kinds `["RECOMMENDATION_DIFFERS_FROM_BU","ME_DIFFERS_FROM_BU"]` | `test_v3f01_ac5_kinds` | row of `8200|1089-829-06` | list as stated |
| AC-F01-6 | Given `limit=0`, then `ValueError("Invalid limit")` | `test_v3f01_ac6_limit` | `0` | `ValueError` |

Integration / evaluation checks (run by a human in dev): with an empty T-12, `/api/progress` returns `open 963`, `agreement 610 and 283`, `excess_by_route` REWORK 16, SELL_BACK_CM 30, KEEP_FUTURE_DEMAND 369, SCRAP 548 (EX-v3-1).

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Trends over time; per-user statistics; prices; CSV export; a new view or table.

**How a human tests it:** 1) `pytest tests/unit/services/test_v3f01_progress.py` passes 6 tests. 2) Call `/api/progress?limit=5` on dev. 3) Compare `open` with `SELECT COUNT(*) FROM sandbox_others.eo_disposition_gold.fact_worklist WHERE review_status = 'OPEN'`.

---

### v3/F-02 — Progress screen (SCR-03)

| Field | Value |
|---|---|
| Module / layer | `progress` — frontend (TSD §4) |
| Type | app page |
| Size | M |
| Depends on / related to | v3/F-01, v2/F-02 |
| PRD refs | PRD-001 A.2, A.8 Progress |
| TSD refs | §4 Screens SCR-03; §6.1 API-08 |
| Standards applied | skill:ui_ux_design §3 to §9 (overview archetype, states, copy) |

#### 1. Context
IC opens this page to see how far the review is and where people and rules disagree with the BU label.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v3/F-01 | v3 | depends on | API-08 response (v3/F-01 §5) | To do |
| v2/F-02 | v2 | depends on | `getJson`, `ROUTES`, `ROUTE_LABELS`, `STATUS_LABELS`, `formatEur`, `Chip`, `Skeleton`, `AccessDenied`; route `/progress` placeholder in `App.tsx` | To do |
| v2/F-07 | v2 | related | bar-chart pattern of `components/RouteSummary.tsx` (bar length proportional to the maximum) | To do |

**Rules carried over from those features:** route order and labels; no chart library.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EO-DISPOSITION-POC/frontend/src/types.ts` | add `Progress`, `DifferenceItem` types |
| create | `EO-DISPOSITION-POC/frontend/src/pages/ProgressPage.tsx` | page |
| modify | `EO-DISPOSITION-POC/frontend/src/App.tsx` | route `/progress` renders `ProgressPage` |
| create | `EO-DISPOSITION-POC/frontend/src/pages/ProgressPage.test.tsx` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| none (HTTP only) | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

Layout: title `Review progress`; row of five cards `Reviewed` (`<reviewed> of <parts_total> parts` with a progress bar blue to cyan), `Open`, `Accepted`, `Changed`, `Rejected` (each count); card `Agreement with the BU label` (`<parts_agree> of <parts_with_bu_label> parts (<share as percent, one decimal>)`, or `No decided BU label` when `share` is null) with the line `Recommendation compared with the BU label, parts with a decided label only.`; bar chart `Excess value by recommended route` (route label, `formatEur`, and `<reviewed_parts> reviewed` at the end of each bar); table `Parts that differ` with columns `Part`, `Description`, `Excess value (EUR)`, `Recommended`, `BU label`, `ME decision` (`STATUS_LABELS` and, when `final_route` exists, `→ <label>`), `Difference` (one chip per kind: `Recommendation differs from BU` warn, `ME changed or rejected` warn, `ME differs from BU` warn). Rows link to `/parts/{plant}/{material}`. Below the table `Showing <n> of <differences_total>` and a button `Show 50 more` (increases `limit` by 50 up to 200; disabled at 200 or when all rows are shown).

States: loading `Skeleton`; error `The progress could not be loaded. Try again.` with `Try again`; empty differences `No part differs yet.`; 403 `AccessDenied`.

#### 6. Implementation steps

1. Add types as in v3/F-01 §5.
2. `ProgressPage` fetches `/api/progress?limit=<limit>`; initial `limit = 50`; the button refetches with the larger limit.
3. Percent: `(share * 100).toFixed(1) + "%"`; bar width as in `RouteSummary`.
4. Rows are links (`<a href>` through `react-router`), keyboard focusable.

Constants: `LIMIT_STEP = 50`, `LIMIT_MAX = 200` in `ProgressPage.tsx`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No decision yet | `reviewed 0` | progress bar empty, text `0 of 963 parts` |
| `share` null | no decided BU label | text `No decided BU label` |
| All differences shown | `differences_total 3`, 3 rows | button not rendered |
| Long description | 60 characters | truncated, full text in `title` |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/frontend/src/pages/ProgressPage.test.tsx` · fixtures: mocked `getJson` with the JSON of v3/F-01 §5 (counts 963, 0, 963, 0, 0, 0; agreement 610, 283, 0.464; one difference row of `8200|1089-829-06`).

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F02-1 | Given the fixture, when the page renders, then the cards show the counts | `ProgressPage: cards` | fixture | `0 of 963 parts`, `963` under Open |
| AC-F02-2 | Given the agreement, then `283 of 610 parts (46.4%)` | `ProgressPage: agreement` | fixture | text present |
| AC-F02-3 | Given `share null`, then `No decided BU label` | `ProgressPage: no bu label` | `agreement.share null` | text present |
| AC-F02-4 | Given the difference row, then it shows `1089-829-06`, `Scrap`, `Opportunity for Future Demand` and the chip `Recommendation differs from BU` | `ProgressPage: difference row` | fixture | texts present |
| AC-F02-5 | Given a click on the row, then the location is `/parts/8200/1089-829-06` | `ProgressPage: row opens part` | click | path as stated |
| AC-F02-6 | Given `differences_total 327` and 50 rows, when `Show 50 more` is clicked, then the request has `limit=100` | `ProgressPage: show more` | click | query as stated |
| AC-F02-7 | Given an API error, then `The progress could not be loaded. Try again.` | `ProgressPage: error` | 503 | text present |

Integration / evaluation checks (run by a human in dev): open `/progress` as an IC user; the numbers equal API-08; click the first row (EX-v3-2).

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Charts over time; export; per-ME statistics; prices.

**How a human tests it:** 1) `npm run test` passes the 7 tests of this file. 2) Open `/progress` on dev. 3) Save one decision in SCR-02 and reload; `Reviewed` shows `1 of 963 parts`.

---

### v3/F-03 — App resource, permissions and grants

| Field | Value |
|---|---|
| Module / layer | `deploy` — bundle resources (TSD §4) |
| Type | job |
| Size | S |
| Depends on / related to | v2/F-01 (`app.yaml`), v1/F-06 (`databricks.yml`) |
| PRD refs | PRD-001 A.1 (Databricks App), A.6 (role-based access) |
| TSD refs | §2.2 APP-01, §8, §10; D-05, D-12, D-17 |
| Standards applied | BR-09, skill:data_engineering §9 |

#### 1. Context
The bundle gets the app resource; one SQL file lists every grant of TSD §8 for an administrator.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-06 | v1 | extends | `databricks.yml` with variables `warehouse_id`, `job_sp`, `alert_email`, `workspace_host`, `catalog`, `schema_*` and `include: [resources/*.yml]` | To do |
| v2/F-01 | v2 | depends on | `app.yaml` (command and env of the ten keys), `requirements.txt` | To do |
| v2/F-02 | v2 | depends on | `npm run build` output in `backend/static` | To do |

**Rules carried over from those features:** only target `dev`.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/resources/app.yml` | APP-01 resource |
| modify | `EO-DISPOSITION-POC/databricks.yml` | add `sync.include` in target `dev` (§5) |
| create | `EO-DISPOSITION-POC/docs/grants.sql` | all grants of TSD §8 |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| none | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

`resources/app.yml`: `resources.apps.eo_disposition_app` with `name: eo-disposition-poc`, `description: Risk inventory disposition PoC for MEs and IC`, `source_code_path: ..`, `resources: [{name: sql-warehouse, sql_warehouse: {id: ${var.warehouse_id}, permission: CAN_USE}}]`, `permissions: [{group_name: eo_poc_me, level: CAN_USE}, {group_name: eo_poc_ic, level: CAN_USE}]`.

`databricks.yml` `sync.include` in the target `dev`: `backend/**`, `app.yaml`, `requirements.txt` (the built frontend is already in `backend/static/` which is inside `backend/**`).

`docs/grants.sql` content (statements, in this order; `APP_SP` and `JOB_SP` are the client IDs read with `databricks apps get eo-disposition-poc` field `service_principal_client_id` and with the bundle variable `job_sp`; the runbook (v3/F-05) gives the `sed` command that replaces them):

```sql
GRANT USE CATALOG ON CATALOG sandbox_others TO `APP_SP`;
GRANT USE CATALOG ON CATALOG sandbox_others TO `JOB_SP`;
GRANT USE SCHEMA, SELECT ON SCHEMA sandbox_others.eo_disposition_silver TO `APP_SP`;
GRANT USE SCHEMA, SELECT ON SCHEMA sandbox_others.eo_disposition_gold TO `APP_SP`;
GRANT USE SCHEMA ON SCHEMA sandbox_others.eo_disposition_poc TO `APP_SP`;
GRANT SELECT ON TABLE sandbox_others.eo_disposition_poc.consumption_mb51 TO `APP_SP`;
GRANT SELECT ON TABLE sandbox_others.eo_disposition_poc.scrap_history TO `APP_SP`;
GRANT SELECT, MODIFY ON TABLE sandbox_others.eo_disposition_poc.disposition_decision TO `APP_SP`;
GRANT USE SCHEMA, SELECT ON SCHEMA sandbox_others.eo_disposition_poc TO `JOB_SP`;
GRANT USE SCHEMA, SELECT, MODIFY, CREATE TABLE, CREATE VIEW ON SCHEMA sandbox_others.eo_disposition_silver TO `JOB_SP`;
GRANT USE SCHEMA, SELECT, MODIFY, CREATE TABLE, CREATE VIEW ON SCHEMA sandbox_others.eo_disposition_gold TO `JOB_SP`;
```

#### 6. Implementation steps

1. Write the three files as described.
2. `databricks bundle validate -t dev` ends without errors.
3. Build the frontend (`npm run build` in `frontend/`), then `databricks bundle deploy -t dev` and `databricks bundle run eo_disposition_app -t dev`.
4. An administrator runs `docs/grants.sql` after replacing the two tokens.

Constants: app name `eo-disposition-poc`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Frontend not built | `backend/static` missing | the app starts and `/` returns 404; API routes work; the runbook says to build first |
| Grants not run | app reads a table | API returns 503 `The data could not be read. Try again.` and the app log shows `PERMISSION_DENIED` |
| User outside both groups | no app permission | the platform refuses the page |

#### 8. Acceptance criteria and tests

Test file: none (configuration); checks are run by the bundle CLI and by people.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F03-1 | Given the files, when `databricks bundle validate -t dev` runs, then no error | `bundle_validate` | the files | exit code 0 |
| AC-F03-2 | Given a deployed app and grants, when an ME calls `/api/me`, then ME roles | `app_me_role` | user in `eo_poc_me` | `{"roles": ["ME"], "can_decide": true}` |
| AC-F03-3 | Given a user in `eo_poc_ic` only, when `POST` API-06 is called, then 403 | `app_ic_cannot_decide` | user in `eo_poc_ic` | 403 `Only Manufacturing Engineers can save a decision.` |
| AC-F03-4 | Given a user in `eo_poc_me` without `eo_poc_price_viewers`, when API-05 SELL_BACK_CM for `8200|1173-999-01` is called, then no `unit_price` (proves BR-09) | `app_price_hidden` | that user | key absent |

Integration / evaluation checks (run by a human in dev): the four checks above with three test accounts (EX-v3-3).

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Creating groups or service principals; a `prod` target; CI pipelines; secrets.

**How a human tests it:** 1) Deploy to dev. 2) Open the app URL as an ME, an IC user and an approved price viewer. 3) Run the four checks of §8.

---

### v3/F-04 — PoC acceptance report

| Field | Value |
|---|---|
| Module / layer | `deploy` — pipelines (TSD §4) |
| Type | pipeline (notebook, read only) |
| Size | S |
| Depends on / related to | v1/F-04, v2/F-06 |
| PRD refs | PRD-001 A.7 (success criteria) |
| TSD refs | §5.2 T-05, T-03, T-11, T-12 |
| Standards applied | skill:data_engineering §7, references/notebook-style.md §1 to §7, references/delivery-specs.md §4 |

#### 1. Context
The four PoC success criteria in one report: every part has a recommendation and reasons; both worked examples pass; the review time of 2 to 3 MEs; the share of recommendations that agree with the BU label.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-04 | v1 | depends on | `fact_recommendation` (`plant, material, recommended_route, reason`), `where_used_target` (`target_id, has_demand`) | To do |
| v1/F-05 | v1 | depends on | `agg_bu_agreement` (`plant, recommended_route, parts_with_bu_label, parts_agree`) | To do |
| v2/F-06 | v2 | depends on | `disposition_decision` rows written by API-06 (`me_decision`, `recommended_disposition`, `final_disposition`) | To do |

**Rules carried over from those features:** none beyond the notebook rules of v1.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/pipelines/notebooks/nb_06_report_poc_acceptance.py` | the report |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-05, T-03, T-11, T-12 | as in §2 | — | read only (the notebook writes nothing) |

**Joins (this feature):** none.

#### 5. Interfaces

Widgets: `catalog`, `schema_poc`, `schema_silver`, `schema_gold`, `review_minutes` (text, comma-separated numbers, for example `6,4,5`; empty means not measured). Functions: `fx_run_scalar(sql: str) -> str` (one value), `fx_report_line(name: str, value: str) -> None` (prints `ACCEPTANCE <name>=<value>`), `fx_parse_minutes(text: str) -> list[float]` (raises `ValueError("review_minutes must be numbers")`).

Output lines (exact names): `recommendations_with_reason`, `example1`, `example2`, `review_time`, `bu_agreement`, `me_decisions`.

#### 6. Implementation steps

1. Cells: header; parameters (widgets read into variables); functions; validation (T-05 has rows); business logic; `fx_main`; no hand-off.
2. `recommendations_with_reason`: `SELECT concat(COUNT_IF(reason IS NOT NULL AND length(trim(reason)) > 0), '/', COUNT(*)) FROM {G}.fact_recommendation` → expected `963/963`.
3. `example1`: `PASS` when `fact_recommendation` for `8200|1240-730-01` has `recommended_route = 'REWORK'` and `where_used_target` has `has_demand = true` for `1265-550-01` and `1276-172-01` and `has_demand = false` for `1272-083-01`; else `FAIL`.
4. `example2`: `PASS` when `8200|1300-337-01` is `REWORK` and exactly 5 rows of `where_used_target` have `reviewed_before AND has_demand` with `target_id IN ('1210-288-01','1223-482-01','1281-196-01','1265-550-01','1316-789-01')`; else `FAIL`.
5. `review_time`: with an empty widget `not measured`; otherwise `n=<count>;mean=<1 decimal>;median=<1 decimal>;max=<1 decimal>` minutes (no pass or fail: PRD A.7 says "about 5 minutes").
6. `bu_agreement`: `SELECT concat(SUM(parts_agree), '/', SUM(parts_with_bu_label), '=', round(100 * SUM(parts_agree) / SUM(parts_with_bu_label), 1), '%') FROM {G}.agg_bu_agreement` → `283/610=46.4%`; also display the table per `plant` and `recommended_route`.
7. `me_decisions`: `ACCEPTED=<n>;MODIFIED=<n>;REJECTED=<n>` from `{P}.disposition_decision` (latest row per part); with no row `none yet`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Empty `review_minutes` | `""` | `ACCEPTANCE review_time=not measured` |
| Non-numeric minutes | `6,x` | `ValueError("review_minutes must be numbers")` |
| No decision rows | T-12 empty | `ACCEPTANCE me_decisions=none yet` |
| Denominator 0 | no decided BU label | `ACCEPTANCE bu_agreement=0/0=n/a` |

#### 8. Acceptance criteria and tests

Test file: the notebook itself (output lines) · fixtures: the tables.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F04-1 | Given the data layer of v1, when the notebook runs with `review_minutes` empty, then the first criterion | `ACCEPTANCE recommendations_with_reason` | T-05 | `963/963` |
| AC-F04-2 | Given the worked examples, then both pass | `ACCEPTANCE example1`, `ACCEPTANCE example2` | `8200|1240-730-01`, `8200|1300-337-01` | `PASS`, `PASS` |
| AC-F04-3 | Given `review_minutes = "6,4,5"`, then the review time line | `ACCEPTANCE review_time` | `6,4,5` | `n=3;mean=5.0;median=5.0;max=6.0` |
| AC-F04-4 | Given T-11 and an empty T-12, then the agreement and the decisions | `ACCEPTANCE bu_agreement`, `ACCEPTANCE me_decisions` | T-11 | `283/610=46.4%`, `none yet` |

Integration / evaluation checks (run by a human in dev): run the notebook as a manual job after the ME sessions with the measured minutes; paste the six lines into the PoC report (EX-v3-4).

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Writing any table; timing instrumentation in the app; a pass or fail rule for the review time; charts.

**How a human tests it:** 1) Run the notebook with the four schema widgets and `review_minutes` empty. 2) Read the six `ACCEPTANCE` lines. 3) Run again with `6,4,5`; the `review_time` line changes as in AC-F04-3.

---

### v3/F-05 — Runbook and review-time protocol

| Field | Value |
|---|---|
| Module / layer | `deploy` — docs (TSD §4) |
| Type | test-only (document with a test) |
| Size | S |
| Depends on / related to | v3/F-03, v3/F-04 |
| PRD refs | PRD-001 A.6, A.7 |
| TSD refs | §13; D-06, D-08, D-09, D-10, D-11 |
| Standards applied | TSD §13 |

#### 1. Context
People need one place that says how to operate the PoC and how to measure the 5-minute target.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v3/F-03 | v3 | depends on | `docs/grants.sql` with tokens `APP_SP`, `JOB_SP`; app name `eo-disposition-poc` | To do |
| v3/F-04 | v3 | depends on | notebook `nb_06_report_poc_acceptance` with widget `review_minutes` | To do |
| v1/F-06 | v1 | depends on | job `eo_poc_prepare_daily`, tasks of its §5 | To do |

**Rules carried over from those features:** none.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/docs/RUNBOOK.md` | the runbook |
| create | `EO-DISPOSITION-POC/tests/unit/test_v3f05_runbook.py` | checks the headings |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| none | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

`docs/RUNBOOK.md` has exactly these `##` headings in this order, each with the content named:

| Heading | Content |
|---|---|
| `## Purpose` | two sentences: what the PoC does and that every recommendation needs ME review |
| `## Groups and access` | the three groups `eo_poc_me`, `eo_poc_ic`, `eo_poc_price_viewers`, who belongs to each, and that the price group needs Security Office approval (D-05) |
| `## Deploy` | commands: `npm run build` in `frontend/`, `databricks bundle validate -t dev`, `databricks bundle deploy -t dev --var workspace_host=<host> --var warehouse_id=<id> --var alert_email=<mail> --var job_sp=<sp>`, `databricks bundle run eo_disposition_app -t dev`; and `sed "s/APP_SP/<app client id>/g; s/JOB_SP/<job sp client id>/g" docs/grants.sql` run by an administrator |
| `## Daily preparation` | job `eo_poc_prepare_daily`, schedule `06:30 Asia/Singapore`, how to rerun, what a failed `nb_01` assertion means (the output lists name, expected and actual) |
| `## Known data limits` | four bullets: 120 parts without supply-and-demand row (D-08), MB51 covers 8 parts (D-09), CM price list has no currency (D-10), shares above 100% (D-23) |
| `## Review-time measurement` | the protocol below |
| `## Acceptance report` | how to run `nb_06_report_poc_acceptance` and where to paste its six lines |

Review-time protocol text (exact steps): 1) Pick 2 or 3 MEs. 2) Each reviews 5 parts from the top of the worklist, always including `8200|1300-337-01`. 3) The facilitator starts a stopwatch when the ME opens the part and stops it when `Decision saved` shows. 4) The facilitator writes the minutes per part on paper. 5) After the session the minutes are typed into the widget `review_minutes` of `nb_06_report_poc_acceptance`. 6) The product owner compares the mean with the target of about 5 minutes (PRD A.7); the old value is about 30 minutes.

#### 6. Implementation steps

1. Write `docs/RUNBOOK.md` with the headings and contents of §5.
2. The test reads the file and asserts that the list of lines starting with `## ` equals the seven headings of §5 in order.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Heading missing | file without `## Deploy` | test fails with the missing heading |
| Extra heading | `## Notes` added | test fails |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/test_v3f05_runbook.py` · fixtures: none.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F05-1 | Given the runbook, when the `## ` headings are read, then the seven headings in order | `test_v3f05_ac1_headings` | `docs/RUNBOOK.md` | `["Purpose","Groups and access","Deploy","Daily preparation","Known data limits","Review-time measurement","Acceptance report"]` |
| AC-F05-2 | Given the runbook, then it contains the strings `eo_poc_prepare_daily`, `eo_disposition_app`, `review_minutes` and `1300-337-01` | `test_v3f05_ac2_key_terms` | `docs/RUNBOOK.md` | all four found |

Integration / evaluation checks (run by a human in dev): a person who did not write the runbook deploys the app by following it.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Screenshots; contact lists; on-call rules; prod procedures.

**How a human tests it:** 1) Run `pytest tests/unit/test_v3f05_runbook.py`; 2 tests pass. 2) Read the runbook top to bottom. 3) Follow the Deploy section on a clean dev workspace.

---

## 5. Change log

| Date | Change | Features | Source (PRD / CR) | Approved by |
|---|---|---|---|---|
| 2026-12-09 | Initial set | all | PRD-001 v3.1 | |
