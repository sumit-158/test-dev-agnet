# Feature Set v3 — Risk Inventory Disposition Intelligence Platform, PoC (EO-DISPOSITION-POC) — IC progress and PoC validation

| Field | Value |
|---|---|
| Feature set | v3 — PoC: IC progress and PoC validation |
| TSD version | TSD-EO-DISPOSITION-POC v1.0 |
| Source PRD(s) | PRD-001 A.2 (progress view), A.6, A.7, A.8 Progress |
| Status | Approved |
| Approved by / date | Sumit/08-12-2026 |
| Depends on sets | v2 merged |
| Context library version | 2026.12.02-1 |

## 1. What this feature set delivers

**Goal:** After this set is merged, IC sees reviewed and open parts, ME changes and rejections, the agreement with the BU label, the excess value by route and the list of parts where the recommendation differs from the BU label; latency, price hiding and review time are checked and documented, so the PM can judge the PoC against PRD A.7.

**Builds on (already exists before this set):** T-09 `fact_worklist`, T-12 `agg_bu_agreement` (v1); the app shell, `ExcessByRouteChart`, API-01 to API-04, API-08, API-09, API-11 (v2).

**Adds:** API-10; screen SCR-03; `docs/runbook.md`; latency and no-price-leak tests.

| In scope | Out of scope (later set or never) |
|---|---|
| IC progress view, agreement with BU label | Trend dashboards and E&O reporting (FR-010, deferred) |
| Latency check, price-leak check, runbook, review-time protocol | Execution tracking (FR-007), alerting, SLA (MVP and Prod) |

## 2. Set exit criteria

| ID | The set is done when… | Checked by |
|---|---|---|
| EX-v3-1 | SCR-03 shows total 963, reviewed and open counts that equal the T-09 counts, and the agreement figures of T-12 | `tests/integration/test_f01_progress_api.py` |
| EX-v3-2 | Opening a part (API-03 and API-04 for the recommended route) takes under 5 seconds at p95 over 30 calls | `tests/integration/test_part_open_latency.py` |
| EX-v3-3 | No GET response contains a contract price when the user is not in the price group | `tests/unit/test_f03_no_price_leak.py` |
| EX-v3-4 | `docs/runbook.md` exists with the review-time protocol and has been read by the Product Owner; the PoC success table of PRD A.7 is filled in the pull request | human check in v3 / F-03 |

## 3. Build order

| # | Feature | Title | Module | Depends on / related to | Size | Status | PR |
|---|---|---|---|---|---|---|---|
| 1 | v3/F-01 | Progress API | `backend` | v2 merged | M | To do | |
| 2 | v3/F-02 | Progress screen SCR-03 | `frontend` | v3/F-01, v2/F-06 | M | To do | |
| 3 | v3/F-03 | Latency, price-leak checks and runbook | `docs` and tests | v3/F-01, v2/F-04 | S | To do | |

Feature references are written `v{set}/F-{nn}`. Status: To do → In progress → In review → Human testing → Done (Blocked, Dropped). Only a human sets Done.

---

## 4. Features

### v3/F-01 — Progress API

| Field | Value |
|---|---|
| Module / layer | `backend` — routers `progress`, services `progress_service`, repositories `progress_repository` |
| Type | API |
| Size | M |
| Depends on / related to | v2 merged; v2/F-02 (related) |
| PRD refs | PRD-001 A.2 (progress view), A.7 (agreement reported), A.8 Progress |
| TSD refs | §5.2 T-09, T-12, §6.1 API-10 |
| Standards applied | BR-11, BR-12, skill:data_engineering `references/delivery-specs.md` §2, §4 |

#### 1. Context

IC needs one call that answers: how many parts are reviewed, how often did MEs change or reject the recommendation, how often does the recommendation agree with the BU label, where is the money by route, and which parts differ from the BU label.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-01 | v2 | depends on | `require_role("me","ic")`, `get_sql_client`, `get_settings()`, `SqlClient.query` | To do (merged before v3 starts) |
| v2/F-02 | v2 | related | constants `ROUTES`, `STATUSES` in `backend/services/worklist_service.py`; pattern of `backend/routers/worklist.py` | To do (merged before v3 starts) |
| v1/F-01 | v1 | depends on | views `fact_worklist` (T-09) and `agg_bu_agreement` (T-12) | To do (merged before v3 starts) |

**Rules carried over from those features:** route codes and review statuses as in v2; a BU route is one of `KEEP_FUTURE_DEMAND`, `REWORK`, `SELL_BACK`, `SCRAP` (v1/F-02); `SELL_BACK_CM` and `SELL_BACK_VENDOR` belong to family `SELL_BACK`.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/backend/routers/progress.py` | API-10 |
| create | `EO-DISPOSITION-POC/backend/services/progress_service.py` | shaping and the family rule |
| create | `EO-DISPOSITION-POC/backend/repositories/progress_repository.py` | SQL on T-09 and T-12 |
| modify | `EO-DISPOSITION-POC/backend/models.py` | add `ProgressResponse`, `DifferingPart` |
| modify | `EO-DISPOSITION-POC/backend/main.py` | register the router |
| create | `EO-DISPOSITION-POC/tests/unit/services/test_f01_progress_service.py`, `tests/integration/test_f01_progress_api.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-09 `fact_worklist` | `plant`, `material`, `material_desc`, `excess_value_eur`, `recommended_route`, `bu_disposition`, `bu_route`, `bu_agrees`, `review_status`, `final_disposition` | — | — |
| T-12 `agg_bu_agreement` | `plant`, `parts_with_bu_label`, `parts_agree` | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

**API-10** `GET /api/progress` — query `plant` (optional, `8200` or `2900`) → `200`:

```json
{"total_parts": 963, "reviewed_parts": 0, "open_parts": 963,
 "by_status": {"ACCEPTED": 0, "CHANGED": 0, "REJECTED": 0},
 "bu_agreement": {"parts_with_bu_label": 610, "parts_agree": 0, "share": null},
 "me_differs_from_bu": 0,
 "excess_by_route": [{"route": "REWORK", "parts": 16, "excess_value_eur": 1877786.0}],
 "differs_total": 0,
 "differs": [{"plant": "8200", "material": "1089-829-06", "material_desc": "ASSY-EMERALD G0 V6.0",
              "excess_value_eur": 1004814.0, "recommended_route": "SCRAP", "bu_disposition": "Opportunity for Future Demand",
              "review_status": "OPEN", "final_disposition": null}]}
```
`share` = `parts_agree / parts_with_bu_label` rounded to 3 decimals, `null` when `parts_with_bu_label = 0`. `excess_by_route` has four entries in the order of `ROUTES`. `differs` lists parts with `bu_agrees = false`, ordered by `excess_value_eur DESC, material`, at most 100 rows; `differs_total` is the full count. `me_differs_from_bu` counts parts with `review_status <> 'OPEN'`, `final_disposition IS NOT NULL`, `bu_route IS NOT NULL` and `family(final_disposition) <> bu_route`, where `family` maps `SELL_BACK_CM` and `SELL_BACK_VENDOR` to `SELL_BACK` and leaves the others. Errors: `422 {"detail": "Unknown plant 'X'"}`; `403` for users in no group.

**Functions added by this feature:**

```python
def family(route: str) -> str:
    """SELL_BACK_CM and SELL_BACK_VENDOR -> SELL_BACK; every other route code unchanged."""
def get_progress(client: SqlClient, settings: Settings, plant: str | None) -> ProgressResponse: ...
```

| Input | Output |
|---|---|
| `family("SELL_BACK_VENDOR")` | `SELL_BACK` |
| `family("REWORK")` | `REWORK` |

#### 6. Implementation steps

1. Repository statements (explicit columns, `{gold}` from config, `:plant` optional):
   - status counts: `SELECT review_status, COUNT(*) AS parts FROM {gold}.fact_worklist WHERE (:plant IS NULL OR plant = :plant) GROUP BY review_status`
   - route totals: `SELECT recommended_route AS route, COUNT(*) AS parts, CAST(SUM(excess_value_eur) AS DOUBLE) AS excess_value_eur FROM {gold}.fact_worklist WHERE (:plant IS NULL OR plant = :plant) GROUP BY recommended_route`
   - agreement: `SELECT SUM(parts_with_bu_label) AS parts_with_bu_label, SUM(parts_agree) AS parts_agree FROM {gold}.agg_bu_agreement WHERE (:plant IS NULL OR plant = :plant)`
   - differing parts: `SELECT plant, material, material_desc, excess_value_eur, recommended_route, bu_disposition, review_status, final_disposition FROM {gold}.fact_worklist WHERE bu_agrees = false AND (:plant IS NULL OR plant = :plant) ORDER BY excess_value_eur DESC, material LIMIT 100` and `SELECT COUNT(*) AS n ... WHERE bu_agrees = false AND (:plant IS NULL OR plant = :plant)`
   - reviewed rows for `me_differs_from_bu`: `SELECT final_disposition, bu_route FROM {gold}.fact_worklist WHERE review_status <> 'OPEN' AND final_disposition IS NOT NULL AND bu_route IS NOT NULL AND (:plant IS NULL OR plant = :plant)`; the family comparison runs in the service with `family`.
2. Service: combine; `reviewed_parts = total_parts - OPEN`; fill missing statuses and routes with 0.
3. Router: `GET /api/progress`, `Depends(require_role("me","ic"))`; `ValueError` → 422.

Constants: `DIFFERS_LIMIT = 100`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No decisions yet | start of PoC | `reviewed_parts: 0`, `open_parts: 963`, `me_differs_from_bu: 0` |
| No BU labels in the slice | `parts_with_bu_label = 0` | `share: null` |
| Bad plant | `plant=1000` | 422 `{"detail": "Unknown plant '1000'"}` |
| Parts changed after review | `recommendation_changed_since_review` true | not special here; counts use the current status |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/services/test_f01_progress_service.py` · fixtures: `fake_sql_client`, `client`, `user_ic`, `user_none`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F01-1 | Given status rows OPEN 960, ACCEPTED 2, CHANGED 1 | `test_f01_ac1_counts` | rows | `total_parts=963`, `reviewed_parts=3`, `open_parts=960`, `by_status={"ACCEPTED":2,"CHANGED":1,"REJECTED":0}` |
| AC-F01-2 | Given agreement sums 610 and 300 | `test_f01_ac2_agreement` | `parts_with_bu_label=610`, `parts_agree=300` | `share=0.492` |
| AC-F01-3 | Given reviewed rows (`SELL_BACK_VENDOR`,`SELL_BACK`), (`SCRAP`,`REWORK`) | `test_f01_ac3_family` | rows | `me_differs_from_bu=1` |
| AC-F01-4 | Given `user_none` | `test_f01_ac4_forbidden` | `user_none` | 403 |

Integration / evaluation checks (human, dev): `pytest -m integration tests/integration/test_f01_progress_api.py`; before any decision exists, expected `total_parts=963`, `open_parts=963`, `bu_agreement.parts_with_bu_label=610`, `differs[0].material="1089-829-06"`.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** trends over time, per-ME statistics, export, execution status.

**How a human tests it:** 1) Open `/api/progress`. 2) Save one decision in the app. 3) Reload `/api/progress` and see `reviewed_parts` rise by 1.

---

### v3/F-02 — Progress screen SCR-03

| Field | Value |
|---|---|
| Module / layer | `frontend` — `pages/ProgressPage.tsx` |
| Type | app page |
| Size | M |
| Depends on / related to | v3/F-01, v2/F-06 (depends on) |
| PRD refs | PRD-001 A.2 (progress view), A.8 Progress |
| TSD refs | §4 Screens SCR-03, §6.1 API-10 |
| Standards applied | skill:ui_ux_design §3 to §9 (Overview archetype), skill:data_engineering `references/delivery-specs.md` §3 |

#### 1. Context

SCR-03 answers IC's first question ("how far are we, and where do people disagree?") and lets them open a part from the list of differences (Overview archetype).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v3/F-01 | v3 | depends on | `GET /api/progress` (shape in v3/F-01 §5) | To do |
| v2/F-06 | v2 | depends on | `api.ts` (`getJson`), `AppShell`, `components/ExcessByRouteChart.tsx` (props `routes: {route: string; excess_value_eur: number}[]`, `selected: string | null`, `onSelect: (route: string | null) => void`), `routeLabel`, `statusLabel`, `formatEurMillions`, route `/progress` | To do (merged before v3 starts) |

**Rules carried over from those features:** labels of routes and statuses from `routeLabel` and `statusLabel`; the chart is also used here without selection (`selected = null`, `onSelect` a no-op).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/frontend/src/pages/ProgressPage.tsx` | SCR-03 |
| modify | `EO-DISPOSITION-POC/frontend/src/App.tsx` | replace "Coming soon" of `/progress` by `ProgressPage` |
| create | `EO-DISPOSITION-POC/frontend/src/__tests__/f02_progress.test.tsx` | tests |

No other files may be created or changed.

#### 4. Data

None read directly; the page uses API-10 and API-11.

**Joins (this feature):** none.

#### 5. Interfaces

**Page SCR-03 `ProgressPage`** at `/progress`:
1. Title "Review progress"; plant filter (All plants / 8200 / 2900).
2. KPI cards (five): "Reviewed" (`{reviewed_parts} of {total_parts}`), "Open" (`open_parts`), "Changed by ME" (`by_status.CHANGED`), "Rejected by ME" (`by_status.REJECTED`), "Agrees with BU label" (`{parts_agree} of {parts_with_bu_label}` and the share as a percentage with one decimal, or "No BU labels" when `share` is null).
3. Chart "Excess value by recommended route" (`ExcessByRouteChart`, no selection).
4. Table "Recommendation differs from the BU label ({differs_total} parts)": Plant, Part, Description, Excess EUR, Recommended (label), BU label, Status; when `differs_total` is above the rows shown, the caption "Showing the 100 parts with the highest excess value." Clicking a row opens `/parts/{plant}/{material}`.
5. Line under the KPIs: "ME decisions that differ from the BU label: {me_differs_from_bu}".
6. States: loading skeleton; error "The progress figures could not be loaded." + "Try again"; empty table "No parts differ from the BU label." ; permission state from the shell.

**Functions added by this feature (TypeScript):**

```ts
export function percentText(share: number | null): string   // 0.492 -> "49.2%", null -> "No BU labels"
```

| Input | Output |
|---|---|
| `percentText(0.492)` | `49.2%` |
| `percentText(null)` | `No BU labels` |

#### 6. Implementation steps

1. Fetch `/api/progress` (with `?plant=` when selected); render the five KPI cards in one row, chart and table below.
2. Number formatting: thousands separators with a comma; EUR amounts in the table are whole numbers.
3. Row click navigates with `useNavigate`.

Constants: none.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No decisions yet | `reviewed_parts: 0` | cards show `0 of 963` and `963` |
| Empty differ list | `differs: []` | empty-state text |
| API error | network failure | error state with "Try again" |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/frontend/src/__tests__/f02_progress.test.tsx` · fixtures: fake `getJson` returning the example body of v3/F-01 §5 with `parts_agree: 300`, `share: 0.492`, `differs_total: 1`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F02-1 | Given the fixture, when the page renders | `test_f02_ac1_kpis` | body | texts `0 of 963`, `963`, `300 of 610`, `49.2%` |
| AC-F02-2 | Given one differing part, when its row is clicked | `test_f02_ac2_open_part` | `1089-829-06` | navigates to `/parts/8200/1089-829-06` |
| AC-F02-3 | Given `differs: []` | `test_f02_ac3_empty` | empty list | text `No parts differ from the BU label.` |

Integration / evaluation checks (human, dev): open `/progress` as IC; expected first row `1089-829-06` with Recommended `Scrap` and BU label `Opportunity for Future Demand`; click it and see the part page.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** trend charts, downloads, a new chart component, tablet layout.

**How a human tests it:** 1) Open Progress. 2) Pick plant 2900. 3) Click a part in the list.

---

### v3/F-03 — Latency, price-leak checks and runbook

| Field | Value |
|---|---|
| Module / layer | `docs` and `tests/` (TSD §4, §9, §13) |
| Type | test-only |
| Size | S |
| Depends on / related to | v3/F-01, v2/F-03, v2/F-04 (depends on) |
| PRD refs | PRD-001 A.6 (5 seconds, access), A.7 (review time) |
| TSD refs | §9, §13; D-06, D-17 |
| Standards applied | BR-09, skill:data_engineering `references/delivery-specs.md` §3 (first load under 5 seconds), §4 |

#### 1. Context

Two NFRs are checked automatically (5 seconds, no price leak); the third success criterion, review time, needs people and a protocol. The runbook holds that protocol and the operating steps.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-03 | v2 | depends on | `GET /api/parts/{plant}/{material}` | To do (merged before v3 starts) |
| v2/F-04 | v2 | depends on | `GET /api/parts/{plant}/{material}/routes/{route}`, fields `unit_price`, `estimated_recovery`, `price_hidden` | To do (merged before v3 starts) |
| v1/F-07 | v1 | related | job `eo_disposition_daily_prepare` | To do (merged before v3 starts) |
| v2/F-01 | v2 | depends on | fixtures `client`, `user_me`, `user_price`, `fake_sql_client` | To do (merged before v3 starts) |

**Rules carried over from those features:** the app role names `me`, `ic`, `price_viewer`; groups `eo_disposition_me`, `eo_disposition_ic`, `eo_disposition_price_viewers`.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/tests/integration/test_part_open_latency.py` | EX-v3-2 |
| create | `EO-DISPOSITION-POC/tests/unit/test_f03_no_price_leak.py` | EX-v3-3 |
| create | `EO-DISPOSITION-POC/docs/runbook.md` | runbook and review-time protocol |

No other files may be created or changed.

#### 4. Data

None written. The latency test reads through the app API; the leak test uses fixtures.

**Joins (this feature):** none.

#### 5. Interfaces

None added.

#### 6. Implementation steps

1. `test_part_open_latency.py` (marker `integration`, needs env `APP_URL` and `APP_TOKEN`): for each of the ten parts `8200|1089-829-06`, `2900|MC106S10200`, `2900|MC106S10100`, `8200|1300-337-01`, `8200|1199-933-01`, `8200|1239-158-01`, `8200|1249-417-01`, `8200|1253-174-01`, `8200|1255-146-01`, `8200|1174-943-01` call API-03 and then API-04 for the recommended route, 3 rounds = 30 timed pairs; compute the 95th percentile of the pair time; assert it is below 5.0 seconds.
2. `test_f03_no_price_leak.py`: build a fake SQL result for part `8200|1193-264-01` with `unit_price=23321.5011`, `sell_back_recovery=373144.02`, `sell_back_unit_price=23321.5011`; with `user_me`, call API-03, API-04 `sell_back` and API-04 for the other three routes; serialise each response to text and assert it contains none of `23321`, `373144`. With `user_price` the `sell_back` response must contain `23321.5011` (the control).
3. `docs/runbook.md` with exactly these headings: `# Runbook: EO disposition PoC`, `## Rerun the daily job`, `## A task failed: read the check`, `## Add a user to a group`, `## Data gaps the users should know`, `## Review-time protocol`, `## Cost and cleanup`.
   - Rerun: `databricks bundle run eo_disposition_daily_prepare -t dev`; unpause the schedule after the first successful run.
   - Failed check: the log line names the table and check (v1 notebooks); fix the source or ask its owner (table owners are in TSD §2.1); no manual edit of derived tables.
   - Add a user: add them to `eo_disposition_me`, `eo_disposition_ic` or `eo_disposition_price_viewers` (Security Office approval for the price group, TSD D-06); the app caches roles for 5 minutes.
   - Data gaps: 120 parts without a supply-and-demand row, 18 without a material master row, MB51 evidence for 8 parts only, CM price list without currency (TSD D-10, D-11, D-20).
   - Review-time protocol: 2 to 3 MEs, 10 parts each, parts picked from the top 50 by excess value that the ME has not reviewed before; an observer starts a stopwatch when the ME opens the part page and stops it when "Decision saved" appears; record per part: minutes, route accepted or changed, routes opened, remarks; report the median and the range per ME and over all; the target is about 5 minutes (PRD A.7). The app records nothing about time (TSD D-17).
   - Cost: after the first week read the job and warehouse cost in the workspace billing page and write it in this section; to clean up, `databricks bundle destroy -t dev` removes the job and app; the decision table T-11 is not touched by it.

Constants: latency limit 5.0 seconds, 3 rounds, 10 parts.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| App cold start | first call slow | the test runs one warm-up round that is not counted, then the 3 counted rounds |
| Env missing | no `APP_URL` | the test is skipped with the reason "APP_URL not set" |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/test_f03_no_price_leak.py`, `tests/integration/test_part_open_latency.py` · fixtures: `client`, `fake_sql_client`, `user_me`, `user_price`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F03-1 | Given the price fixture and `user_me`, when every GET route of the part is called (proves BR-09) | `test_f03_ac1_no_price_for_me` | `23321.5011`, `373144.02` | no response text contains `23321` or `373144` |
| AC-F03-2 | Given `user_price` | `test_f03_ac2_price_for_viewer` | same fixture | the `sell_back` response contains `23321.5011` |
| AC-F03-3 | Given the dev app, when 30 timed pairs run (proves PRD A.6) | `test_f03_ac3_latency_p95` | ten parts, 3 rounds | p95 of pair time < 5.0 s |
| AC-F03-4 | Given the repository, when the runbook is read | `test_f03_ac4_runbook_headings` | file text | contains the seven headings of step 3, in that order |

Integration / evaluation checks (human, dev): run the review-time protocol with 2 to 3 MEs and paste the table in the pull request (EX-v3-4); the Product Owner confirms the PoC success table of PRD A.7: every part has a recommendation (963 of 963), both examples give Rework, review time (median), agreement share.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** adding time tracking to the app; load tests beyond 30 calls; alert rules.

**How a human tests it:** 1) Run the unit test. 2) Run the latency test against the dev app. 3) Hold one stopwatch session with an ME using the protocol.

---

## 5. Change log

| Date | Change | Features | Source (PRD / CR) | Approved by |
|---|---|---|---|---|
| 2026-12-03 | Initial set | all | PRD-001 | |
