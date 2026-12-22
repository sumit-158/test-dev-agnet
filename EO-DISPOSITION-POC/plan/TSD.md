# TSD — Risk Inventory Disposition Intelligence Platform, PoC (EO-DISPOSITION-POC) — Technical Solution Design

| Field | Value |
|---|---|
| Document | TSD-EO-DISPOSITION-POC |
| Version | 1.0 |
| Status | Approved |
| Source PRD(s) | PRD-001 v3.1 (Addendum A, PoC scope, 2026-12-02) |
| Approved by / date | Sumit / 22-12-2026 |
| Planner model | databricks-claude-sonnet-5-5 |
| Context library version | 2026.12.02-1 |
| Feature sets | v1 … v3 (see §14) |

---

## 1. Overview

**Product summary:** The product prepares, for every risk-inventory part in the PoC scope, the facts and a rules-based disposition recommendation (Rework, Sell back to CM, Keep for future demand, Scrap) with reasons. Manufacturing Engineers (ME) open a Databricks App, see the analysis behind each of the four routes, and accept, change or reject the recommendation with a comment. Inventory Control (IC) sees progress. The recommendation and the ME decision are stored separately (BR-12). No AI or language model is used; every recommendation is produced by the four rules R1 to R4 of PRD A.3. The aim is to bring the review of one part from about 30 minutes to about 5 minutes (PRD G1).

**In scope (all PRDs):**
- Population: LE report April 2026, `main_category = 'Risk'`, plants 8200 and 2900, excess value (18-month demand) of EUR 10,000 or more: 963 parts, EUR 43,456,747 excess value (checked, §18).
- FR-001 intake (existing prepared tables), FR-002 ranking by excess value, FR-003 part intelligence view, FR-004 recommendation, FR-005 rationale, FR-006 ME review (accept, change, reject with comment), FR-008 append-only decision history, FR-009 filters (plant, route, status) plus search and sort (PRD A.8).
- Daily preparation job for the data layer, ME worklist (SCR-01), part review (SCR-02), IC progress view (SCR-03).

**Out of scope:**
- FR-007 execution tracking and GPM routing (PRD A.1, A.2: deferred).
- FR-010 reporting and trend dashboards beyond the IC progress view (PRD A.2).
- AIR-001 to AIR-004, any AI function, LLM call or agent (PRD A.1: rules-based).
- Supplier portal, supplier negotiation, automatic execution, SAP master-data updates, forecast generation (PRD §10).
- Vendor return terms, supplier rework quotes and internal rework cost: no data source, supplied by people (library `eo_disposition_data.md`).
- Any other SAP source or other teams' E&O tables (PRD A.5).

## 2. Architecture

### 2.1 System context — who and what the product talks to

```mermaid
flowchart LR
  me(["Manufacturing Engineer"]) -->|"reviews parts and saves decisions"| core
  ic(["Inventory Control"]) -->|"follows progress"| core
  subgraph product["EO Disposition PoC - Databricks workspace, catalog sandbox_others"]
    core["Disposition app and daily preparation"]
  end
  poc[("eo_disposition_poc: uploaded snapshots and two SAP views")] -->|"read only"| core
  core -->|"append ME decision"| dec[("disposition_decision")]
  core -->|"group membership lookup"| scim[["Databricks workspace groups"]]
```

| External party / system | Direction | Interface | Frequency | Owner |
|---|---|---|---|---|
| `sandbox_others.eo_disposition_poc` snapshots (SRC-01 to SRC-09) | in | Unity Catalog tables and views, read only | daily preparation reads; sources themselves change monthly or on upload | Operations Intelligence |
| SAP BOM and material master views (SRC-03, SRC-04) | in | views over `gops_dev.test.sap_extract_*`, filtered reads | daily | Supply Chain Analytics |
| `disposition_decision` (T-12) | out | `INSERT` through the SQL warehouse | per ME action | Operations Intelligence |
| Workspace groups `eo_poc_me`, `eo_poc_ic`, `eo_poc_price_viewers` | in | Databricks SDK group lookup (EXT-02) | per session, cached 5 minutes | Workspace admins |

### 2.2 Component architecture — the building blocks

```mermaid
flowchart TB
  subgraph src["Sources - eo_disposition_poc, treated as bronze"]
    S1[("SRC-01 to SRC-09")]
  end
  subgraph prep["Daily preparation - JOB-01"]
    N2["nb_02 prepare scope"]
    N3["nb_03 prepare bom"]
    N4["nb_04 prepare recommendation"]
    N5["nb_05 create gold views"]
  end
  subgraph store["Storage - Unity Catalog"]
    SIL[("silver: T-01 to T-04")]
    GLD[("gold: T-05 to T-11")]
    DEC[("T-12 disposition_decision")]
  end
  subgraph serve["Serving"]
    APP["APP-01 Databricks App: FastAPI and React"]
  end
  S1 --> N2 --> SIL
  S1 --> N3 --> SIL
  SIL --> N4 --> GLD
  GLD --> N5
  GLD --> APP
  SIL --> APP
  APP -->|"append"| DEC
  DEC --> GLD
```

| Component | Type | Responsibility | Module (§4) | Feature set |
|---|---|---|---|---|
| JOB-01 `eo_poc_prepare_daily` | job | Runs nb_02, nb_03, nb_04, nb_05 in order, daily, tag `project_id` | `data_prep` | v1 |
| nb_02_prepare_scope | notebook | Writes T-01 scope part and T-04 CM price match | `data_prep` | v1 |
| nb_03_prepare_bom | notebook | Writes T-02 BOM components and T-03 where-used targets | `data_prep` | v1 |
| nb_04_prepare_recommendation | notebook | Applies R1 to R4; writes T-05, T-06, T-07 | `data_prep` | v1 |
| nb_05_create_gold_views | notebook | Creates views T-08 to T-11 | `data_prep` | v1 |
| nb_01_test_data_contract | notebook (test) | SQL assertions that pin the data layer | `data_prep` | v1 |
| APP-01 `eo-disposition-app` | Databricks App | API-01 to API-08, SCR-01 to SCR-03 | `access`, `worklist`, `part_review`, `decisions`, `progress` | v2, v3 |
| nb_06_report_poc_acceptance | notebook | PoC success report (PRD A.7) | `deploy` | v3 |

### 2.3 Data flow and lineage — how data moves, table by table

```mermaid
flowchart LR
  LE[("SRC-01 le_202604")] -->|"nb_02 filter Risk, plants, EUR 10000"| T01[("T-01 scope_part")]
  SD[("SRC-02 supply_demand")] -->|"nb_02 demand, last consumption"| T01
  MP[("SRC-04 v_material_plant")] -->|"nb_02 price, procurement, lead time"| T01
  EOL[("SRC-07 teamcenter_eol_parts")] -->|"nb_02 is_eol"| T01
  CM[("SRC-06 cm_price_list_2025")] -->|"nb_02 parse, rank"| T04[("T-04 cm_price_match")]
  BOM[("SRC-03 v_bom")] -->|"nb_03 level 1 for assemblies"| T02[("T-02 bom_component")]
  MP -->|"nb_03 component prices"| T02
  T01 --> T02
  T02 -->|"nb_03 where-used of significant component"| T03[("T-03 where_used_target")]
  BOM -->|"nb_03 child_id filter"| T03
  RW[("SRC-05 rework_old_new_part")] -->|"nb_03 reviewed before"| T03
  T01 --> T05[("T-05 fact_recommendation")]
  T02 --> T05
  T03 --> T05
  T04 --> T05
  T05 --> T06[("T-06 fact_route_check")]
  T05 --> T08["T-08 fact_worklist view"]
  T12[("T-12 disposition_decision")] --> T08
  MB[("SRC-09 consumption_mb51")] --> T09["T-09 fact_keep_movement_month view"]
  SC[("SRC-08 scrap_history")] --> T10["T-10 fact_scrap_request view"]
  T05 --> T11["T-11 agg_bu_agreement view"]
  T08 -->|"API-02, API-03, API-08"| APP["APP-01"]
  T09 -->|"API-05"| APP
  T10 -->|"API-05"| APP
  APP -->|"API-06 append"| T12
```

| Step | From | To | Transformation | Run by | Built in |
|---|---|---|---|---|---|
| 1 | SRC-01, SRC-02, SRC-04, SRC-07 | T-01 | filter scope, join facts, map BU label | nb_02 | v1 / F-02 |
| 2 | SRC-06 | T-04 | parse price text, rank lowest first | nb_02 | v1 / F-02 |
| 3 | SRC-03, SRC-04, T-01 | T-02 | level-1 components, price share, significance | nb_03 | v1 / F-03 |
| 4 | SRC-03, SRC-02, SRC-04, SRC-05, T-02 | T-03 | where-used of the significant component, demand, rank | nb_03 | v1 / F-03 |
| 5 | T-01 to T-04 | T-05, T-06 | rules R1 to R4, checks per route, outcomes | nb_04 | v1 / F-04 |
| 6 | SRC-01 to SRC-09 dates | T-07 | one row per source with its date | nb_04 | v1 / F-04 |
| 7 | T-05, T-12, SRC-08, SRC-09 | T-08 to T-11 | views | nb_05 | v1 / F-05 |
| 8 | T-08 to T-11, T-01 to T-06 | APP-01 | read through API-02 to API-08 | APP-01 | v2 / F-03 to F-05 |
| 9 | APP-01 | T-12 | append one row per ME action | API-06 | v2 / F-06 |

### 2.4 Runtime flows — what happens, step by step

**Flow RF-01 — Daily preparation (happy path and failure)**

```mermaid
sequenceDiagram
  autonumber
  participant SCH as JOB-01 schedule
  participant N2 as nb_02
  participant N3 as nb_03
  participant N4 as nb_04
  participant N5 as nb_05
  participant UC as Unity Catalog
  SCH->>N2: start 06:30 Asia/Singapore
  N2->>UC: check sources not empty, overwrite T-01 and T-04
  N2-->>SCH: ok with row counts
  SCH->>N3: start after nb_02
  N3->>UC: read v_bom filtered, overwrite T-02 and T-03
  SCH->>N4: start after nb_03
  N4->>UC: overwrite T-05, T-06, T-07
  SCH->>N5: start after nb_04
  N5->>UC: create or replace views T-08 to T-11
  Note over SCH,N5: A failed check stops the run, tables keep the previous day, an email goes to the owner
```

| Step | Component | Input | Output | Error handling |
|---|---|---|---|---|
| 1 | nb_02 | SRC-01, SRC-02, SRC-04, SRC-06, SRC-07 | T-01 963 rows, T-04 | validation cell raises when a source has 0 rows or a key is null; no write happens |
| 2 | nb_03 | T-01, SRC-03, SRC-04, SRC-05 | T-02, T-03 | raises when T-01 has 0 assemblies; `INSERT OVERWRITE` is one transaction per table, so a failure keeps the earlier content |
| 3 | nb_04 | T-01 to T-04 | T-05 963 rows, T-06 7,704 rows, T-07 9 rows | raises when row count differs from T-01 |
| 4 | nb_05 | T-05, T-12, SRC-08, SRC-09 | views | raises on SQL error |

**Flow RF-02 — ME reviews a part and saves a decision**

```mermaid
sequenceDiagram
  autonumber
  actor U as ME
  participant APP as SCR-02
  participant A4 as API-04
  participant A5 as API-05
  participant A6 as API-06
  participant DB as T-12
  U->>APP: opens part 8200 1300-337-01
  APP->>A4: GET part
  A4-->>APP: facts, recommendation, four outcomes, checks
  U->>APP: opens Rework analysis
  APP->>A5: GET evidence REWORK
  A5-->>APP: components and where-used targets
  U->>APP: picks Accept with a comment
  APP->>A6: POST decision with seen recommendation
  A6->>DB: INSERT one row
  A6-->>APP: 201 decision and new status
  APP-->>U: toast Decision saved
  Note over A6,DB: 409 when the recommendation changed since the page was loaded, 403 for non-ME roles
```

| Step | Component | Input | Output | Error handling |
|---|---|---|---|---|
| 1 | API-04 | plant, material | part facts, recommendation, outcomes, route checks | 404 when the part is not in scope; 403 without ME or IC role |
| 2 | API-05 | plant, material, route | evidence rows for that route | 422 for an unknown route; price fields removed without price role |
| 3 | API-06 | me_decision, final_route, comment, seen recommendation | 201 with the stored row | 422 comment missing for CHANGED or REJECTED; 409 stale recommendation; 403 for IC |

**Flow RF-03 — IC follows progress:** SCR-03 calls API-08; the response is computed from T-08 and T-11 and holds counts, excess value by route and the list of differences. Error handling: 403 without IC or ME role; a warehouse timeout returns 503 with the message "The data could not be read. Try again."

### 2.5 Deliberately not used

- No ML model — no labelled history exists; the rules R1 to R4 meet the PoC criteria (PRD A.1).
- No AI function, LLM call or agent — PRD A.1 defers AIR-001 to AIR-004; skill `ai_agents` was therefore not loaded. §7 states "None".
- No new copy of `v_bom`, `v_material_plant` or any clean source (skill `data_engineering` §2): they are read in place.
- No Lakebase — the one write table T-12 already exists as a Unity Catalog Delta table; PoC volume is below 1,000 decisions.
- No AI/BI dashboard — the only wanted view is the IC progress view, delivered as SCR-03 in the app (PRD A.2).
- No use of `gops_dev.eo_silver`, `gops_dev.eo_gold`, `gops_dev.test_charlene` (Genie names them; PRD A.5 and library `eo_disposition_data.md` forbid them).
- No use of the Genie spaces, dashboards or `sandbox_hackaton` tables Genie listed: demo data or earlier designs, not governed sources.
- No rework cost estimate: no source; the screen shows "quote needed" (PRD A.8).

## 3. Technology decisions

| Area | Decision (exact) | Version / pin | Reason | Rejected alternatives |
|---|---|---|---|---|
| Language | Python | 3.11 | Team default; Databricks Apps and serverless notebooks support it | — |
| Data processing, notebooks | Spark SQL statements run with `spark.sql()` inside notebooks, serverless job compute | serverless | Set-based joins over 963 parts and one filtered BOM scan; skill `data_engineering` §8 default engine | DataFrame API (no gain), plain Python (no step needs it) |
| Data processing, glue | Plain Python in notebooks: widgets, row counts, logging | — | Glue only; data size is a few counts (`spark-and-python.md` §2) | pandas |
| Object type | Notebook writing physical Delta tables with `INSERT OVERWRITE`, plus plain views | — | `data_engineering` §2: multi-step dependency graph and existing physical tables; D-03 | Materialized views (existing objects are physical tables; the BOM scan makes incremental refresh impossible) |
| Storage | Unity Catalog Delta, catalog `sandbox_others` | — | PoC exception, `data_engineering` §3; `stages_and_approvals.md` | Lakebase Postgres |
| Backend | FastAPI on Databricks Apps | fastapi 0.115 | Template §11.1 | — |
| SQL access | `databricks-sql-connector` to a serverless SQL warehouse, app service principal | 3.5 | Parameterised SQL, small result sets | Statement Execution REST (more code) |
| App framework | FastAPI + React + Vite + Tailwind | react 18.3, vite 5.4, tailwindcss 3.4 | Template §11.1; skill `ui_ux_design` §10 | AppKit |
| Charts | Hand-built horizontal bars with Tailwind classes, no chart library | — | One small chart (PRD A.8) | recharts |
| LLM access | None | — | PRD A.1 | — |
| Testing | pytest; vitest; SQL assertion notebook | pytest 8.3, vitest 2.1 | §12 | — |
| Allowed libraries | Backend: `fastapi==0.115.*`, `uvicorn==0.32.*`, `pydantic==2.9.*`, `databricks-sdk==0.40.*`, `databricks-sql-connector==3.5.*`. Backend tests: `pytest==8.3.*`, `httpx==0.27.*`, `ruff==0.7.*`. Frontend: `react==18.3.*`, `react-dom==18.3.*`, `react-router-dom==6.28.*`, `lucide-react==0.460.*`, `@fontsource/inter==5.1.*`, `@fontsource/jetbrains-mono==5.1.*`, `vite==5.4.*`, `@vitejs/plugin-react==4.3.*`, `typescript==5.6.*`, `tailwindcss==3.4.*`, `postcss==8.4.*`, `autoprefixer==10.4.*`, `vitest==2.1.*`, `@testing-library/react==16.0.*`, `jsdom==25.*`. | pins as listed; lock files committed | The Builder may use nothing else | — |

## 4. Project modules

Layout follows §11.1. Project folder: `EO-DISPOSITION-POC/`. Modules (snake_case): `data_prep` (notebooks), `access` (config, SQL client, roles, app shell), `worklist`, `part_review`, `decisions`, `progress`, `deploy`.

| Layer (§11.1) | File | Responsibility | Built in |
|---|---|---|---|
| pipelines | `pipelines/notebooks/nb_01_test_data_contract.py` | SQL assertions on T-01 to T-11 | v1 / F-01 |
| pipelines | `pipelines/notebooks/nb_02_prepare_scope.py` | T-01, T-04 | v1 / F-02 |
| pipelines | `pipelines/notebooks/nb_03_prepare_bom.py` | T-02, T-03 | v1 / F-03 |
| pipelines | `pipelines/notebooks/nb_04_prepare_recommendation.py` | T-05, T-06, T-07 | v1 / F-04 |
| pipelines | `pipelines/notebooks/nb_05_create_gold_views.py` | T-08 to T-11 | v1 / F-05 |
| deploy | `resources/jobs.yml`, `databricks.yml`, `pyproject.toml` | JOB-01, bundle targets, project metadata | v1 / F-06 |
| core | `backend/main.py`, `backend/config.py`, `backend/models.py`, `app.yaml`, `requirements.txt` | app factory, settings, Pydantic models, App start command, pinned libraries | v2 / F-01 |
| repositories | `backend/repositories/sql_client.py` | one function `run_query`, the only place that opens a warehouse connection | v2 / F-01 |
| services | `backend/services/access_service.py` | role and price-viewer resolution (EXT-02) | v2 / F-01 |
| routers | `backend/routers/me.py` | API-01 | v2 / F-01 |
| frontend | `frontend/src/` shell: `App.tsx`, `api.ts`, `tokens.css`, `components/AppShell.tsx`, `components/Chip.tsx` | layout, tokens, API client, role gate | v2 / F-02 |
| repositories, services, routers | `worklist_repository.py`, `worklist_service.py`, `routers/worklist.py` | API-02, API-03 | v2 / F-03 |
| repositories, services, routers | `part_repository.py`, `part_service.py`, `routers/parts.py` | API-04 | v2 / F-04 |
| repositories, services | `evidence_repository.py`, `evidence_service.py`; route added to `routers/parts.py` | API-05 | v2 / F-05 |
| repositories, services, routers | `decision_repository.py`, `decision_service.py`, `routers/decisions.py` | API-06, API-07 | v2 / F-06 |
| frontend | `pages/WorklistPage.tsx`, `components/RouteSummary.tsx`, `components/WorklistTable.tsx` | SCR-01 | v2 / F-07 |
| frontend | `pages/PartReviewPage.tsx`, `components/OutcomeCards.tsx`, `components/RouteAnalysis.tsx`, `components/DecisionPanel.tsx` | SCR-02 | v2 / F-08 |
| repositories, services, routers | `progress_repository.py`, `progress_service.py`, `routers/progress.py` | API-08 | v3 / F-01 |
| frontend | `pages/ProgressPage.tsx` | SCR-03 | v3 / F-02 |
| deploy | `resources/app.yml`, `docs/grants.sql` | APP-01 bundle resource, permissions and the grants of §8 | v3 / F-03 |
| pipelines | `pipelines/notebooks/nb_06_report_poc_acceptance.py` | PRD A.7 report | v3 / F-04 |
| docs | `docs/RUNBOOK.md` | runbook and review-time protocol | v3 / F-05 |

### Screens (skill `ui_ux_design`)

Devices: desktop only (PRD names no tablet, mobile or shop-floor device; `ui_ux_design` rule overridden by the planner rule, D-26).

| Screen | Name | Archetype | Primary action | User story (PRD) | Features |
|---|---|---|---|---|---|
| SCR-01 | Worklist | Overview + List | Open the part with the highest excess value | ME and IC see the value at risk and pick the next part (FR-002, FR-009, A.8 Worklist) | v2/F-07 |
| SCR-02 | Part review | Review / approve | Save decision | ME checks the evidence of all four routes and accepts, changes or rejects (FR-003 to FR-006, A.8 Part review) | v2/F-08 |
| SCR-03 | Progress | Overview | Open a part that differs from the BU label | IC follows reviewed and open parts and differences (A.2, A.8 Progress) | v3/F-02 |

## 5. Data design

### 5.1 Catalogs and schemas per environment

| Environment | Catalog | Schemas | Notes |
|---|---|---|---|
| dev (PoC) | `sandbox_others` | `eo_disposition_poc` (sources, T-12), `eo_disposition_silver`, `eo_disposition_gold` | Existing schemas; names kept (D-02, D-17) |
| prod | N/A — PoC runs only in `sandbox_others` (library `stages_and_approvals.md`: no production access in PoC) | — | — |

Code never hard-codes catalog names; it reads config keys `CATALOG` / `SCHEMA_*` (§10).

### 5.2 Data sources and tables

Uploaded snapshots (SRC-01, SRC-02, SRC-05 to SRC-09) are raw copies kept unchanged: they are treated as bronze. Row counts were checked on 2026-12-09 (§18).

| ID | Name / location | Layer | Purpose | Fed by | Used by | PII |
|---|---|---|---|---|---|---|
| SRC-01 | `eo_disposition_poc.le_202604` (67,987 rows; 963 in scope) | source (bronze) | LE report: risk lines, excess value, BU label | upload | T-01 | N |
| SRC-02 | `eo_disposition_poc.supply_demand_202605` (100,524 rows) | source (bronze) | demand 18 months, last consumption, EUR price | upload | T-01, T-03 | N |
| SRC-03 | `eo_disposition_poc.v_bom` (view, about 1.1 billion rows) | source (view) | BOM level 1 and where-used | `gops_dev.test.sap_extract_fact_bom` | T-02, T-03 | N |
| SRC-04 | `eo_disposition_poc.v_material_plant` (view, 838,293 rows for plants 8200 and 2900) | source (view) | standard price local currency, procurement type, lead time | `gops_dev.test.sap_extract_dim_material_plant` | T-01, T-02, T-03 | N |
| SRC-05 | `eo_disposition_poc.rework_old_new_part` (117 rows) | source (bronze) | pairs engineers reviewed | upload | T-03 | N |
| SRC-06 | `eo_disposition_poc.cm_price_list_2025` (3,026 rows) | source (bronze) | CM price list, confidential (BR-09) | upload | T-04 | N |
| SRC-07 | `eo_disposition_poc.teamcenter_eol_parts` (1,024 rows) | source (bronze) | end-of-life parts | upload | T-01 | N |
| SRC-08 | `eo_disposition_poc.scrap_history` (12,575 rows) | source (bronze) | earlier scrap requests; user columns are masked pseudonyms and are never selected | upload | T-10 | masked |
| SRC-09 | `eo_disposition_poc.consumption_mb51` (147 rows, 8 distinct parts) | source (bronze) | goods movements; user columns are masked pseudonyms and are never selected | upload | T-09 | masked |
| T-01 | `eo_disposition_silver.scope_part` (963 rows) | silver | one row per plant and part in scope with facts | SRC-01, 02, 04, 07 | T-02, T-03, T-05, API-04 | N |
| T-02 | `eo_disposition_silver.bom_component` | silver | direct components (level 1) of assemblies in scope with price share | SRC-03, SRC-04, T-01 | T-03, T-05, API-05 | N |
| T-03 | `eo_disposition_silver.where_used_target` (4,251 rows) | silver | where-used list of the significant component | SRC-02, 03, 04, 05, T-02 | T-05, API-05 | N |
| T-04 | `eo_disposition_silver.cm_price_match` | silver | CM price rows for parts in scope; confidential | SRC-06, T-01 | T-05, API-05 | N |
| T-05 | `eo_disposition_gold.fact_recommendation` (963 rows) | gold | one recommendation per part, outcomes with money | T-01 to T-04 | T-06, T-08, T-11, API-04 | N |
| T-06 | `eo_disposition_gold.fact_route_check` (7,704 rows) | gold | checks per route and part | T-05 | API-04, API-05 | N |
| T-07 | `eo_disposition_gold.dim_source_date` (9 rows) | gold | date of each source | nb_04 | API-02, API-04 | N |
| T-08 | `eo_disposition_gold.fact_worklist` (view, 963 rows) | gold view | worklist row with review status | T-01, T-05, T-12 | API-02, API-03, API-08 | N |
| T-09 | `eo_disposition_gold.fact_keep_movement_month` (view) | gold view | goods issues per month, this plant and other plants | SRC-09, T-01 | API-05 | N |
| T-10 | `eo_disposition_gold.fact_scrap_request` (view) | gold view | scrap requests for parts in scope | SRC-08, T-01 | API-05 | N |
| T-11 | `eo_disposition_gold.agg_bu_agreement` (view) | gold view | agreement with BU label per plant and route | T-05 | API-08, nb_06 | N |
| T-12 | `eo_disposition_poc.disposition_decision` (0 rows) | app (append-only) | ME decision per action | API-06 | T-08, API-07 | `decided_by` holds the SSO login (D-06) |

```mermaid
erDiagram
  SCOPEPART ||--o{ BOMCOMPONENT : "has components"
  SCOPEPART ||--o{ WHEREUSED : "has targets"
  SCOPEPART ||--o| RECOMMENDATION : "gets"
  RECOMMENDATION ||--o{ ROUTECHECK : "explained by"
  SCOPEPART ||--o{ CMPRICE : "may have"
  SCOPEPART ||--o{ DECISION : "reviewed in"
```

## 6. APIs

### 6.1 APIs we build

All routes need the workspace SSO identity forwarded by Databricks Apps (`X-Forwarded-Email`). Routes return 403 for users in none of the groups `ME_GROUP`, `IC_GROUP`. Route names are the strings `KEEP_FUTURE_DEMAND`, `REWORK`, `SELL_BACK_CM`, `SCRAP`; the ME may also pick `SELL_BACK_VENDOR` (PRD A.3).

| ID | Method + path | Purpose | Request (main fields) | Response (main fields) | Auth | Built in |
|---|---|---|---|---|---|---|
| API-01 | `GET /api/me` | who is the user, which role | — | `200 {email: str, roles: [str], can_decide: bool, can_see_prices: bool}` | workspace SSO | v2 / F-01 |
| API-02 | `GET /api/worklist/summary` | totals, per route, reviewed count, source dates | — | `200 {parts_total, excess_eur_total, reviewed_parts, routes: [{route, parts, excess_eur}], sources: [{name, date}]}` | ME or IC | v2 / F-03 |
| API-03 | `GET /api/worklist` | list with filters, search, sort | query `plant, route, status, q, sort, dir, page, page_size` | `200 {total, items: [{plant, material, material_desc, stock_qty, excess_value_eur, recommended_route, rework_possible, sell_back_possible, keep_possible, scrap_possible, bu_disposition, bu_agrees, review_status, has_data_gap}]}` | ME or IC | v2 / F-03 |
| API-04 | `GET /api/parts/{plant}/{material}` | part facts, recommendation, four outcomes, checks | — | `200 {facts, recommendation, outcomes: [{route, money_label, amount_eur, note}], checks: [{route, check_no, check_name, result, detail}], sources}` / `404` | ME or IC | v2 / F-04 |
| API-05 | `GET /api/parts/{plant}/{material}/evidence/{route}` | the data behind one route | query `window_months` (keep), `include_all` (rework) | `200` route-specific body (see v2/F-05) / `404` / `422` | ME or IC | v2 / F-05 |
| API-06 | `POST /api/parts/{plant}/{material}/decisions` | store one ME decision | `{me_decision, final_route, selected_candidate_pn, comment, seen_recommended_route}` | `201 {decision_id, review_status, decided_at}` / `403` / `409` / `422` | ME | v2 / F-06 |
| API-07 | `GET /api/parts/{plant}/{material}/decisions` | decision history, newest first | — | `200 {items: [{decided_at, decided_by, me_decision, recommended_route, final_route, selected_candidate_pn, comment}]}` | ME or IC | v2 / F-06 |
| API-08 | `GET /api/progress` | IC progress | — | `200 {reviewed, open, accepted, changed, rejected, agreement, excess_by_route, differences: [...]}` | ME or IC | v3 / F-01 |

### 6.2 External APIs we use

| ID | API / service | Provider | Endpoint / name | Purpose | Auth | If unavailable |
|---|---|---|---|---|---|---|
| EXT-01 | Databricks SQL warehouse | Databricks | warehouse id in config key `WAREHOUSE_ID` | all reads and the one write | app service principal | 503 `{"detail": "The data could not be read. Try again."}` |
| EXT-02 | Workspace users and groups | Databricks SDK `WorkspaceClient().users.list(filter='userName eq "<email>"', attributes="userName,groups")` | groups `eo_poc_me`, `eo_poc_ic`, `eo_poc_price_viewers` | roles and price visibility of the signed-in user | app service principal | 503; roles are never assumed |

## 7. AI components (skill `ai_agents`)

None — the PoC is rules-based (PRD A.1). No model call, AI Function, agent or prompt exists. AIR-001 to AIR-004 are deferred; the ME decisions stored in T-12 become the history for a later AI phase.

## 8. Security and access

| Principal | Resource | Privilege | Why |
|---|---|---|---|
| Job service principal `sp-eo-poc-job` | `sandbox_others.eo_disposition_poc` | `USE SCHEMA`, `SELECT` | read sources (read-only on all source data, PRD A.6) |
| `sp-eo-poc-job` | `sandbox_others.eo_disposition_silver`, `sandbox_others.eo_disposition_gold` | `USE SCHEMA`, `SELECT`, `MODIFY`, `CREATE TABLE`, `CREATE VIEW` | write T-01 to T-11 |
| App service principal `sp-eo-poc-app` | `sandbox_others.eo_disposition_silver`, `sandbox_others.eo_disposition_gold` | `USE SCHEMA`, `SELECT` | read |
| `sp-eo-poc-app` | `sandbox_others.eo_disposition_poc.disposition_decision` | `SELECT`, `MODIFY` | append ME decisions (only `INSERT` is issued) |
| `sp-eo-poc-app` | `sandbox_others.eo_disposition_poc` source tables | `USE SCHEMA`, `SELECT` on `consumption_mb51`, `scrap_history` (views T-09, T-10 read them) | read |
| `sp-eo-poc-app` | SQL warehouse `WAREHOUSE_ID` | `CAN USE` | run queries |
| Group `eo_poc_me` | APP-01 | `CAN USE`; may call API-06 | Manufacturing Engineers |
| Group `eo_poc_ic` | APP-01 | `CAN USE`; read only | Inventory Control |
| Group `eo_poc_price_viewers` | price fields in API-04, API-05 | in-app check | BR-09, D-05 |

Contract prices (`sell_back_unit_price`, `sell_back_recovery`, `cm_price_match.unit_price`, `unit_price_raw`) are confidential (BR-09). The app removes them from every response unless `can_see_prices` is true. The columns `reason`, `detail` and `check_name` never contain a price. Masked user columns in SRC-08 and SRC-09 are never selected.

Secrets: none. The app uses app resources (warehouse) and the platform identity; the job uses a service principal. No secret scope is needed. No secrets in code or config files.

## 9. Non-functional requirements

| Area | Target | How verified |
|---|---|---|
| Latency | API-04 p95 below 3 s on the warehouse; page shows facts and recommendation within 5 s (PRD A.6) | v2/F-04 integration test times 20 calls; v2/F-08 human check |
| Volume | 963 parts, 7,704 checks, 4,251 where-used rows, fewer than 10 users | `nb_01_test_data_contract` row counts |
| Daily preparation | whole job under 30 minutes; per part under 60 seconds (PRD A.6) | v1/F-06 job run duration |
| BOM reads | `v_bom` is read only with filters on `top_level_id` (assemblies in scope) and `child_id` (significant components), level 1 only; 2 reads per run (D-22) | EXPLAIN in v1/F-03 |
| Availability | Business hours; service window Monday to Friday 07:00 to 19:00 Asia/Singapore (assumed, D-15) | runbook |
| Cost | Serverless job and warehouse; no model calls | none to verify |

## 10. Environments and deployment

Deployed with a Databricks Asset Bundle (`databricks.yml`) to target `dev` only; a `prod` target is N/A in the PoC (D-17).

| Config key | dev value | prod value |
|---|---|---|
| `CATALOG` | `sandbox_others` | N/A — PoC |
| `SCHEMA_POC` | `eo_disposition_poc` | N/A — PoC |
| `SCHEMA_SILVER` | `eo_disposition_silver` | N/A — PoC |
| `SCHEMA_GOLD` | `eo_disposition_gold` | N/A — PoC |
| `WAREHOUSE_ID` | set by bundle variable `warehouse_id` (app resource) | N/A — PoC |
| `ME_GROUP` | `eo_poc_me` | N/A — PoC |
| `IC_GROUP` | `eo_poc_ic` | N/A — PoC |
| `PRICE_VIEWER_GROUP` | `eo_poc_price_viewers` | N/A — PoC |
| `DISPLAY_TIMEZONE` | `Asia/Singapore` | N/A — PoC |
| `JOB_ALERT_EMAIL` | set by bundle variable `alert_email` | N/A — PoC |
| `MB51_WINDOW_END` | `2026-05-01` (first day of the last month shown: the MB51 extract month, D-27) | N/A — PoC |

## 11. Universal context (team standards every feature follows)

Taken from the context library (`core/dos_and_donts.md`, `business/*`) and the skills `data_engineering` and `ui_ux_design`. Project-specific exceptions: (1) table and view names keep the existing names (`scope_part`, `fact_*`, `agg_*`, `dim_source_date`) instead of the `{layer}_{entity}` pattern, because they exist (D-02); (2) notebooks follow `references/notebook-style.md`; (3) time zone is `Asia/Singapore` (D-15).

### 11.1 Backend folder structure (FastAPI on Databricks Apps)

```
EO-DISPOSITION-POC/
  backend/
    main.py              app factory: routers registered, static frontend served
    config.py            settings from environment / app resources; fails fast if a required key is missing
    models.py            Pydantic request / response models (one per API in §6.1)
    routers/             one file per resource: HTTP only — validate, call a service, return
    services/            business logic; no SQL, no HTTP
    repositories/        all data access (SQL on Unity Catalog); one file per table group
    agents/              N/A — no agents (§7)
  frontend/              React + Vite + Tailwind; build output copied to backend/static/
  pipelines/             notebooks (bronze → silver → gold)
  resources/             bundle resources (jobs.yml, app.yml)
  docs/                  RUNBOOK.md
  tests/
    unit/                mirrors backend/ (fakes for Databricks access)
    integration/         marker `integration`; real tables in dev
  databricks.yml
  pyproject.toml
```

Layer rule: routers → services → repositories. A router never runs SQL; a repository never contains business logic.

### 11.2 Coding conventions

- **Naming:** files and functions `snake_case`; classes `PascalCase`; API paths `/api/{plural-resource}`; tests `test_{feature_id}_{ac_id}_{behaviour}`; notebooks `nb_{NN}_{verb}_{object}`; notebook functions `fx_{verb}_{object}`.
- **Style:** ruff, line length 100; type hints on all public functions. Notebooks: cell order of `references/notebook-style.md` (header, parameters, functions, input validation, business logic, `fx_main`, optional hand-off); no `SELECT *`.
- **Errors:** `ValueError` for bad input (→ 422), `PermissionError` (→ 403), not found → 404; stale recommendation → 409; never swallow exceptions.
- **Logging:** `logging.getLogger(__name__)`; no PII or secrets in logs; never log a price.
- **Time:** timestamps stored in UTC; displayed in `Asia/Singapore`; source dates shown as dates.
- **Secrets:** Databricks secret scopes or app resources only — never in code or config files.
- **Dependencies:** only §3 "Allowed libraries".
- **Audit columns:** every silver and gold table written by a notebook ends with `ETL_LOADDATE` DATE and, where the source is a snapshot, `SOURCE_SNAPSHOT_DATE` DATE (skill `data_engineering` §6).
- **UI:** tokens, layout and copy follow skill `ui_ux_design` §3, §4, §6, §8; colours only as `--asm-*` variables or `asm.*` Tailwind tokens.

## 12. Testing strategy

| Level | Tool | Location | Runs where | Notes |
|---|---|---|---|---|
| Unit (backend) | pytest | `tests/unit/` | sandbox / CI | Databricks access replaced by `fake_sql_client` in `tests/conftest.py` |
| Unit (frontend) | vitest | `frontend/src/**/*.test.tsx` | sandbox / CI | API client mocked |
| Data contract | notebook `nb_01_test_data_contract` (SQL assertions) | `pipelines/notebooks/` | dev workspace | runs before and after v1 changes |
| Integration | pytest, marker `integration` | `tests/integration/` | dev workspace | real tables, read-only except one decision test on a copy key |
| Agent evaluation | N/A — no model call | — | — | — |

Shared fixtures (`tests/conftest.py`):
- `fake_sql_client`: object with `run_query(sql: str, params: dict) -> list[dict]` that returns rows registered by `fake_sql_client.add(match: str, rows: list[dict])`; unmatched SQL raises `AssertionError("unexpected SQL")`.
- `user_me`: `{"email": "me.test@example.com", "roles": ["ME"], "can_decide": True, "can_see_prices": False}`.
- `user_ic`: same with `roles ["IC"]`, `can_decide False`.
- `user_price`: `user_me` with `can_see_prices True`.
- `worklist_rows`: three rows for `8200|1300-337-01` (REWORK, EUR 676,411.45, 7 units), `8200|1199-933-01` (KEEP_FUTURE_DEMAND, EUR 638,081.67, 6 units), `2900|MC106S10200` (SCRAP, EUR 1,001,951.08, 52 units).
- `part_1300_337_01`: facts and checks of golden example 2 (v2/F-04 §8).

## 13. Observability and operations

Traces: N/A — no model call. Alerts: JOB-01 failure sends an email to `JOB_ALERT_EMAIL`. App logs go to the Databricks App log stream. Runbook: `docs/RUNBOOK.md` (v3/F-05): rerun of JOB-01, reading a failed check, the review-time protocol for 2 to 3 MEs (D-11).

## 14. Feature-set roadmap

| Set | Goal (what works after this set) | Features | Depends on | Exit criteria |
|---|---|---|---|---|
| v1 — PoC engine | Every part in scope has a recommendation, reasons and route checks, rebuilt daily from code; both worked examples give the expected result | F-01 … F-06 | — | EX-v1-1 to EX-v1-5 (FEATURES_V1 §2) |
| v2 — PoC ME review | An ME opens the worklist, reviews a part with the analysis of all four routes and saves accept, change or reject with a comment | F-01 … F-08 | v1 | EX-v2-1 to EX-v2-5 |
| v3 — PoC progress and hand-over | IC sees progress; the app is deployed to dev; the PoC success report (PRD A.7) runs; the runbook exists | F-01 … F-05 | v2 | EX-v3-1 to EX-v3-4 |

All three sets belong to the PoC stage (library `stages_and_approvals.md`); MVP and Prod are not planned here.

## 15. Traceability (PRD → design → features)

| PRD requirement | TSD section | Feature(s) |
|---|---|---|
| FR-001 intake of LE report (A.2) | §5.2 SRC-01, T-01 | v1/F-02 |
| FR-002 prioritisation by excess value (A.2) | T-01, T-08, API-03 | v1/F-02, v2/F-03, v2/F-07 |
| FR-003 part intelligence view (A.8 key facts) | T-01, API-04 | v1/F-02, v2/F-04, v2/F-08 |
| FR-004 recommendation support, R1 to R4 (A.3) | T-05, T-06 | v1/F-03, v1/F-04 |
| FR-005 rationale and per-route analysis (A.3, A.8) | T-02, T-03, T-04, T-06, T-09, T-10, API-04, API-05 | v1/F-03, v1/F-04, v1/F-05, v2/F-04, v2/F-05, v2/F-08 |
| FR-006 ME review accept, change, reject (A.1, A.2) | T-12, API-06 | v2/F-06, v2/F-08 |
| FR-008 append-only decision history (A.2) | T-12, API-07 | v2/F-06, v2/F-08 |
| FR-009 filters plant, route, status; search; sort (A.2, A.8) | API-03 | v2/F-03, v2/F-07 |
| IC progress view (A.2, A.8 Progress) | API-08, T-11 | v3/F-01, v3/F-02 |
| A.4 worked examples | T-05, T-03 | v1/F-01, v1/F-04, v3/F-04 |
| A.6 non-functional (5 s, BOM filter, source dates, read-only, roles, audit) | §9, §8, T-07 | v1/F-01, v1/F-03, v1/F-06, v2/F-01, v2/F-04 |
| A.7 success criteria | §9 | v3/F-04, v3/F-05 |
| A.9 significance rule | D-04 | v1/F-03 |
| A.9 contract price visibility (BR-09) | D-05, §8 | v2/F-01, v2/F-05 |
| AIR-005 human review of every recommendation | API-06 | v2/F-06 |
| AIR-001 to AIR-004, FR-007, FR-010 beyond progress, GPM routing | §1 Out of scope | none (deferred, PRD A.1, A.2) |

## 16. Decisions, risks, open questions

| ID | Type (decision / risk / question) | Statement | Status |
|---|---|---|---|
| D-01 | decision | Rules-based recommendation, no AI, no model call (PRD A.1). | decided |
| D-02 | decision | Reuse the 11 existing objects in `eo_disposition_silver` and `eo_disposition_gold` (T-01 to T-11) with their names and column shapes. Found by Genie One, verified by our own queries on 2026-12-09: 963 rows, rule counts 16 / 30 / 369 / 548, worked examples correct. Names stay although they differ from the `bronze / silver / gold` schema names of the skill. Reviewers confirm that these objects belong to this product and name the owner. | assumed — confirm |
| D-03 | decision | The code that produced T-01 to T-11 is not in the plan folder. v1 re-creates it as notebooks that overwrite the same tables with `INSERT OVERWRITE` (schema, comments and grants stay). Acceptance is the numbers in FEATURES_V1 §2; a difference stops the build and goes back to the Planner. | assumed — confirm |
| D-04 | decision | A.9: "clearly the largest and dominant" = the component with the largest share of the part's own standard price, where that share is at least 0.40 and at least 1.4 times the second largest share. Measured on the 183 assemblies: 161 have components and a price, 40 pass the rule, 16 end with a target that has demand. Constants `SIGNIFICANT_MIN_SHARE = 0.40`, `SIGNIFICANT_DOMINANCE_RATIO = 1.4`. The tech lead confirms the two numbers. | assumed — confirm |
| D-05 | decision | A.9 / BR-09: contract prices are shown only to members of the group `eo_poc_price_viewers` (Procurement group members plus MEs the Security Office approves). Everyone else sees "On the CM price list. Price hidden." Money summaries (SCR-01 totals, API-02) never include recovery values. The Security Office confirms the member list. | assumed — confirm |
| D-06 | question | `decided_by` stores the SSO login of the ME (audit, PRD A.6). Library BR-09 says personal data is not copied into PoC tables. Assumed: the login name is stored, shown only to ME and IC. The Security Office confirms or asks for a pseudonym. | assumed — confirm |
| D-07 | decision | Outcome money (PRD A.8): Rework = excess value kept = excess value × least(1, sum of demand of targets with demand ÷ stock) with the text "minus rework cost: quote needed"; Sell back = lowest CM unit price × stock (price viewers only); Keep = excess value held; Scrap = excess value written off. These are the existing columns of T-05. | decided |
| D-08 | risk | 120 of 963 parts (EUR 4.64M excess) have no row in supply and demand, so rule R3 cannot check consumption; 117 of them are recommended Scrap. 18 parts have no material-master row. Assumed: the rule result stays (PRD A.3); API-03 and API-04 return `has_data_gap = true` and the screens show the chip "Demand data missing". The PM confirms. | assumed — confirm |
| D-09 | risk | MB51 (SRC-09) holds 147 rows for 8 distinct parts only. The Keep view shows "No goods-movement extract for this part" for the other parts. A wider extract is needed before an MVP. | open |
| D-10 | decision | The CM price list does not state a currency and holds duplicate rows per part. T-04 ranks rows lowest price first; the app labels amounts "price-list currency (not stated)" and never adds them to EUR totals. | decided |
| D-11 | decision | Review time (A.7) is measured by a facilitator with a stopwatch in 2 to 3 sessions (protocol in `docs/RUNBOOK.md`); the app logs no timing and writes nothing but the decision (PRD A.6). | assumed — confirm |
| D-12 | decision | Roles by workspace groups: `eo_poc_me` may save decisions, `eo_poc_ic` reads. GPM routing is not built. | decided |
| D-13 | decision | Comment is required for CHANGED and REJECTED (3 to 1,000 characters), optional for ACCEPTED. CHANGED needs a `final_route` different from the recommended route. `selected_candidate_pn` is allowed only when `final_route = REWORK` and must be a target of T-03 with demand. | assumed — confirm |
| D-14 | decision | The current decision of a part is its latest row in T-12 (`decided_at`, then `decision_id`). The app only appends. API-06 returns 409 when `seen_recommended_route` differs from T-05. | decided |
| D-15 | decision | Display time zone `Asia/Singapore` for decision times and the service window Monday to Friday 07:00 to 19:00 (PRD §9 leaves both open). | assumed — confirm |
| D-16 | decision | Source dates come from T-07: LE 2026-04-30 (day assumed, month-end), supply and demand 2026-05-01, MB51, Teamcenter and scrap 2026-05-25, BOM 2026-11-02, material master 2026-11-03, CM price list 2025-11-04, rework list 2026-04-22. | decided |
| D-17 | decision | Deviation from the TSD template: only target `dev` (PoC, no production access). | decided |
| D-18 | decision | The only write is `INSERT INTO T-12` through the SQL warehouse; no Lakebase. | decided |
| D-19 | question | Genie One found no certified or governed definition of risk inventory, excess value or the four routes. The PM confirms that PRD A.3 and the library are the definitions of record. | open |
| D-20 | decision | JOB-01 cron `0 30 6 * * ?` at time zone `Asia/Singapore`, serverless, retries 1, timeout 60 minutes. | assumed — confirm |
| D-21 | decision | Library and skill do not conflict. Skill `data_engineering` §2 prefers a materialized view for SQL-only derivations; here a notebook is used because the target tables already exist as physical tables and the rework logic is a multi-step graph (BOM, where-used, rules). | decided |
| D-22 | risk | `v_bom` is unclustered (11.6 GB). JOB-01 reads it twice with level and key filters (BR-14). Accepted for a daily PoC job; EXPLAIN is attached in v1/F-03. | open |
| D-23 | risk | A component share can exceed 100% when the part's standard price is lower than its components (example: component 1020-701-01 at 119%). The screens show the number as stored with the note "above 100%: the part price is lower than its components". | open |
| D-24 | decision | The comment of `v_material_plant.plant_specific_material_status` names a table `le_shortlist_202604` that does not exist. The cross-plant status is read from `le_202604.x_plant_material_status` (library `sap_bom_data.md`). | decided |
| D-25 | decision | The ME may pick `SELL_BACK_VENDOR` when changing a recommendation (PRD A.3); the BU route `SELL_BACK` covers both sell-back routes when agreement is computed. | decided |
| D-26 | decision | Desktop only: the PRD names no tablet, mobile or shop-floor device. | decided |
| D-27 | decision | The Keep evidence windows (12 and 24 months) count back from `MB51_WINDOW_END` (the last month included: the MB51 extract month, 2026-05-01), not from today, because the extract is a snapshot. | assumed — confirm |

## 17. Change log

| Version | Date | Change | Sections | Source (PRD / CR) | Approved by |
|---|---|---|---|---|---|
| 1.0 | 2026-12-09 | Initial design | all | PRD-001 v3.1 | |

## 18. Sources consulted

**Library** (`/Volumes/sandbox_others/omnigent_test/planner_context`, version 2026.12.02-1): `VERSION`, `INDEX.md`, `core/dos_and_donts.md`, `core/glossary.md`, `templates/TSD_TEMPLATE.md`, `templates/FEATURE_SET_TEMPLATE.md`, `templates/notebook_skeleton.md`, `business/eo_disposition_process.md` (BR-11, BR-12), `business/eo_disposition_data.md`, `business/sap_bom_data.md` (BR-13 to BR-15), `business/sap_stock_and_material_data.md`, `business/data_confidentiality.md` (BR-09, BR-10), `business/plants_and_geography.md` (BR-08), `business/stages_and_approvals.md`, `business/refresh_and_service_levels.md`. Not relevant to this PRD and not applied: `business/sap_mrp_data.md` (BR-01, BR-02: no MRP data).

**Skills** (Unity Catalog): `sandbox_others.default.data_engineering` (with `references/delivery-specs.md`, `references/notebook-style.md`, `references/spark-and-python.md`), `sandbox_others.default.ui_ux_design`, `sandbox_others.default.asm_presentation` (with `references/design_flow_spec.md`, `references/deck_spec.md`). `sandbox_others.default.ai_agents` was listed and not loaded: no model call (§7).

**Genie One:** question "Which existing tables, metric views, dashboards, Genie spaces and certified or governed definitions cover E&O risk inventory disposition … Cite your sources." -> https://dbc-715176d6-3961.cloud.databricks.com/one/chat/threads/9292404a3f694537a30d8974a23913d2?o=7474650469892538 — outcome: `completed`. Genie reported no certified definition (D-19) and named the objects T-01 to T-11 (adopted, D-02), `gops_dev.eo_silver.*`, `gops_dev.test_charlene.*` metric views and decision table, five Genie spaces and several dashboards on `sandbox_hackaton` (not used, §2.5). Every number taken from Genie was re-checked with our own queries (below), except the dashboard and Genie-space inventory, which is reported by Genie, unverified.

**Our queries (dbsql, 2026-12-09):**
- `information_schema` tables and columns of `eo_disposition_poc`, `eo_disposition_silver`, `eo_disposition_gold` (10 + 4 + 7 objects; view definitions of T-08 to T-11 read).
- Row counts: `le_202604` 67,987; `supply_demand_202605` 100,524; `rework_old_new_part` 117; `cm_price_list_2025` 3,026; `teamcenter_eol_parts` 1,024; `scrap_history` 12,575; `consumption_mb51` 147 (8 distinct parts); `disposition_decision` 0; `v_material_plant` 838,293 rows for plants 8200 and 2900, unique on plant and material; `supply_demand_202605` 66,082 rows for plants 8200 and 2900, unique on plant and material.
- Scope: 963 parts (plants 8200 and 2900, Risk, excess ≥ EUR 10,000), EUR 43,456,747; 183 assemblies; all 963 carry a BU label; 843 have a supply-and-demand row, 945 a material-master row, 31 a CM price row, 19 an end-of-life row.
- T-05 by rule: R1 16 (EUR 1,877,786), R2 30 (1,371,405), R3 369 (15,832,114), R4 548 (24,375,442); T-06 pass counts 417, 406, 183, 161, 40, 16, 548, 31; T-03 4,251 rows; BU agreement 283 of 610 parts with a decided BU label.
- Worked examples: `8200|1240-730-01` component 1213-418-01 at 47.3% of SGD 167,921; targets 1265-550-01 (demand 11) and 1276-172-01 (demand 4) present, 1272-083-01 (demand 0) without demand; `8200|1300-337-01` five reviewed-before targets with demand, component 1213-418-01 at 55.1%.
- `v_bom` level-1 components: 1240-730-01 has 51, 1300-337-01 has 47; no duplicate rows at level 1.

**Existing objects found in the reuse check:** used — T-01 to T-11 (above), SRC-01 to SRC-09, T-12. Not used — `gops_dev.eo_bronze.*`, `gops_dev.eo_silver.le`, `gops_dev.eo_silver.supply_demand`, `gops_dev.test_charlene.*` (profile tables, metric views, `part_disposition_decision`), `sandbox_hackaton.eo_inventory.*`, the dashboards "E&O Inventory Decision Support" and "Plant 8200 – May vs June 2026", the five E&O Genie spaces (reasons in §2.5).

**Earlier project documents:** `/Volumes/sandbox_others/apps_sdd_dev_agent/sdd_docs` was not opened: the library already holds the E&O process and data notes, and the PRD is the first document of this product.

**Limitations:** none of the tools was missing. Package versions in §3 are pins set at planning time; the Builder commits lock files.
