# TSD — Risk Inventory Disposition Intelligence Platform, PoC (EO-DISPOSITION-POC) — Technical Solution Design

> **How this document is used**
>
> ```
> PRD(s) ──▶ Planner writes TSD.md + FEATURES_V1.md … FEATURES_Vn.md
>              │
>              ▼
>   Review in the Omnigent session (UI) ──▶ Pull request in ADO ──▶ Tech lead + product owner approve, merge
>              │
>              ▼
>   Builder builds FEATURES_V1.md feature by feature (one PR each) ──▶ then V2 … Vn
> ```
>
> - Feature sets are **incremental**: v1 is built and merged before v2 starts; each set leaves a working product.
> - The Builder implements the TSD and feature specs **literally**. Anything it would have to decide is a gap in
>   this document; the Builder stops and asks, and the Planner fixes the TSD or the feature set.
> - A change after approval = new TSD version (§17) + updated feature set(s) + re-approval in ADO.

| Field | Value |
|---|---|
| Document | TSD-EO-DISPOSITION-POC |
| Version | 1.0 |
| Status | Approved |
| Source PRD(s) | PRD-001 v3.1 (outline v1.0 + Addendum A, Gate 2 PoC scope, 2026-12-02) |
| Approved by / date | Sumit/08-12-2026 |
| Planner model | Sonnet 5.5 (databricks-claude-sonnet-5-5) |
| Context library version | 2026.12.02-1 |
| Feature sets | v1 … v3 (see §14) |

---

## 1. Overview

**Product summary:** A proof-of-concept web app (Databricks App) for Manufacturing Engineers (ME) and Inventory
Control (IC). Every night a job prepares, for each of the 963 risk-inventory parts in scope (plants 8200 and 2900,
excess value of EUR 10,000 or more, EUR 43.5M in total), a rules-based recommendation (Rework, Sell back to CM, Keep
for future demand or Scrap) together with the evidence for all four routes. The ME opens a part, checks the evidence
behind each route, and accepts, changes or rejects the recommendation with a comment. Every decision is kept as
history. IC sees a progress view. The goal is to cut the review from about 30 minutes to about 5 minutes per part
without taking the decision away from the ME.

**In scope (all PRDs):**
- FR-001 intake of the April 2026 LE report; FR-002 ranking by excess value; FR-003 part intelligence view;
  FR-004 rules R1 to R4; FR-005 reasons and per-route evidence; FR-006 ME review (accept, change, reject with comment);
  FR-008 append-only decision history; FR-009 filters by plant, recommended route and review status (plus search and sort).
- Three screens: ME worklist (SCR-01), part review (SCR-02), IC progress view (SCR-03).
- A daily preparation job; read-only on all source data; the only write is the ME decision.

**Out of scope:**
- FR-007 execution tracking and FR-010 trend reporting (PRD A.2: deferred), except the simple IC progress view.
- AIR-001 to AIR-004 (PRD A.1: rules only; no AI or language model).
- GPM routing, supplier portal, SAP master-data updates, automatic disposition execution (PRD §10, A.2).
- Recognising "Sell back to vendor" from data (no vendor return terms, PRD A.3); the ME can choose it when changing.
- Production deployment, SLA and alerting (library `stages_and_approvals.md`: PoC stage; these belong to MVP and Prod).
- Tablet and mobile layouts (the PRD names no such device).

## 2. Architecture

### 2.1 System context — who and what the product talks to

```mermaid
flowchart LR
  me(["ME - Manufacturing Engineer"]) -->|"reviews parts and decides"| core
  ic(["IC - Inventory Control"]) -->|"follows progress"| core
  subgraph product["EO disposition PoC - Databricks workspace"]
    core["Databricks App and daily preparation job"]
  end
  poc[("eo_disposition_poc - prepared tables and views")] -->|"daily read"| core
  sap[("Production SAP data - BOM and material master views")] -->|"through v_bom and v_material_plant"| poc
  core -->|"append ME decision"| dec[("disposition_decision")]
```

| External party / system | Direction | Interface | Frequency | Owner |
|---|---|---|---|---|
| `sandbox_others.eo_disposition_poc` tables (SRC-01, SRC-02, SRC-05 to SRC-09) | in | Unity Catalog tables read with SQL | daily read by JOB-01 | Operations Intelligence |
| `v_bom`, `v_material_plant` (SRC-04, SRC-03) | in | Unity Catalog views over production SAP tables | daily read by JOB-01 | Supply Chain Analytics |
| `disposition_decision` (T-11) | in and out | SQL INSERT by the app, SELECT by T-09 | per ME decision | Operations Intelligence |
| Databricks workspace identity (groups) | in | Databricks SDK `current_user.me()` with the user's token | per session, cached 5 min | Platform Lead |

### 2.2 Component architecture — the building blocks

```mermaid
flowchart TB
  subgraph src["Prepared sources - treated as bronze"]
    S1[("SRC-01 to SRC-09")]
  end
  subgraph prep["Daily preparation - JOB-01, Spark SQL notebooks"]
    NB01["nb_01 scope_part"]
    NB02["nb_02 rework_evidence"]
    NB03["nb_03 cm_price"]
    NB04["nb_04 recommendation"]
  end
  subgraph store["Unity Catalog - sandbox_others"]
    SV[("silver: T-01 to T-04")]
    GD[("gold: T-05, T-06, T-10 and views T-07, T-08, T-09, T-12")]
    DEC[("T-11 disposition_decision")]
  end
  subgraph serve["Serving - Databricks App APP-01"]
    API["FastAPI: API-01 to API-11"]
    UI["React: SCR-01, SCR-02, SCR-03"]
  end
  S1 --> NB01 --> SV
  NB01 --> NB02 --> SV
  NB01 --> NB03 --> SV
  SV --> NB04 --> GD
  GD --> API
  DEC --> GD
  API --> DEC
  API --> UI
```

| Component | Type | Responsibility | Module (§4) | Feature set |
|---|---|---|---|---|
| JOB-01 | job (Lakeflow Jobs, 4 notebook tasks) | Daily preparation: scope, rework evidence, CM price match, recommendation | `pipelines` | v1 |
| NB-00 | notebook (setup, run once and on change) | Creates schemas, tables and views | `pipelines` | v1 |
| NB-01 to NB-04 | notebooks | One writer per table (see §2.3) | `pipelines` | v1 |
| NB-05 | notebook (unit tests) | Tests the rule functions of NB-01 and NB-04 | `pipelines` | v1 |
| APP-01 | Databricks App (FastAPI + React) | Worklist, part review, decision, progress | `backend`, `frontend` | v2, v3 |
| API-01 to API-11 | HTTP routes | See §6.1 | `backend` | v2, v3 |

### 2.3 Data flow and lineage — how data moves, table by table

```mermaid
flowchart LR
  SRC01[("SRC-01 le_202604")] --> NB01["NB-01"]
  SRC02[("SRC-02 supply_demand_202605")] --> NB01
  SRC03[("SRC-03 v_material_plant")] --> NB01
  SRC07[("SRC-07 teamcenter_eol_parts")] --> NB01
  NB01 --> T01[("T-01 scope_part")]
  SRC04[("SRC-04 v_bom")] -->|"level 1, filtered by part"| NB02["NB-02"]
  T01 --> NB02
  SRC05[("SRC-05 rework_old_new_part")] --> NB02
  NB02 --> T02[("T-02 bom_component")]
  NB02 --> T03[("T-03 where_used_target")]
  SRC06[("SRC-06 cm_price_list_2025")] --> NB03["NB-03"]
  T01 --> NB03
  NB03 --> T04[("T-04 cm_price_match")]
  T01 --> NB04["NB-04"]
  T02 --> NB04
  T03 --> NB04
  T04 --> NB04
  NB04 --> T05[("T-05 fact_recommendation")]
  NB04 --> T06[("T-06 fact_route_check")]
  NB04 --> T10[("T-10 dim_source_date")]
  SRC09[("SRC-09 consumption_mb51")] --> T07[("T-07 view keep movement")]
  SRC08[("SRC-08 scrap_history")] --> T08[("T-08 view scrap request")]
  T05 --> T09[("T-09 view worklist")]
  T11[("T-11 disposition_decision")] --> T09
  T05 --> T12[("T-12 view BU agreement")]
  T09 -->|"API-01, API-02, API-10"| APP["APP-01"]
  T05 -->|"API-03, API-04"| APP
  APP -->|"API-09 INSERT"| T11
```

| Step | From | To | Transformation | Run by | Built in |
|---|---|---|---|---|---|
| 0 | — | schemas, T-01 to T-12 DDL | create objects | NB-00 | v1 / F-01 |
| 1 | SRC-01, SRC-02, SRC-03, SRC-07 | T-01 | filter Risk, plants 8200 and 2900, excess >= EUR 10,000; join demand, price, EOL; parse month and BU label | NB-01 | v1 / F-02 |
| 2 | SRC-04, SRC-03, SRC-05, SRC-02, T-01 | T-02, T-03 | BOM level 1 of assemblies, price shares, significant component, where-used targets with demand | NB-02 | v1 / F-03 |
| 3 | SRC-06, T-01 | T-04 | parse price text, rank rows per part | NB-03 | v1 / F-04 |
| 4 | T-01 to T-04 | T-05, T-06, T-10 | rules R1 to R4, reasons, route checks, route outcomes, source dates | NB-04 | v1 / F-05 |
| 5 | SRC-08, SRC-09, T-05, T-11 | T-07, T-08, T-09, T-12 | views over source and decision data | NB-00 | v1 / F-01 |

### 2.4 Runtime flows — what happens, step by step

**Flow RF-01 — ME reviews a part and records a decision**

```mermaid
sequenceDiagram
  autonumber
  actor U as ME
  participant APP as React app SCR-01 and SCR-02
  participant API as API-01 API-03 API-04 API-09
  participant GD as Gold T-09 T-05 T-06
  participant DEC as T-11 disposition_decision
  U->>APP: Opens the worklist and a part
  APP->>API: GET worklist, then GET part and route evidence
  API->>GD: SELECT prepared rows
  GD-->>API: rows
  API-->>APP: part facts, recommendation, four route outcomes
  U->>APP: Checks a route, then accepts, changes or rejects with a comment
  APP->>API: POST decision
  API->>DEC: INSERT one new row, never UPDATE
  API-->>APP: 201 decision and new status
  APP-->>U: Toast Decision saved, status changes in the list
  Note over API,DEC: If the INSERT fails the user sees the error and the form keeps the input
```

| Step | Component | Input | Output | Error handling |
|---|---|---|---|---|
| 1 | API-01 | filters, sort, page | summary rows | 422 on a bad filter value |
| 2 | API-03, API-04 | plant, material, route | facts, checks, evidence | 404 when the part is not in scope; prices hidden without the price group (D-06) |
| 3 | API-09 | decision fields | new T-11 row | 422 when a comment is missing or the route is not valid; 403 without the ME group; every action is a new row, there is no duplicate check |
| 4 | API-08 | plant, material | history list | 404 not in scope |

**Flow RF-02 — Daily preparation fails or sources are late**

```mermaid
sequenceDiagram
  autonumber
  participant JOB as JOB-01
  participant NB as Notebook task
  participant GD as Gold tables
  participant OWN as Job owner
  JOB->>NB: Run the task in order
  NB->>NB: Validate inputs - row count, keys, columns
  NB-->>JOB: Raise on the first failed check
  JOB->>OWN: Failure email, task name and check name
  Note over GD: Tables are only replaced after a task succeeds, so the app keeps showing yesterday's data
```

| Step | Component | Input | Output | Error handling |
|---|---|---|---|---|
| 1 | NB-0x validation cell | source tables | pass or raise | the notebook stops before writing; the previous table content stays |
| 2 | JOB-01 | failed task | failure email to `ALERT_EMAIL` | retry once after 10 minutes |

### 2.5 Deliberately not used

- No ML model and no LLM — PRD A.1 decides rules only; no labelled history exists (T-11 is empty). AI skill level 0.
- No streaming table, Auto Loader or bronze copies — the prepared sources are raw uploaded snapshots and two views; they are treated as bronze and not copied (skill `data_engineering` §1, §2).
- No materialized view for T-01 to T-06 — the BOM step needs a filter list built from T-01 and the source `v_bom` is a view over a production table that is not guaranteed to support incremental refresh; a notebook with an explicit filter is the team default for multi-step logic (skill §2).
- No Lakebase, no separate backend database — the decision table T-11 already exists in Unity Catalog and the volume is under 10,000 rows.
- No AI/BI dashboard and no Genie space — IC progress is one app screen (SCR-03); PRD A.2 defers trend dashboards.
- Not used, and why: `gops_dev.eo_silver.*`, `gops_dev.eo_gold.*`, `gops_dev.test_charlene.*` (PRD A.5 and library `eo_disposition_data.md`: other teams' work in progress); `sandbox_others.sap_test.ml_excess_obsolete_inventory_risk` (library BR-01: no `ml_*` tables); `sandbox_hackaton.*` demo tables and Genie spaces (demo data, empty disposition columns); the dashboard "E&O Inventory Decision Support" (built on the excluded `test_charlene` tables).
- No SAP CS12 / CS15 files — library BR-13 requires `v_bom`.
- No FX conversion — library BR-15 and BR-08: price shares are computed inside one plant in local currency; EUR amounts come from the LE report.

## 3. Technology decisions

| Area | Decision (exact) | Version / pin | Reason | Rejected alternatives |
|---|---|---|---|---|
| Language | Python (backend, notebooks) and TypeScript (frontend) | Python 3.11; TypeScript 5.6.3 | Team default (template) | — |
| Data processing | Spark SQL in notebooks run by one Lakeflow Job; the notebook Python is glue only (parameters, `spark.sql`, checks) | serverless compute | Skill `data_engineering` §2: multi-step dependency graph and controlled writes; skill `spark-and-python` §1: built-in SQL first, no UDF | Materialized views (see §2.5); pandas UDF (not needed, no pandas-only logic) |
| Storage | Unity Catalog managed Delta tables in `sandbox_others` | — | PoC objects live in `sandbox_others` (skill §3) | Lakebase Postgres (§2.5) |
| LLM access | None | — | PRD A.1 | — |
| App framework | FastAPI + React + Vite + Tailwind on Databricks Apps | see Allowed libraries | Template §11.1; PRD A.1 asks for a Databricks App | AppKit (not required) |
| Data access from the app | `databricks-sql-connector` on a serverless SQL warehouse, app service principal | 3.6.0 | Reads gold tables, one INSERT | SDK Statement Execution API (more code for the same result) |
| Testing | pytest (backend, notebooks run as SQL assertions in dev), Vitest (frontend) | pytest 8.3.4; vitest 2.1.8 | Template §12 | — |
| Allowed libraries | Backend: fastapi 0.115.6, uvicorn 0.32.1, pydantic 2.10.3, databricks-sdk 0.40.0, databricks-sql-connector 3.6.0, httpx 0.28.1 (tests only), pytest 8.3.4, ruff 0.8.4. Frontend: react 18.3.1, react-dom 18.3.1, react-router-dom 6.28.0, vite 5.4.11, typescript 5.6.3, tailwindcss 3.4.16, postcss 8.4.49, autoprefixer 10.4.20, vitest 2.1.8, @testing-library/react 16.1.0, jsdom 25.0.1. No chart library: the chart is inline SVG. Notebooks: PySpark of the serverless runtime, `datetime` | pins as listed | The Builder may use nothing else | — |

## 4. Project modules

The project follows the universal folder structure in §11.1. Project root folder: `EO-DISPOSITION-POC/`.

| Layer (§11.1) | File | Responsibility | Built in |
|---|---|---|---|
| pipelines | `pipelines/nb_00_create_objects.py` | NB-00: schemas, T-01 to T-06, T-10 tables; T-07, T-08, T-09, T-12 views | v1 / F-01 |
| pipelines | `pipelines/nb_01_build_scope_part.py` | NB-01: writes T-01 | v1 / F-02 |
| pipelines | `pipelines/nb_02_build_rework_evidence.py` | NB-02: writes T-02, T-03 | v1 / F-03 |
| pipelines | `pipelines/nb_03_build_cm_price.py` | NB-03: writes T-04 | v1 / F-04 |
| pipelines | `pipelines/nb_04_build_recommendation.py` | NB-04: writes T-05, T-06, T-10 | v1 / F-05 |
| pipelines | `pipelines/nb_05_test_recommendation.py` | NB-05: unit tests of the `fx_` rule functions | v1 / F-06 |
| config | `databricks.yml`, `app.yaml`, `pyproject.toml` | bundle, JOB-01, APP-01, dependencies | v1 / F-07, v2 / F-01 |
| config | `backend/config.py` | settings read from environment | v2 / F-01 |
| repositories | `backend/repositories/sql_client.py` | one SQL connection helper | v2 / F-01 |
| routers | `backend/routers/me.py` | API-11 | v2 / F-01 |
| services | `backend/services/access_service.py` | groups, roles, price visibility | v2 / F-01 |
| routers | `backend/routers/worklist.py` | API-01, API-02 | v2 / F-02 |
| services | `backend/services/worklist_service.py` | filter validation, summary | v2 / F-02 |
| repositories | `backend/repositories/worklist_repository.py` | T-09 queries | v2 / F-02 |
| routers | `backend/routers/parts.py` | API-03, API-04 | v2 / F-03, F-04 |
| services | `backend/services/part_service.py` | part header, route outcomes | v2 / F-03 |
| repositories | `backend/repositories/part_repository.py` | T-01, T-05, T-06, T-10 queries | v2 / F-03 |
| services | `backend/services/route_evidence_service.py` | evidence per route, price masking | v2 / F-04 |
| repositories | `backend/repositories/route_evidence_repository.py` | T-02, T-03, T-04, T-07, T-08 queries | v2 / F-04 |
| routers | `backend/routers/decisions.py` | API-08, API-09 | v2 / F-05 |
| services | `backend/services/decision_service.py` | decision validation and write | v2 / F-05 |
| repositories | `backend/repositories/decision_repository.py` | T-11 insert and select | v2 / F-05 |
| frontend | `frontend/src/App.tsx`, `main.tsx`, `api.ts`, `components/AppShell.tsx` | shell, routes, typed API client | v2 / F-06 |
| frontend | `frontend/src/pages/WorklistPage.tsx` and `components/RouteSummaryCards.tsx`, `ExcessByRouteChart.tsx`, `WorklistTable.tsx` | SCR-01 | v2 / F-06 |
| frontend | `frontend/src/pages/PartReviewPage.tsx` and `components/RouteOutcomeCards.tsx`, `RouteAnalysis.tsx`, `DecisionPanel.tsx` | SCR-02 | v2 / F-07 |
| routers | `backend/routers/progress.py` | API-10 | v3 / F-01 |
| services | `backend/services/progress_service.py` | progress figures | v3 / F-01 |
| repositories | `backend/repositories/progress_repository.py` | T-09, T-12 queries | v3 / F-01 |
| frontend | `frontend/src/pages/ProgressPage.tsx` | SCR-03 | v3 / F-02 |
| docs | `docs/runbook.md` | runbook and review-time protocol | v3 / F-03 |

### Screens (UI/UX skill; desktop 1440 x 900 only, the PRD names no other device)

| Screen | Name | Archetype | Primary action | User story | Features |
|---|---|---|---|---|---|
| SCR-01 | ME worklist | Overview + List | Open the next part by excess value | ME sees where the money is and picks a part (PRD A.8 Worklist; FR-002, FR-009) | v2/F-06 |
| SCR-02 | Part review | Detail + Review / approve | Accept, change or reject the recommendation | ME checks the evidence of each route and decides (PRD A.8 Part review; FR-003 to FR-006, FR-008) | v2/F-07 |
| SCR-03 | IC progress | Overview | Open a part where the recommendation differs from the BU label | IC follows reviewed and open parts and the differences (PRD A.8 Progress) | v3/F-02 |

## 5. Data design

### 5.1 Catalogs and schemas per environment

| Environment | Catalog | Schemas | Notes |
|---|---|---|---|
| dev | `sandbox_others` | `eo_disposition_poc` (existing sources, treated as bronze), `eo_disposition_silver`, `eo_disposition_gold` | PoC objects live in `sandbox_others` (skill `data_engineering` §3). The two new schemas do not exist yet (checked 2026-12-03). |
| prod | N/A — PoC | N/A | No production access in PoC (library `stages_and_approvals.md`) |

Code never hard-codes catalog names; it reads config keys `CATALOG` / `SCHEMA_*` (§10).

### 5.2 Data sources and tables

Row counts are from queries on 2026-12-03. `PII` is N: the sources hold part numbers and supplier names only; user ids in `scrap_history` and `consumption_mb51` are pseudonyms and are never selected.

| ID | Name / location | Layer | Purpose | Fed by | Used by | PII |
|---|---|---|---|---|---|---|
| SRC-01 | `eo_disposition_poc.le_202604` (67,987 rows; 27,375 Risk) | source (bronze) | Population, stock, excess value, BU label, demand, consumption, status | — | T-01 | N |
| SRC-02 | `eo_disposition_poc.supply_demand_202605` (100,524 rows; key plant + material unique) | source (bronze) | Demand of the part and of rework targets; last consumption month; standard price EUR | — | T-01, T-03 | N |
| SRC-03 | `eo_disposition_poc.v_material_plant` (view, latest load) | source (bronze) | Standard price in local currency, currency, procurement type, lead time per plant | — | T-01, T-02, T-03 | N |
| SRC-04 | `eo_disposition_poc.v_bom` (view, about 1.1 billion rows, one load) | source (bronze) | BOM level 1 and where-used; filtered by part list only (library BR-13, BR-14) | — | T-02, T-03 | N |
| SRC-05 | `eo_disposition_poc.rework_old_new_part` (117 pairs) | source (bronze) | "Reviewed before" marker | — | T-03 | N |
| SRC-06 | `eo_disposition_poc.cm_price_list_2025` (3,026 rows, 2,864 parts) | source (bronze) | Sell-back route and price (confidential, D-06) | — | T-04 | N |
| SRC-07 | `eo_disposition_poc.teamcenter_eol_parts` (1,024 parts) | source (bronze) | End-of-life flag | — | T-01 | N |
| SRC-08 | `eo_disposition_poc.scrap_history` (12,575 requests) | source (bronze) | Earlier scrap requests | — | T-08 | N |
| SRC-09 | `eo_disposition_poc.consumption_mb51` (147 rows, 8 parts) | source (bronze) | Goods movements as evidence for Keep | — | T-07 | N |
| T-01 | `eo_disposition_silver.scope_part` (963 rows) | silver | One row per plant and part in scope with all facts | SRC-01, 02, 03, 07 | T-02, T-03, T-04, T-05, API-03 | N |
| T-02 | `eo_disposition_silver.bom_component` | silver | Direct components (BOM level 1) of assemblies, price share, significant flag | SRC-04, SRC-03, T-01 | T-03, T-05, API-04 | N |
| T-03 | `eo_disposition_silver.where_used_target` | silver | Other parts that use the significant component, demand, coverage, share, reviewed before | SRC-04, SRC-02, SRC-03, SRC-05, T-02 | T-05, API-04 | N |
| T-04 | `eo_disposition_silver.cm_price_match` | silver | CM price-list rows per part, price parsed to a number | SRC-06, T-01 | T-05, API-04 | N |
| T-05 | `eo_disposition_gold.fact_recommendation` (963 rows) | gold | Recommendation, rule, reason, route possibilities, route outcomes | T-01 to T-04 | T-09, T-12, API-03 | N |
| T-06 | `eo_disposition_gold.fact_route_check` | gold | Checks per route with pass, fail or not reached | T-01 to T-04 | API-03, API-04 | N |
| T-07 | `eo_disposition_gold.fact_keep_movement_month` (view) | gold | Goods issues per month, this plant and other plants | SRC-09, T-01 | API-04 | N |
| T-08 | `eo_disposition_gold.fact_scrap_request` (view) | gold | Scrap requests for the part | SRC-08, T-01 | API-04 | N |
| T-09 | `eo_disposition_gold.fact_worklist` (view) | gold | Worklist row = T-01 + T-05 + current decision | T-01, T-05, T-11 | API-01, API-02, API-10 | N |
| T-10 | `eo_disposition_gold.dim_source_date` | gold | Date of each source, shown on screen | NB-04 | API-03 | N |
| T-11 | `eo_disposition_poc.disposition_decision` (0 rows at start, existing) | app (written by the app) | Append-only ME decisions | APP-01 | T-09, API-08 | N (`decided_by` is the user's work email, required for the audit) |
| T-12 | `eo_disposition_gold.agg_bu_agreement` (view) | gold | Agreement of recommendation and BU label per plant and route | T-05 | API-10 | N |

```mermaid
erDiagram
  SCOPE_PART ||--|| RECOMMENDATION : "plant and material"
  SCOPE_PART ||--o{ BOM_COMPONENT : "has direct components"
  BOM_COMPONENT ||--o{ WHERE_USED_TARGET : "significant component is used in"
  SCOPE_PART ||--o{ CM_PRICE_MATCH : "on price list"
  RECOMMENDATION ||--o{ ROUTE_CHECK : "has checks"
  SCOPE_PART ||--o{ DISPOSITION_DECISION : "ME decisions"
```

## 6. APIs

### 6.1 APIs we build

All routes are under the app; auth is the Databricks Apps workspace SSO. The user's email comes from header `X-Forwarded-Email`; the user's token from `X-Forwarded-Access-Token`. Roles: `me`, `ic`, `price_viewer` (§8, D-07). Part keys: `{plant}` is `8200` or `2900`; `{material}` is the part number.

| ID | Method + path | Purpose | Request (main fields) | Response (main fields) | Auth | Built in |
|---|---|---|---|---|---|---|
| API-01 | `GET /api/worklist` | Page of the worklist | query `plant`, `route`, `status`, `q`, `sort` (`material`/`stock_qty`/`excess_value_eur`), `dir`, `page`, `page_size` | `200 {total, page, page_size, items[]}` | role `me` or `ic` | v2 / F-02 |
| API-02 | `GET /api/worklist/summary` | Summary cards and chart data | query `plant` | `200 {total_parts, total_excess_eur, reviewed_parts, routes[]}` | role `me` or `ic` | v2 / F-02 |
| API-03 | `GET /api/parts/{plant}/{material}` | Part facts, recommendation, route outcomes, checks overview, source dates | — | `200 {facts, recommendation, routes[], source_dates[]}` / `404` | role `me` or `ic` | v2 / F-03 |
| API-04 | `GET /api/parts/{plant}/{material}/routes/{route}` | Evidence of one route (`rework`, `sell_back`, `keep`, `scrap`) | query `show_all`, `demand_only`, `months` | `200 {checks[], data}` / `404` | role `me` or `ic` | v2 / F-04 |
| API-08 | `GET /api/parts/{plant}/{material}/decisions` | Decision history, newest first | — | `200 {items[]}` | role `me` or `ic` | v2 / F-05 |
| API-09 | `POST /api/parts/{plant}/{material}/decisions` | Save an ME decision (one new row) | `me_decision`, `final_disposition`, `selected_candidate_pn`, `decision_comments` | `201 {decision, review_status}` / `403` / `404` / `422` | role `me` | v2 / F-05 |
| API-10 | `GET /api/progress` | IC progress figures | query `plant` | `200 {...}` | role `me` or `ic` | v3 / F-01 |
| API-11 | `GET /api/me` | Who the user is, roles, price visibility | — | `200 {email, roles[], can_decide, can_see_prices}` | any signed-in user | v2 / F-01 |

(IDs API-05 to API-07 are not used; the four route views share API-04.)

### 6.2 External APIs we use

| ID | API / service | Provider | Endpoint / name | Purpose | Auth | If unavailable |
|---|---|---|---|---|---|---|
| EXT-01 | Databricks SCIM current user | Databricks | `WorkspaceClient(host, token=<user token>).current_user.me()` | Read the user's group names for roles | the user's own token from `X-Forwarded-Access-Token` | API returns 503 `{"detail": "Cannot check your access. Try again."}`; nothing is shown |
| EXT-02 | Databricks SQL warehouse | Databricks | warehouse id in config key `WAREHOUSE_ID` | All reads and the one INSERT | app service principal | API returns 503 with the same message pattern; the frontend shows the error state with a retry button |

## 7. AI components (skill `ai_agents`)

None — the PoC is rules-based by PM decision (PRD A.1); there is no model call, AI Function, agent or RAG, so the skill `ai_agents` was not loaded and AG-xx IDs are not used.

## 8. Security and access

| Principal | Resource | Privilege | Why |
|---|---|---|---|
| Job service principal `sp-eo-disposition-job` | `sandbox_others.eo_disposition_poc` | `USE SCHEMA`, `SELECT` | Read sources (the views T-07 and T-08 read it under this owner) |
| Job service principal | `sandbox_others.eo_disposition_silver`, `eo_disposition_gold` | `ALL PRIVILEGES` (owner; creates and writes) | One writer per table |
| App service principal `sp-eo-disposition-app` | `sandbox_others.eo_disposition_gold` | `USE SCHEMA`, `SELECT` | Reads T-05, T-06, T-07, T-08, T-09, T-10, T-12 |
| App service principal | `sandbox_others.eo_disposition_silver` | `USE SCHEMA`, `SELECT` | Reads T-01 to T-04 |
| App service principal | `sandbox_others.eo_disposition_poc.disposition_decision` | `SELECT`, `MODIFY` | Reads history, appends decisions; no UPDATE or DELETE is ever issued by code |
| App service principal | SQL warehouse `WAREHOUSE_ID` | `CAN USE` | Runs queries |
| Group `eo_disposition_me` | App | `CAN USE`; app role `me` (read and decide) | MEs |
| Group `eo_disposition_ic` | App | `CAN USE`; app role `ic` (read only) | IC |
| Group `eo_disposition_price_viewers` | App | app role `price_viewer` (sees CM contract prices) | Library BR-09, D-06 |

Contract prices from the CM price list (T-04 `unit_price`, T-05 `sell_back_unit_price`, `sell_back_recovery`) are shown only to role `price_viewer`; everyone else sees whether the part is on the list (D-06). Recommendation reasons never contain a price. Secrets: none are needed; the app uses its service principal and the user's forwarded token. No secrets in code or config files.

## 9. Non-functional requirements

| Area | Target | How verified |
|---|---|---|
| Latency | Opening a part (API-03 and API-04 for the recommended route) returns within 5 seconds at p95 (PRD A.6) | integration test `tests/integration/test_part_open_latency.py` (v3 / F-03): 30 calls on the dev warehouse |
| Volume | 963 parts, about 7,700 route-check rows, one BOM read per run limited to the 162 assemblies and their significant components (library BR-14); never a scan of the whole `v_bom` | SQL assertions in v1 / F-03; the notebook has no `v_bom` read without a filter on `top_level_id` or `child_id` |
| Daily preparation | JOB-01 finishes within 15 minutes; this is far inside the PRD limit of 60 seconds per part (963 parts x 60 s) | run time of the job in v1 / F-07 |
| Availability | PoC: business hours, no SLA (library `stages_and_approvals.md`: SLA belongs to Prod). The PRD gives no time zone or window | not measured |
| Cost | One job run per day on serverless compute and a serverless SQL warehouse; the PRD sets no budget | job and warehouse cost reviewed after the first week of use (v3 / F-03 runbook) |
| Data freshness | Each source date is shown on SCR-02 (PRD A.6): LE 2026-04-30, supply and demand 2026-05-01, BOM load date, material master snapshot, and the other sources | T-10 and acceptance test v2 / F-03 |

## 10. Environments and deployment

Deployed with a Databricks Asset Bundle (`databricks.yml`) to target `dev` (PoC has no `prod` target; prod only from `main` applies to later stages).

| Config key | dev value | prod value |
|---|---|---|
| `CATALOG` | `sandbox_others` | N/A — PoC |
| `SCHEMA_SOURCE` | `eo_disposition_poc` | N/A |
| `SCHEMA_SILVER` | `eo_disposition_silver` | N/A |
| `SCHEMA_GOLD` | `eo_disposition_gold` | N/A |
| `WAREHOUSE_ID` | the id of the dev serverless warehouse, set as a bundle variable | N/A |
| `ROLE_GROUP_ME` | `eo_disposition_me` | N/A |
| `ROLE_GROUP_IC` | `eo_disposition_ic` | N/A |
| `ROLE_GROUP_PRICE` | `eo_disposition_price_viewers` | N/A |
| `ALERT_EMAIL` | the owner's email, set as a bundle variable | N/A |
| `DISPLAY_TIMEZONE` | `Asia/Singapore` | N/A |
| `DATABRICKS_HOST` | set by Databricks Apps | N/A |

## 11. Universal context (team standards every feature follows)

Project-specific exceptions: time zone is `Asia/Singapore` (D-16); notebooks follow skill `data_engineering` `references/notebook-style.md` (cell order, `fx_` functions) instead of the FastAPI layout; the audit columns `ETL_LOADDATE` and `SOURCE_SNAPSHOT_DATE` are on every silver and gold table written by a notebook.

### 11.1 Backend folder structure (FastAPI on Databricks Apps)

```
EO-DISPOSITION-POC/
  backend/
    main.py              app factory: routers registered, static frontend served
    config.py            settings from environment / app resources; fails fast if a required key is missing
    models.py            Pydantic request / response models (one per API in §6.1)
    routers/             one file per resource: HTTP only — validate, call a service, return
    services/            business logic and agent orchestration; no SQL, no HTTP
    repositories/        all data access (SQL on Unity Catalog / Lakebase); one file per table group
    agents/              not used in this project (no AG-xx)
  frontend/              React + Vite + Tailwind; build output copied to backend/static/
  pipelines/             notebooks nb_00 to nb_05 (bronze → silver → gold)
  docs/                  runbook.md
  tests/
    unit/                mirrors backend/ (fakes for Databricks access)
    integration/         marker `integration`; real tables in dev
  databricks.yml
  pyproject.toml
```

Layer rule: routers → services → repositories. A router never runs SQL; a repository never contains business logic.

### 11.2 Coding conventions

- **Naming:** files and functions `snake_case`; classes `PascalCase`; tables `<entity>` in silver and `dim_` / `fact_` / `agg_` in gold (skill `data_engineering` §3); API paths `/api/{plural-resource}`; tests `test_{feature_id}_{ac_id}_{behaviour}`; notebooks `nb_<NN>_<verb>_<object>`, functions in notebooks start with `fx_`.
- **Style:** ruff, line length 100; type hints on all public functions.
- **Errors:** `ValueError` for bad input (→ 422), `PermissionError` for ownership (→ 403), not found → 404; never swallow exceptions.
- **Logging:** `logging.getLogger(__name__)`; no PII or secrets in logs; the user's email is never logged.
- **Time:** timestamps stored in UTC; displayed in `Asia/Singapore`.
- **Secrets:** Databricks secret scopes or app resources only — never in code or config files.
- **Dependencies:** only §3 "Allowed libraries".

## 12. Testing strategy

| Level | Tool | Location | Runs where | Notes |
|---|---|---|---|---|
| Unit (backend) | pytest | `tests/unit/{layer}/` | sandbox / CI | Databricks access replaced by fakes in `tests/conftest.py` |
| Unit (notebook functions) | notebook `nb_05_test_recommendation` | `pipelines/` | dev workspace | tests the `fx_` functions with small in-memory DataFrames |
| Data assertions | SQL queries listed in each feature's acceptance criteria | run in dev | dev workspace | row count, grain, nulls, golden examples |
| Integration | pytest, marker `integration` | `tests/integration/` | dev workspace | real tables and warehouse |
| Frontend | Vitest + Testing Library | `frontend/src/__tests__/` | sandbox / CI | API client replaced by fakes |
| Agent evaluation | N/A — no model call | — | — | — |

Shared fixtures (`tests/conftest.py`):
- `fake_sql_client` — an object with `query(sql: str, params: dict) -> list[dict]` and `execute(sql: str, params: dict) -> None` that returns rows registered by `register(sql_fragment: str, rows: list[dict])` and records every executed statement in `.executed`.
- `user_me` / `user_ic` / `user_none` / `user_price` — dicts `{"email": "me.test@example.invalid", "groups": ["eo_disposition_me"]}`, `{"email": "ic.test@example.invalid", "groups": ["eo_disposition_ic"]}`, `{"email": "none.test@example.invalid", "groups": []}`, `{"email": "price.test@example.invalid", "groups": ["eo_disposition_me", "eo_disposition_price_viewers"]}`.
- `client` — FastAPI `TestClient` with `get_sql_client` and `get_current_identity` dependencies overridden by the fakes.
- `part_1240_730_01` — the worklist, header and evidence rows of golden example 1 (plant `8200`, excess `337325`, stock `3`, recommended `REWORK`, significant component `1213-418-01`, share `0.473`).
- `part_1300_337_01` — golden example 2 (plant `8200`, excess `676411`, stock `7`, recommended `REWORK`, share `0.551`, 5 reviewed-before targets).

## 13. Observability and operations

Traces: N/A — no model call. Alerts: JOB-01 failure → email to `ALERT_EMAIL` (job notification setting). Application logs: Databricks Apps log stream. Runbook: `docs/runbook.md` (v3 / F-03): how to rerun the job, how to read a failed check, how to add a user to a group, and the review-time measurement protocol (D-17).

## 14. Feature-set roadmap

| Set | Goal (what works after this set) | Features | Depends on | Exit criteria |
|---|---|---|---|---|
| v1 | PoC — Recommendation engine: every one of the 963 parts has a recommendation, a reason and the evidence for all four routes in gold tables; both worked examples give Rework; the agreement with the BU label is reported | F-01 … F-07 | — | EX-v1-1 … EX-v1-5 (FEATURES_V1.md §2) |
| v2 | PoC — ME review app: MEs filter the worklist, open a part, see the analysis of every route and save accept, change or reject decisions | F-01 … F-07 | v1 | EX-v2-1 … EX-v2-4 (FEATURES_V2.md §2) |
| v3 | PoC — IC progress and PoC validation: IC sees reviewed and open parts and the differences; latency, access and review-time checks are done and documented | F-01 … F-03 | v2 | EX-v3-1 … EX-v3-4 (FEATURES_V3.md §2) |

## 15. Traceability (PRD → design → features)

| PRD requirement | TSD section | Feature(s) |
|---|---|---|
| FR-001 intake of the LE report (A.2) | §5.2 SRC-01, T-01 | v1 / F-02 |
| FR-002 prioritisation by excess value | §5.2 T-01, T-09; §6.1 API-01 | v1 / F-02, v2 / F-02, v2 / F-06 |
| FR-003 part intelligence view (A.8 key facts) | §5.2 T-01, T-10; §6.1 API-03; SCR-02 | v2 / F-03, v2 / F-07 |
| FR-004 recommendation rules R1 to R4 (A.3) | §5.2 T-02 to T-06 | v1 / F-03, F-04, F-05, F-06 |
| FR-005 rationale and per-route analysis (A.8) | §5.2 T-05 to T-08; §6.1 API-03, API-04 | v1 / F-05, v2 / F-03, v2 / F-04, v2 / F-07 |
| FR-006 ME review: accept, change, reject (A.2) | §5.2 T-11; §6.1 API-09 | v2 / F-05, v2 / F-07 |
| FR-008 append-only decision history | §5.2 T-11; §6.1 API-08, API-09 | v2 / F-05, v2 / F-07 |
| FR-009 filters by plant, route, status (A.2, A.8) | §6.1 API-01 | v2 / F-02, v2 / F-06 |
| A.4 worked examples 1 and 2 | §12 fixtures | v1 / F-05, v1 / F-07 |
| A.6 open a part within 5 s; daily preparation; BOM read only for parts in scope; source dates | §9 | v1 / F-03, v1 / F-07, v2 / F-03, v3 / F-03 |
| A.6 role-based access and audit of decisions | §8; §6.1 API-11 | v2 / F-01, v2 / F-05 |
| A.7 every part has a recommendation and reasons | T-05 | v1 / F-05, v1 / F-07 |
| A.7 agreement with BU label reported | T-12, API-10 | v1 / F-01, v3 / F-01, v3 / F-02 |
| A.7 review time with 2 to 3 MEs | §13 runbook | v3 / F-03 |
| A.8 Progress (IC) | §6.1 API-10; SCR-03 | v3 / F-01, v3 / F-02 |
| A.9 significant-component rule | §16 D-05 | v1 / F-03 |
| A.9 who sees contract prices (BR-09) | §8; §16 D-06 | v2 / F-01, v2 / F-04 |

## 16. Decisions, risks, open questions

| ID | Type (decision / risk / question) | Statement | Status |
|---|---|---|---|
| D-01 | decision | Rules-based recommendation, no model call (AI level 0). Source: PRD A.1. | decided |
| D-02 | decision | Object type: four notebooks run by one job, writing physical Delta tables; Spark SQL only, plain Python only for parameters and checks on data of at most 963 parts. A materialized view is rejected (§2.5). Source: skill `data_engineering` §2, `spark-and-python` §1. | decided |
| D-03 | decision | The existing tables of `eo_disposition_poc` are raw copies and are treated as bronze; they are read in place and not copied. New schemas `eo_disposition_silver` and `eo_disposition_gold` hold derived objects, because the source schema is read-only for this product (PRD A.6). Source: skill §1. | assumed — confirm |
| D-04 | question | The job and app service principals need the right to create the two new schemas in `sandbox_others` and the grants in §8. The service principals and the groups do not exist yet. Owner: Platform Lead. | open |
| D-05 | decision | "Clearly the largest and dominant" (PRD A.9) is measured as: among components with a standard price, the largest share of the part's own standard price is at least 40% AND at least 1.4 times the second largest share. Prototype on the real data (2026-12-03): 40 of 162 assemblies have such a component; 16 parts end with at least one target that has demand. Margin warning: golden example 1 has 47.3% against 32.3%, a ratio of 1.46, only just above 1.4. Both thresholds are constants (`SIGNIFICANT_MIN_SHARE = 0.40`, `SIGNIFICANT_MIN_RATIO = 1.4`) and v1 / F-03 reports how many parts qualify at 0.35 / 1.3 and 0.45 / 1.5. | assumed — confirm (Architect, ME lead) |
| D-06 | decision | Contract prices from the CM price list are "Confidential - Commercial" (library BR-09: visible only to the Procurement group). Proposal: role `price_viewer` = members of group `eo_disposition_price_viewers`, to contain the Procurement group and the MEs the Security Office approves. Others see "On the CM price list: yes", the CM name and no price, no recovery value. Reasons and the decision table never contain a price. Source: PRD A.9, library BR-09. | open — Security Office and Product Owner |
| D-07 | decision | Roles come from workspace groups `eo_disposition_me` (read and decide), `eo_disposition_ic` (read only) and `eo_disposition_price_viewers`. A user in none of the groups gets 403 on every route except API-11. | assumed — confirm |
| D-08 | decision | A rework target "has demand" when `supply_demand_202605.quantity_required_demand > 0` at the SAME plant as the risk part (PRD A.3 R1 step 3 does not name the plant). | assumed — confirm |
| D-09 | decision | "Excess value kept" by Rework = excess value (EUR) x min(1, total demand of the targets with demand / stock quantity). The rework cost is not estimated; the screen says "Rework cost needs a supplier quote" (PRD A.8). | assumed — confirm |
| D-10 | question | The CM price list has no currency (source comment) and 160 of its parts have more than one row (none of the 31 in-scope parts does today). The design takes the lowest price per part as the estimate, shows the currency as "price-list currency (not stated)", and never adds it to EUR figures. Owner: Commodity Managers. | open |
| D-11 | risk | 120 of the 963 parts have no row in the supply-and-demand data, so rule R3 cannot see a consumption date for them. They cannot be recommended Keep; the checks say "No supply-and-demand row for this part". 18 parts have no row in `v_material_plant`, so R1 cannot compute a price share for them (check 2 of Rework fails with the message "Standard price missing"). | open — Operations Intelligence to confirm the data gaps |
| D-12 | decision | BU label to route: `Opportunity for Future Demand` = KEEP_FUTURE_DEMAND, `Rework` = REWORK, `Sell to CM` and `Sell to Vendor` = SELL_BACK, `Proposed to Scrap` = SCRAP; every other label means "not decided" and is not compared. Agreement compares the route family, so a recommended Sell back to CM agrees with `Sell to Vendor`. Source: library BR-11. | assumed — confirm |
| D-13 | decision | Decision rows: `ACCEPTED` copies the recommended route into `final_disposition`; `MODIFIED` needs a different `final_disposition` and a comment; `REJECTED` needs a comment and leaves `final_disposition` NULL. The current decision is the latest row per plant and material by `decided_at`, then `decision_id`. Review status values: OPEN, ACCEPTED, CHANGED, REJECTED. Source: library BR-12, table comment of `disposition_decision`. | assumed — confirm |
| D-14 | decision | When a daily run changes the recommended route of a part that has a decision, the decision keeps its own copy of the old recommendation and the worklist shows the flag "recommendation changed since review" (T-09 column `recommendation_changed_since_review`). | decided |
| D-15 | decision | `Last consumption` is read from `supply_demand_202605.month_year_last_consumption` (a number like `9.2025`; the month is the integer part and the year is the fraction x 10,000, rounded; `6.201` means June 2010). Keep rule window: last consumption month from 2024-05-01 up to 2026-05-01 (PRD A.3 R3, the data date is 2026-05-01). | decided |
| D-16 | decision | Daily schedule 06:00 and display time zone `Asia/Singapore` (the PRD gives none; plant 8200 is in Singapore). | assumed — confirm |
| D-17 | decision | Review time is measured by an observer with a stopwatch in 2 to 3 sessions with MEs (protocol in `docs/runbook.md`). The app writes nothing except decisions (PRD A.6). | assumed — confirm |
| D-18 | decision | `SOURCE_SNAPSHOT_DATE` of T-01 is `2026-04-30` (the LE report is the April 2026 month-end report; the day is not stated in the source). | assumed — confirm |
| D-19 | decision | Library pins in §3 are proposals; the Builder runs `pip index versions` and `npm view` once and stops if a pin does not exist. | assumed — confirm |
| D-20 | decision | Goods issues in MB51 (evidence for Keep) are rows with `debit_credit_ind_key = 'H'`; the quantity shown is the negated sum (issues are stored as negative numbers). The posting date is text `dd-MMM-yy`. Only 8 parts have movements; for the others SCR-02 shows "No goods movements loaded for this part". The MB51 data is evidence only, not an input of any rule (PRD A.3 R3). | decided |
| D-21 | decision | "Stock lasts N months at the recent rate" = stock quantity / (12-month consumption of the LE report / 12). Without consumption in the last 12 months the screen says "No consumption in the last 12 months". | assumed — confirm |
| D-22 | decision | Scrap request value shown is `total_extended_cost_eur` of the request. It is the total of the whole request (two parts of request GSN0002709 both show EUR 1,821,729), so the column is labelled "Request total (EUR)". | decided |
| D-23 | decision | Rework target ranking: targets with demand, "reviewed before" first, then the component's share of the target's standard price (highest first), then part number. The rework list (SRC-05) only marks targets; it never creates one (all 5 pairs of golden example 2 are also where-used results of its significant component, checked 2026-12-03). | decided |
| D-24 | decision | Genie suggested `gops_dev.eo_silver.le` (796,623 rows, 12 months) as authoritative for the LE report and the `test_charlene` metric views. Not adopted: PRD A.5 and library `eo_disposition_data.md` restrict the PoC to `eo_disposition_poc`. No certified definition exists (Genie said so). | decided |
| D-25 | risk | The library column comment of `v_material_plant` points to `le_shortlist_202604` for the cross-plant status, which does not exist; the design takes `x_plant_material_status` from `le_202604` (library `sap_bom_data.md`). Owner: Operations Intelligence to fix the comment. | open |
| D-26 | risk | The BOM source has one load (2026-11-02) while the LE report is April 2026: parts and components may have changed since. The screens show every source date (PRD A.6). | decided |
| D-27 | risk | Names clash: the PRD's BR-001 to BR-008 are BRD requirements; the library's BR-01 to BR-15 are business rules. This plan writes "library BR-xx" for the latter. | decided |
| D-28 | decision | An LE "Risk" part with a description containing `ASSY` or `INSTL` is matched case-insensitively (library: 'Assy' or 'Instl'). 183 of the 963 parts match. | decided |
| D-29 | question | Results the Product Owner will see first (prototype, 2026-12-03, proposed thresholds): Rework 16 parts (EUR 1.88M), Sell back to CM 30 (EUR 1.37M), Keep 369 (EUR 15.83M), Scrap 548 (EUR 24.38M). Scrap is 56% of the value because 246 parts have no supply-and-demand row or a last consumption before May 2024. Agreement with the BU label (PRD A.7), prototype: 283 of the 610 parts that carry a decided BU label (46.4%); 327 differ. Examples: the BU says Keep for 230 parts and the rules say Keep for 108 of them. The PM should confirm these shares look plausible before the ME review starts. | open — Product Owner |

## 17. Change log

| Version | Date | Change | Sections | Source (PRD / CR) | Approved by |
|---|---|---|---|---|---|
| 1.0 | 2026-12-03 | Initial design | all | PRD-001 v3.1 | |

## 18. Sources consulted

**Library** (`/Volumes/sandbox_others/omnigent_test/planner_context`, version 2026.12.02-1): `VERSION`, `INDEX.md`, `core/dos_and_donts.md`, `core/glossary.md`, `templates/TSD_TEMPLATE.md`, `templates/FEATURE_SET_TEMPLATE.md`, `business/eo_disposition_process.md` (BR-11, BR-12), `business/eo_disposition_data.md`, `business/sap_bom_data.md` (BR-13, BR-14, BR-15), `business/data_confidentiality.md` (BR-09, BR-10), `business/stages_and_approvals.md`, `business/plants_and_geography.md` (BR-08), `business/sap_stock_and_material_data.md`, `business/refresh_and_service_levels.md` (BR-07; not applicable: no MRP data). Not read, as not relevant: `business/sap_mrp_data.md`, `templates/notebook_skeleton.md` (the cell order is taken from skill `notebook-style.md`).

**Skills** (Unity Catalog, `sandbox_others.default`): `data_engineering` with `references/delivery-specs.md`, `references/notebook-style.md`, `references/spark-and-python.md`; `ui_ux_design`; `asm_presentation` with `references/design_flow_spec.md` and `references/deck_spec.md`. `ai_agents` was not loaded: the plan has no model call (§7).

**Genie One:** question "Which existing tables, metric views, dashboards, Genie spaces and certified or governed definitions cover E&O risk inventory, LE report, disposition, BOM where-used, CM price list and scrap history, how are those terms defined here, and which source is authoritative?" -> https://dbc-715176d6-3961.cloud.databricks.com/one/chat/threads/9bf137f1a61046beb153cc31bb137fc5?o=7474650469892538&utm_source=genie_chat_mcp — outcome: `completed`. No certified definition exists. Reported by Genie and verified here with `dbsql`: the ten tables of `eo_disposition_poc`, the row counts above, the empty `disposition_decision`, the CM price list without currency. Genie's other suggestions are listed in §2.5 and D-24 (not adopted).

**Queries run (read-only, 2026-12-03):** `information_schema.tables` and `columns` of `eo_disposition_poc` (10 objects, all column comments read); population count by plant (729 + 234 = 963 parts; EUR 43,456,747; 183 assemblies; BU labels: Pending Review 242, Opportunity for Future Demand 230, Proposed to Scrap 181, Low Dollar Inventory Review Required 105, Sell to CM 80, Sell to Vendor 64, Rework 55, BOM Update 3, Dekit 3); top 10 parts by excess value; key uniqueness of LE, supply and demand and material master; golden example 1 (`1240-730-01`: 51 direct components, `1213-418-01` = 47.3% of SGD 167,921.01, 9 other parts with demand including `1265-550-01` and `1276-172-01`, `1272-083-01` has none) and golden example 2 (`1300-337-01`: `1213-418-01` = 55.1% of SGD 144,308.19, all 5 rework-list targets have demand at plant 8200); a prototype of rules R1 to R4 over the real data (result in D-29); coverage checks (120 parts without supply-and-demand row, 18 without material master row, 31 on the CM price list, 19 end-of-life, 626 with a last consumption date, 46 in the rework list, 8 with MB51 rows, 30 with scrap requests); MB51 movement types; schema and table name collision check (none).

**Existing objects found in the reuse check:** reused — all objects of `sandbox_others.eo_disposition_poc` (`le_202604`, `supply_demand_202605`, `v_material_plant`, `v_bom`, `rework_old_new_part`, `cm_price_list_2025`, `teamcenter_eol_parts`, `scrap_history`, `consumption_mb51`, `disposition_decision`). Found and not used — `gops_dev.eo_silver.le`, `gops_dev.test_charlene.{part_disposition_decision, rework_evidence, sellback_profile, old_part_profile}` and its metric views, `sandbox_others.sap_test.ml_excess_obsolete_inventory_risk`, `sandbox_hackaton.eo_inventory.le_202605`, `le_202606`, `sandbox_hackaton.lab_demo_data.*`, the dashboard "E&O Inventory Decision Support" (reasons in §2.5). Earlier project documents: the volume `/Volumes/sandbox_others/apps_sdd_dev_agent/sdd_docs` was listed (projects 001 to 009: PIR dashboard, booking performance, PO cycle time, sales and customer performance, inventory stock health, material movement pipeline, CRM opportunity pipeline, MRP shortage showcase, schedule line delivery reliability). None covers E&O or disposition and none was opened; no earlier object or pattern was reused from them.
