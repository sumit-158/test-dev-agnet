# TSD — Risk Inventory Disposition Intelligence (EODISP-001) — Technical Solution Design

> **How this document is used**
>
> ```
> PRD(s) ──▶ Planner writes TSD.md + FEATURES_V1.md … FEATURES_V4.md
>              │
>              ▼
>   Review in the Omnigent session (UI) ──▶ Pull request ──▶ Tech lead + product owner approve, merge
>              │
>              ▼
>   Builder builds FEATURES_V1.md feature by feature (one PR each) ──▶ then V2 … V4
> ```
>
> - Feature sets are **incremental**: v1 is built and merged before v2 starts; each set leaves a working product.
> - The Builder implements the TSD and feature specs **literally**. Anything it would have to decide is a gap in
>   this document; the Builder stops and asks, and the Planner fixes the TSD or the feature set.
> - A change after approval = new TSD version (§17) + updated feature set(s) + re-approval in the pull request.

| Field | Value |
|---|---|
| Document | TSD-EODISP-001 |
| Version | 1.0 |
| Status | Draft |
| Source PRD(s) | PRD "Risk Inventory Disposition Bottleneck" v3.2 (Addendum A v3.1, Addendum B v3.2), saved as `plan/PRD.md` |
| Approved by / date | |
| Planner model | Claude Opus 5.5 (`databricks-claude-opus-5-5`) |
| Context library version | 2026.12.15-1 |
| App and shape | `eo` (the `<app>` in every object name) — pipeline-heavy; screens in its `app/` (skill `gops_oi_architecture`, `references/naming.md`) |
| Feature sets | v1 … v4 (see §14) |

---

## 1. Overview

**Product summary:** A proof of concept that prepares, once a day, a rules-based disposition recommendation (Rework,
Sell back to CM, Keep for future demand, Scrap) with its reasons and the evidence behind every route, for the 963 risk
inventory lines in scope (plants 8200 and 2900, April 2026 LE report, excess value EUR 10,000 or more; EUR 43,456,747
in total). Manufacturing Engineers (ME) review each part in a Databricks App and accept, change or reject the
recommendation with a comment; every decision is kept append-only, apart from the recommendation (BR-12). Inventory
Control (IC) follows progress and agreement with the BU label. A read-only part assistant (chat) explains the data and
the rule checks with sources and dates; it never makes, changes or records a decision. Target: ME review time from
about 30 to about 5 minutes per part (PRD G1, A.7).

**In scope (all PRDs):**
- Intake of the prepared PoC data in `sandbox_others.eo_disposition_poc` and of SAP BOM and material master from `gops_oi_dev.published_erp_sap` (FR-001).
- Scope and ranking by excess value (FR-002, A.2).
- Rules R1–R4 with route checks, reasons and outcome values per route (FR-004, FR-005, A.3, A.9).
- Part intelligence and per-route evidence views (FR-003, A.8).
- ME review: accept / change / reject with comment, append-only decision history (FR-006 limited, FR-008 limited, BR-12).
- Worklist filters by plant, route, review status; search; sorting (FR-009 limited).
- IC progress view (A.2, A.8).
- Part assistant with fixed read-only tools, evaluation set, tracing and token cap (Addendum B).
- PoC operations: decision replica to the Lakehouse, run log, alerts, budget, retention, PoC report, runbook.

**Out of scope:**
- FR-007 execution tracking and the final executed outcome — deferred by the PM (A.1).
- GPM routing — not in the PoC (A.1).
- FR-010 trend dashboards — deferred; only the IC progress view (A.2).
- AIR-001, AIR-002, AIR-004 (AI recommendation, similar parts, confidence) — deferred (A.1).
- Sell back to the vendor as a rule — no vendor return terms in the data (A.3); the ME can select it when changing a recommendation.
- Rework cost and supplier quotes — no data source (library `business/eo_disposition_data.md`, known gaps).
- Loading the uploaded PoC files into `bronze_files_*` / `silver_eo` sources — a plan beyond the PoC (library `business/eo_disposition_data.md`).
- MVP / Prod deployment to `gops_oi_dev` / `gops_oi_prod` — later stage (library `business/stages_and_approvals.md`).
- Supplier portal, SAP master-data updates, automatic execution (PRD §10 excluded).

## 2. Architecture

### 2.1 System context — who and what the product talks to

```mermaid
flowchart LR
  me(["Manufacturing Engineer ME"]) -->|"reviews and decides"| core
  ic(["Inventory Control IC"]) -->|"follows progress"| core
  subgraph product["Risk inventory disposition - Databricks workspace"]
    core["Disposition app oi-eo and pipeline eo_disposition"]
  end
  poc[("PoC uploads - sandbox_others.eo_disposition_poc")] -->|"read in place"| core
  sap[("SAP - gops_oi_dev.published_erp_sap")] -->|"read published views"| core
  core -->|"LLM calls of the part assistant"| gw[["Gateway model oi-eo-llm-chat"]]
  core -->|"decisions and chat"| lb[("Lakebase oi-eo")]
```

| External party / system | Direction | Interface | Frequency | Owner |
|---|---|---|---|---|
| PoC uploads (SRC-01…SRC-07) | in | Delta tables in `sandbox_others.eo_disposition_poc`, read in place | snapshot; job runs when a table changes | Operations Intelligence |
| SAP BOM and material master (SRC-08, SRC-09) | in | views in `gops_oi_dev.published_erp_sap` | latest load (2026-11-02 / 2026-11-03) | Supply Chain Analytics (source data owner) |
| Databricks AI Gateway (EXT-01) | out / in | gateway model `sandbox_others.configops_eo.oi-eo-llm-chat` | per chat turn | Operations Intelligence |
| Lakebase project `oi-eo` (EXT-03) | out / in | Postgres database `eo_application_db` | per decision / chat turn | Operations Intelligence |
| ME / IC users | in / out | Databricks App `oi-eo`, workspace SSO | business hours | Inventory Control |

### 2.2 Component architecture — the building blocks

```mermaid
flowchart TB
  subgraph src["Sources - read only"]
    S1[("SRC-01 to SRC-07 eo_disposition_poc")]
    S2[("SRC-08 SRC-09 published_erp_sap")]
  end
  subgraph proc["Processing - JOB-01 eo_disposition"]
    PL["PL-01 pipeline eo_disposition"]
    VW["sql task gold views"]
  end
  subgraph store["Storage - Unity Catalog and Lakebase"]
    SV[("silver_eo: T-01 to T-05, T-17")]
    GD[("gold_eo: T-06 to T-14")]
    LB[("Lakebase: T-15 decisions, T-16 chat")]
    CO[("configops_eo: T-18 to T-20, prompt, gateway")]
  end
  subgraph serve["Serving"]
    APP["APP oi-eo - FastAPI and React"]
    AG01{{"AG-01 oi-eo-review-agent"}}
  end
  S1 --> PL
  S2 --> PL
  PL --> SV --> PL --> GD
  VW --> GD
  GD --> APP
  APP --> LB
  APP --> AG01
  AG01 --> GD
  AG01 --> LB
  CO --> AG01
  LB -->|"JOB-02 eo_decision_sync"| SV
```

| Component | Type | Responsibility | Module (§4) | Feature set |
|---|---|---|---|---|
| PL-01 `eo_disposition` | pipeline (Lakeflow Spark Declarative Pipeline, SQL, serverless) | Builds T-01…T-11 as materialized views: scope, BOM shares, evidence, rework targets, route checks, recommendation, worklist | `pipeline_disposition` | v1 |
| JOB-01 `eo_disposition` | job | Task 1 runs PL-01; task 2 runs `sql/gold/views.sql` (T-12…T-14). Table-update trigger on SRC-01…SRC-07 | `bundle` | v1 |
| T-12 `gold_eo.fact_sell_back` | view (dynamic) | CM price rows; prices masked unless the reader is in `oi-eo-procurement` (BR-09) | `sql_objects` | v1 |
| APP `oi-eo` | Databricks App | Screens SCR-01…SCR-03, API-01…API-08 | `app_backend`, `app_frontend` | v2 |
| JOB-05 `eo_setup` | job | Applies Lakebase migrations (`sql/lakebase/`), UC DDL (`sql/silver/`, `sql/configops/`) and UC grants (`sql/grants/`); run by CI after each deploy | `sql_objects` | v2 |
| T-15 `audit.disposition_decision` | Lakebase table | System of record of ME decisions, insert only | `sql_objects` | v2 |
| AG-01 `oi-eo-review-agent` | agent (app-specific, Model Serving, scale to zero) | Part assistant: answers questions with read-only tools | `review_agent`, `eo_core` | v3 |
| EXT-01 `oi-eo-llm-chat` | gateway model | Primary / fallback model, rate limit, inference table | `review_agent` | v3 |
| T-16 `app.chat_turn` | Lakebase table | Chat history per conversation, tokens per turn | `sql_objects` | v3 |
| JOB-03 `eo_chat_eval` | job | Runs the evaluation of AG-01 on T-18 | `eval_chat` | v3 |
| JOB-02 `eo_decision_sync` | job | Copies T-15 and chat usage (no text) to T-17 / T-21 every 15 minutes in working hours (D-19) | `ops` | v4 |
| JOB-04 `eo_chat_retention` | job | Deletes chat turns older than 90 days | `ops` | v4 |

### 2.3 Data flow and lineage — how data moves, table by table

```mermaid
flowchart LR
  SRC01[("SRC-01 le_202604")] -->|"PL-01 filter scope"| T01[("T-01 scope_part")]
  SRC08[("SRC-08 fact_bom")] -->|"PL-01 level 1 of assemblies"| T02[("T-02 bom_component")]
  SRC09[("SRC-09 dim_material_plant")] --> T02
  T01 --> T02
  SRC02[("SRC-02 supply_demand_202605")] --> T03[("T-03 part_evidence")]
  SRC05[("SRC-05 teamcenter_eol_parts")] --> T03
  SRC09 --> T03
  T01 --> T03
  SRC04[("SRC-04 cm_price_list_2025")] --> T04[("T-04 cm_price_match")]
  T01 --> T04
  T02 -->|"significant component"| T05[("T-05 rework_target")]
  SRC08 -->|"where-used level 1"| T05
  SRC02 --> T05
  SRC03[("SRC-03 rework_old_new_part")] --> T05
  T05 --> T06[("T-06 fact_route_check")]
  T03 --> T06
  T04 --> T06
  T06 --> T07[("T-07 fact_recommendation")]
  T07 --> T08[("T-08 fact_worklist")]
  T01 --> T08
  T03 --> T08
  SRC07[("SRC-07 consumption_mb51")] --> T09[("T-09 fact_consumption_month")]
  SRC06[("SRC-06 scrap_history")] --> T10[("T-10 fact_scrap_request")]
  T04 -->|"dynamic view"| T12[("T-12 fact_sell_back")]
  T02 --> T13[("T-13 fact_bom_component")]
  T05 --> T14[("T-14 fact_rework_target")]
  T08 --> APP["APP oi-eo and AG-01"]
  APP -->|"API-04 insert"| T15[("T-15 disposition_decision")]
  T15 -->|"JOB-02 copy"| T17[("T-17 silver_eo.disposition_decision")]
```

| Step | From | To | Transformation | Run by | Built in |
|---|---|---|---|---|---|
| 1 | SRC-01 | T-01 | filter Risk, plants 8200 / 2900, excess value ≥ 10,000; map BU label (BR-11); rank by excess value | PL-01 | v1 / F-02 |
| 2 | T-01 + SRC-08 + SRC-09 | T-02 | direct components (LEVEL 1, deduplicated, BR-14) of assemblies; price share against the part's own standard price at its plant (BR-15) | PL-01 | v1 / F-03 |
| 3 | T-01 + SRC-02 + SRC-05 + SRC-09 | T-03 | key facts per part: standard price local / EUR, procurement type, lead time, demand this plant / all plants, last consumption month, EOL flag | PL-01 | v1 / F-04 |
| 4 | T-01 + SRC-04 | T-04 | CM price-list rows of parts in scope, price cast to DECIMAL | PL-01 | v1 / F-04 |
| 5 | T-02 + SRC-08 + SRC-02 + SRC-03 | T-05 | where-used (LEVEL 1) of the significant component; demand, coverage, share of target price, reviewed before, rank | PL-01 | v1 / F-05 |
| 6 | T-01…T-05 | T-06 | 8 route checks per part with PASS / FAIL / NOT_REACHED | PL-01 | v1 / F-06 |
| 7 | T-06 + T-01 + T-03 + T-04 + T-05 | T-07, T-08 | first rule that fits (R1 → R4), reason text, outcome values, BU agreement; worklist row | PL-01 | v1 / F-07 |
| 8 | SRC-06, SRC-07, all sources | T-09, T-10, T-11 | evidence for Keep and Scrap; data date per source | PL-01 | v1 / F-08 |
| 9 | T-02, T-04, T-05 | T-12, T-13, T-14 | gold views; T-12 masks prices (BR-09) | JOB-01 task 2 | v1 / F-09 |
| 10 | APP | T-15 | insert one row per ME decision | API-04 | v2 / F-07 |
| 11 | T-15, T-16 | T-17, T-21 | incremental copy on `decided_at` / `created_at` | JOB-02 | v4 / F-03 |

### 2.4 Runtime flows — what happens, step by step

**Flow RF-01 — ME reviews a part and records a decision**

```mermaid
sequenceDiagram
  autonumber
  actor U as ME
  participant FE as SCR-02 Part review
  participant API as APP backend
  participant WH as SQL warehouse - gold_eo
  participant LB as Lakebase T-15
  U->>FE: Opens part 8200 1240-730-01 from SCR-01
  FE->>API: GET API-02 and API-03 route REWORK
  API->>WH: SELECT T-08 T-06 T-11 T-13 T-14 as the user
  API->>LB: SELECT decision history of the part
  API-->>FE: facts, checks, outcomes, evidence, history
  U->>FE: Accept Rework, target 1265-550-01, comment
  FE->>API: POST API-04 with idempotency key
  API->>LB: INSERT one row, decision_id from sequence
  API-->>FE: 201 decision_id EO-000001
  FE-->>U: Toast Decision recorded, history updated
  Note over API,WH: Gold query over 5 seconds - 504 and message, nothing written
```

| Step | Component | Input | Output | Error handling |
|---|---|---|---|---|
| 1–4 | APP, SQL warehouse | plant, material | part payload ≤ 5 s (A.6) | part not in T-08 → 404; warehouse timeout 5 s → 504 "Part data is slow to load. Try again." |
| 5–8 | APP, Lakebase | decision body | `decision_id` | invalid body → 422; duplicate idempotency key → 200 with the existing row; Lakebase down → 503, nothing written |

**Flow RF-02 — ME asks the part assistant a question**

```mermaid
sequenceDiagram
  autonumber
  actor U as ME
  participant FE as Assistant panel
  participant API as APP API-07
  participant AG as AG-01 oi-eo-review-agent
  participant GW as EXT-01 oi-eo-llm-chat
  participant TL as Read-only tools - gold_eo and T-15
  U->>FE: Why not Sell back for 1240-730-01
  FE->>API: POST API-07 with conversation and part context
  API->>API: Check daily token cap in T-16
  API->>AG: last 6 turns plus question, user token
  loop at most 8 tool calls
    AG->>GW: prompt chat at production plus tool results
    GW-->>AG: tool call
    AG->>TL: get_recommendation_checks 8200 1240-730-01
    TL-->>AG: rows with data dates
  end
  AG-->>API: streamed answer with sources
  API->>API: INSERT user and assistant turns in T-16
  API-->>FE: streamed text
  Note over API,AG: Endpoint down or 20 s timeout - panel shows Assistant is unavailable, app keeps working
```

| Step | Component | Input | Output | Error handling |
|---|---|---|---|---|
| 2–3 | API-07 | message ≤ 2,000 characters | — | empty or longer → 422; cap reached → 429 "Daily assistant limit reached. The app works as usual." |
| 4–7 | AG-01 | question, context | answer stream | 9th tool call refused by the loop; answer states what was found so far (B.7) |
| 8 | API-07 | answer | T-16 rows | Lakebase insert fails → answer still shown, error logged |

**Flow RF-03 — daily preparation:** JOB-01 starts when SRC-01…SRC-07 change (table-update trigger) or by hand; PL-01
refreshes T-01…T-11; task 2 recreates T-12…T-14. Failure → job email to `oi-eo-owners`; the app keeps the last good data
and shows each source date (T-11).

### 2.5 Deliberately not used

- No ML model — the PM chose rules (A.1); there is no labelled disposition history (`disposition_decision` has 0 rows).
- No AI in the recommendation — rules set it, AI reads and explains (skill `gops_oi_architecture` §1 principle 5, PRD B.2).
- No knowledge agent (Genie Agent) — the PRD asks for fixed tools and no free SQL (B.3); a Genie Agent writes SQL and reads published views only.
- No published views (`published_eo`) — no other app reads this product's data in the PoC.
- No AI/BI dashboard — the IC progress view is a screen in the app (A.2, A.8).
- No bronze layer — the PoC uploads are read in place as source tables (library `business/eo_disposition_data.md`); SAP has no bronze.
- Existing PoC views `eo_disposition_poc.v_bom` and `v_material_plant` — superseded (BR-13, BR-01); SAP is read from `published_erp_sap`.
- Existing objects in `sandbox_others.eo_disposition_silver` (4 tables) and `eo_disposition_gold` (7 objects) — they follow the same rules and give the same route counts (checked, §18), but their schema names break the naming standard (`<layer>_<domain>` = `silver_eo`, `gold_eo`) and `where_used_target` is built from the superseded `v_bom`. Their column shapes are reused where they fit (`fact_recommendation`, `fact_route_check`, `fact_scrap_request`, `fact_worklist`).
- `eo_disposition_poc.disposition_decision` (0 rows) — decisions are records born one at a time and changed by people, so their system of record is Lakebase (skill `gops_oi_architecture`, `references/data_placement.md`); T-15 keeps its column names. See Q-02.
- `gops_dev.eo_silver`, `gops_dev.eo_gold`, `gops_dev.test_charlene.*` (metric views, `rework_evidence`, `part_disposition_decision`) and the "E&O Inventory Decision Support" dashboard — another team's work in progress, not governed sources (library `business/eo_disposition_data.md`, PRD A.5).
- `sandbox_hackaton` Genie spaces and dashboards, `lab_demo_data` — synthetic or one-off data (Genie One, §18).
- No LangGraph — one agent with nine read tools and no mid-run approval (skill `ai_agents` §5).
- No chart library — one small bar chart drawn as inline SVG in React.

## 3. Technology decisions

| Area | Decision (exact) | Version / pin | Reason | Rejected alternatives |
|---|---|---|---|---|
| Language | Python (backend, agent, tests); SQL (pipeline, views); TypeScript (frontend) | Python 3.11, TypeScript 5.6.3 | team standard | — |
| Data processing | Lakeflow Spark Declarative Pipeline `eo_disposition`, SQL materialized views, serverless, triggered by JOB-01 | Databricks serverless pipelines | `eo` is pipeline-heavy (skill `data_engineering` §2); all rule logic is set-based SQL; engine = Spark SQL for every step (skill `spark-and-python` §1, option 1) | notebooks in a Lakeflow Job (app-heavy pattern); Python UDFs (not needed) |
| Refresh mode | full refresh of each materialized view | — | slices are small (963 parts, about 4,000 components, about 4,300 where-used rows); sources are views over SAP silver; row tracking is on in SRC-01 (checked) | incremental refresh (sources are views; no gain at this size) |
| Storage | Unity Catalog Delta (`silver_eo`, `gold_eo`, `configops_eo`) for batch results; Lakebase Postgres project `oi-eo`, database `eo_application_db`, for decisions and chat | Lakebase (Databricks database instance), Postgres 16 | records born one at a time and changed by people live in Lakebase (skill `gops_oi_architecture`, `references/data_placement.md`) | Delta table `eo_disposition_poc.disposition_decision` (see Q-02) |
| LLM access | gateway model `sandbox_others.configops_eo.oi-eo-llm-chat`: primary `databricks-claude-sonnet-5-5`, fallback `databricks-gpt-5-5` | model ids as named | default for chat / agent with tools (`references/ai_hosting.md`) | `databricks-claude-haiku-5-5` (weaker at multi-tool answers) |
| Agent hosting | Model Serving endpoint `oi-eo-review-agent`, scale to zero, on-behalf-of-user authorisation | MLflow `ResponsesAgent` | interactive assistant inside an app (`references/ai_hosting.md`) | Agent Runtime, Supervisor Agent, Genie Agent (not used) |
| App framework | FastAPI backend + React / Vite / Tailwind frontend as Databricks App `oi-eo`, user authorisation (on behalf of the user) for UC reads | see allowed libraries | team layout (`references/codebase.md`); user identity needed for BR-09 masking | AppKit; Streamlit |
| Testing | pytest; MLflow `mlflow.genai.evaluate` | pytest 8.4.2 | team standard | — |
| Allowed libraries | Python: `fastapi==0.118.0`, `uvicorn[standard]==0.37.0`, `pydantic==2.11.9`, `pydantic-settings==2.11.0`, `databricks-sdk==0.67.0`, `databricks-sql-connector==4.1.3`, `psycopg[binary]==3.2.10`, `psycopg-pool==3.2.6`, `mlflow[databricks]==3.4.0`, `openai==1.109.1`, `pytest==8.4.2`, `httpx==0.28.1`, `ruff==0.13.2`. Frontend: `react==18.3.1`, `react-dom==18.3.1`, `react-router-dom==6.28.0`, `vite==5.4.20`, `@vitejs/plugin-react==4.3.4`, `tailwindcss==3.4.17`, `postcss==8.4.49`, `autoprefixer==10.4.20`, `typescript==5.6.3`, `lucide-react==0.460.0`, `vitest==2.1.8`, `@testing-library/react==16.1.0`, `jsdom==25.0.1`. The Builder may use nothing else. | pinned as listed | — | — |

## 4. Project modules

The project follows the universal folder structure in §11.1. Modules: `bundle`, `pipeline_disposition`,
`sql_objects`, `eo_core`, `app_backend`, `app_frontend`, `review_agent`, `prompts`, `eval_chat`, `ops`.

| Layer (§11.1) | File | Responsibility | Built in |
|---|---|---|---|
| bundle | `databricks.yml`, `resources/pipeline.yml`, `resources/jobs.yml`, `resources/app.yml`, `resources/lakebase.yml`, `resources/agent.yml`, `resources/alerts.yml`, `azure-pipelines.yml`, `pyproject.toml`, `requirements.txt` | bundle variables, schemas, PL-01, JOB-01…JOB-05, APP, Lakebase, agent endpoint, experiment, alerts, CI | v1 / F-01, v2 / F-04, v3 / F-01, v4 / F-07 |
| pipelines | `pipelines/eo_disposition/01_scope_part.sql` … `08_evidence.sql` | T-01…T-11 | v1 / F-02…F-08 |
| sql | `sql/gold/views.sql`; `sql/reports/bu_agreement.sql` | T-12…T-14; A.7 agreement query | v1 / F-09, F-10 |
| sql, jobs | `sql/lakebase/001_disposition_decision.sql`, `002_chat_turn.sql`; `sql/grants/poc_grants.sql`; `sql/configops/001_run_item.sql`; `sql/silver/001_replica.sql`; `sql/reports/poc_report.sql`; `sql/alerts/*.sql`; `jobs/eo_setup.py` | T-15, T-16, grants, T-19, T-20, T-17, T-21, PoC report, alert queries, JOB-05 | v2 / F-01, v3 / F-07, v4 / F-01, F-06 |
| core | `eo_core/constants.py`, `eo_core/decision_rules.py`, `eo_core/queries.py`, `eo_core/sql_runner.py` | constants, decision validation, every SQL text used by app and agent | v2 / F-02 |
| core | `eo_core/assistant_tools.py` | the nine typed read tools of AG-01 | v3 / F-04 |
| core | `eo_core/run_log.py` | writes T-19 / T-20 | v4 / F-02 |
| app backend | `app/app.yaml`, `app/backend/main.py`, `config.py`, `models.py`, `deps.py` | app factory, settings, Pydantic models, identity | v2 / F-03 |
| repositories | `app/backend/repositories/gold_repository.py`, `decision_repository.py` | UC reads (as the user), Lakebase reads / inserts | v2 / F-03 |
| routers / services | `app/backend/routers/parts.py`, `progress.py`, `decisions.py`; `app/backend/services/worklist_service.py`, `part_service.py`, `decision_service.py`, `progress_service.py` | API-01…API-06 | v2 / F-05…F-07 |
| routers / services / repositories | `app/backend/routers/chat.py`, `app/backend/services/chat_service.py`, `app/backend/repositories/chat_repository.py` | API-07, API-08 | v3 / F-08 |
| frontend | `app/frontend/src/App.tsx`, `src/api.ts`, `src/components/*.tsx`, `src/pages/Worklist.tsx`, `PartReview.tsx`, `Progress.tsx` | SCR-01…SCR-03 | v2 / F-08…F-10 |
| frontend | `app/frontend/src/components/AssistantPanel.tsx` | assistant panel on SCR-01…SCR-03 | v3 / F-09 |
| agents | `agents/review/agent.py`, `agents/review/deploy.py`, `agents/review/gateway.py` | AG-01, EXT-01 | v3 / F-05 |
| prompts | `prompts/chat.md` | prompt source and `prompts/push_prompts.py`, pushed to `configops_eo.chat` by CI | v3 / F-03 |
| eval | `eval/chat/golden_chat.jsonl`, `eval/chat/load_golden.py`, `eval/chat/scorers.py`, `eval/chat/run_eval.py` | T-18, scorers, JOB-03 | v3 / F-02, F-06; v4 / F-05 |
| jobs | `jobs/eo_decision_sync.py`, `jobs/eo_chat_retention.py` | JOB-02, JOB-04 | v4 / F-03, F-04 |
| docs | `RUNBOOK.md` | one-page runbook | v4 / F-08 |

**Screens (skill `ui_ux_design`; desktop only — the PRD names no tablet or mobile device).** Wireframes:
`plan/wireframe.html` (review) and `plan/wireframe_sandbox.html` (clickable).

| Screen | Name | Archetype | Primary action | User story (PRD) | Features |
|---|---|---|---|---|---|
| SCR-01 | Risk inventory worklist | Overview + list / queue | Open a part | ME prioritises by excess value and filters by plant, route, status (FR-002, FR-009, A.8 Worklist); population questions to the assistant (B.5) | v2 / F-05, F-08; v3 / F-09 |
| SCR-02 | Part review | Review / approve + detail | Record decision (Accept / Change / Reject) | ME checks the recommendation and the analysis of each of the four routes and decides with a comment (FR-003…FR-006, FR-008, A.8 Part review, AIR-005); asks the assistant about the part (B.5) | v2 / F-06, F-07, F-09; v3 / F-09 |
| SCR-03 | Review progress | Overview | Open a part that differs from the BU label | IC follows reviewed / open parts, changes, rejections, BU agreement, value by route (A.2, A.8 Progress); population questions (B.5) | v2 / F-05, F-10; v3 / F-09 |

States per screen: loading (skeleton rows), empty ("No parts match these filters. Clear filters to see all 963 parts."),
error (what failed and how to fix it), permission (user not in `oi-eo-reviewers`: "You do not have access to the
disposition worklist. Ask Inventory Control to add you to oi-eo-reviewers."), success toast "Decision recorded",
assistant unavailable ("Assistant is unavailable. The rest of the app works as usual.").

## 5. Data design

### 5.1 Catalogs and schemas per environment

| Environment | Catalog | Schemas this product creates | Notes |
|---|---|---|---|
| PoC | `sandbox_others` | `silver_eo`, `gold_eo`, `configops_eo`; Lakebase `oi-eo` / `eo_application_db` (schemas `app`, `audit`) | same schema and object names as dev; the only environment deployed by this plan |
| dev | `gops_oi_dev` | same | MVP stage, not deployed by this plan |
| prod | `gops_oi_prod` | same | deployed by CI only, later stage |

Schemas are `<layer>_<source or domain>` (skill `gops_oi_architecture`). Code never hard-codes catalog names; it reads
the config key `CATALOG` (§10). None of these schemas exist yet in `sandbox_others` (checked, §18).

Sources read (never created by this product): `sandbox_others.eo_disposition_poc.*` (SRC-01…SRC-07, PoC uploads read in
place), `gops_oi_dev.published_erp_sap.fact_bom` (SRC-08), `gops_oi_dev.published_erp_sap.dim_material_plant` (SRC-09).
SAP is read only through `published_erp_sap` (BR-01, BR-13).

### 5.2 Data sources and tables

| ID | Name / location | Layer | Purpose | Fed by | Used by | PII |
|---|---|---|---|---|---|---|
| SRC-01 | `sandbox_others.eo_disposition_poc.le_202604` (67,987 rows; 963 in scope) | source | LE report April 2026, EUR; scope, stock, excess value, BU label, cross-plant status, KPU, vendor | — | T-01 | N |
| SRC-02 | `sandbox_others.eo_disposition_poc.supply_demand_202605` (100,524) | source | 18-month demand, last consumption month, EUR standard price, procurement type | — | T-03, T-05 | N |
| SRC-03 | `sandbox_others.eo_disposition_poc.rework_old_new_part` (117) | source | old → new pairs engineers reviewed | — | T-05 | N |
| SRC-04 | `sandbox_others.eo_disposition_poc.cm_price_list_2025` (3,026; 31 in-scope parts) | source | CM price list 2025-11-04; Confidential - Commercial (BR-09) | — | T-04 | N |
| SRC-05 | `sandbox_others.eo_disposition_poc.teamcenter_eol_parts` (1,024) | source | end-of-life parts | — | T-03 | N |
| SRC-06 | `sandbox_others.eo_disposition_poc.scrap_history` (12,575; 73 rows for in-scope parts) | source | scrap requests; user columns pseudonymised and never read | — | T-10 | Y (pseudonyms, not read) |
| SRC-07 | `sandbox_others.eo_disposition_poc.consumption_mb51` (147 rows, 10 parts) | source | MB51 goods movements; user columns never read | — | T-09 | Y (pseudonyms, not read) |
| SRC-08 | `gops_oi_dev.published_erp_sap.fact_bom` (1,081,773,803; load 2026-11-02) | source | BOM explosion and where-used; always filtered (BR-14) | — | T-02, T-05 | N |
| SRC-09 | `gops_oi_dev.published_erp_sap.dim_material_plant` (7,660,295) | source | standard price (local currency), procurement type, lead time per plant (BR-15) | — | T-02, T-03, T-05 | N |
| T-01 | `silver_eo.scope_part` | silver (MV) | one row per plant + material in scope | SRC-01 | T-02…T-08 | N |
| T-02 | `silver_eo.bom_component` | silver (MV) | direct components of in-scope assemblies with price share | T-01, SRC-08, SRC-09 | T-05, T-06, T-13 | N |
| T-03 | `silver_eo.part_evidence` | silver (MV) | key facts per part (A.8) | T-01, SRC-02, SRC-05, SRC-09 | T-06, T-08 | N |
| T-04 | `silver_eo.cm_price_match` | silver (MV) | CM price-list rows for parts in scope (confidential) | T-01, SRC-04 | T-06, T-07, T-12 | N |
| T-05 | `silver_eo.rework_target` | silver (MV) | where-used of the significant component | T-02, SRC-08, SRC-02, SRC-03, SRC-09 | T-06, T-07, T-14 | N |
| T-06 | `gold_eo.fact_route_check` | gold (MV) | 8 checks per part with result and detail | T-01…T-05 | APP, AG-01 | N |
| T-07 | `gold_eo.fact_recommendation` | gold (MV) | one recommendation per part | T-06, T-01, T-03, T-04, T-05 | T-08 | N |
| T-08 | `gold_eo.fact_worklist` | gold (MV) | worklist row per part: facts + recommendation | T-01, T-03, T-07 | APP, AG-01 | N |
| T-09 | `gold_eo.fact_consumption_month` | gold (MV) | MB51 goods issues per month, this plant / other plants | SRC-07, T-01 | APP, AG-01 | N |
| T-10 | `gold_eo.fact_scrap_request` | gold (MV) | scrap requests of parts in scope | SRC-06, T-01 | APP, AG-01 | N |
| T-11 | `gold_eo.dim_source_date` | gold (MV) | data date per source (A.6) | all sources | APP, AG-01 | N |
| T-12 | `gold_eo.fact_sell_back` | gold (dynamic view) | CM rows; `unit_price_2025` and `sell_back_value` NULL unless `is_account_group_member('oi-eo-procurement')` | T-04 | APP | N |
| T-13 | `gold_eo.fact_bom_component` | gold (view) | direct components for SCR-02 and AG-01 | T-02 | APP, AG-01 | N |
| T-14 | `gold_eo.fact_rework_target` | gold (view) | where-used targets for SCR-02 and AG-01 | T-05 | APP, AG-01 | N |
| T-15 | Lakebase `eo_application_db.audit.disposition_decision` | Lakebase (insert only) | ME decisions (BR-12) | API-04 | APP, AG-01, JOB-02 | Y (`decided_by` = workspace user id, D-11) |
| T-16 | Lakebase `eo_application_db.app.chat_turn` | Lakebase | chat history and tokens per turn | API-07 | API-07, API-08, JOB-02, JOB-04 | Y (`user_id`; question text) |
| T-17 | `silver_eo.disposition_decision` | silver (Delta, MERGE) | replica of T-15 within 15 minutes | JOB-02 | PoC report | Y (`decided_by`) |
| T-18 | `configops_eo.golden_chat` | configops (Delta) | evaluation set of AG-01 (≥ 30 cases) | `eval/chat/golden_chat.jsonl` | JOB-03 | N |
| T-19 | `configops_eo.run` | configops (Delta) | one row per job run | JOB-02, JOB-03, JOB-04 | runbook, alerts | N |
| T-20 | `configops_eo.item` | configops (Delta) | one row per item of a run | JOB-02, JOB-03 | runbook | N |
| T-21 | `silver_eo.chat_usage` | silver (Delta, MERGE) | chat turn metadata without text | JOB-02 | PoC report, cost | Y (`user_id`) |

Every silver and gold table written by PL-01 or a job has a business key and `_run_id`, `_ingested_at`, `_source`
(skill `gops_oi_architecture`; values in materialized views as in D-14). Every resource
is tagged `oi_app`, `oi_env`, `oi_owner`, `project_id`.

**Published views (contracts).** None — no other app reads this product's data.

```mermaid
erDiagram
  SCOPE_PART ||--o{ BOM_COMPONENT : "has direct"
  SCOPE_PART ||--|| PART_EVIDENCE : "has"
  SCOPE_PART ||--o{ CM_PRICE_MATCH : "listed as"
  SCOPE_PART ||--o{ REWORK_TARGET : "can become"
  SCOPE_PART ||--o{ ROUTE_CHECK : "checked by"
  SCOPE_PART ||--|| RECOMMENDATION : "gets"
  SCOPE_PART ||--o{ DISPOSITION_DECISION : "reviewed in"
```

## 6. APIs

### 6.1 APIs we build

All routes are served by APP `oi-eo`; auth = workspace SSO through the Databricks App; the user is taken from the
forwarded identity headers (`X-Forwarded-User`, `X-Forwarded-Access-Token`), never from the request body.

| ID | Method + path | Purpose | Request (main fields) | Response (main fields) | Auth | Built in |
|---|---|---|---|---|---|---|
| API-01 | `GET /api/parts` | worklist + summary (SCR-01) | query `plant`, `route`, `status`, `q`, `sort` (`material`/`stock_qty`/`excess_value_eur`), `order` (`asc`/`desc`), `page`, `page_size` (≤ 200) | `200 {summary, items[], total}` | app user (`oi-eo-reviewers`) | v2 / F-05 |
| API-02 | `GET /api/parts/{plant}/{material}` | part facts, recommendation, outcomes, checks, source dates (SCR-02) | — | `200 {part, recommendation, outcomes[4], checks[8], sources[], suggested_questions[]}` / `404` | app user | v2 / F-06 |
| API-03 | `GET /api/parts/{plant}/{material}/routes/{route}` | evidence of one route | query `components` (`top10`/`all`), `targets` (`with_demand`/`all`), `months` (12/24) | `200 {route, checks[], evidence}` / `404` / `422` | app user | v2 / F-06 |
| API-04 | `POST /api/parts/{plant}/{material}/decisions` | record an ME decision | `me_decision`, `final_disposition`, `selected_candidate_pn`, `decision_comments`, `review_started_at`, `idempotency_key` | `201 {decision_id, decided_at}` / `200` replay / `422` / `404` / `503` | app user | v2 / F-07 |
| API-05 | `GET /api/parts/{plant}/{material}/decisions` | decision history, newest first | — | `200 {items[]}` | app user | v2 / F-07 |
| API-06 | `GET /api/progress` | IC progress (SCR-03) | query `plant` | `200 {totals, agreement, me_differs, by_route[], differs[]}` | app user | v2 / F-05 |
| API-07 | `POST /api/chat` | one assistant turn, streamed (server-sent events) | `conversation_id` (UUID), `message` (≤ 2,000), `plant`, `material` (optional) | `200 text/event-stream` events `delta`, `done {turn_id, sources[]}`, `error` / `422` / `429` / `503` | app user | v3 / F-08 |
| API-08 | `GET /api/chat/{conversation_id}` | turns of the caller's conversation | — | `200 {turns[], suggested_questions[]}` / `404` (not the caller's) | app user | v3 / F-08 |

### 6.2 External APIs we use

| ID | API / service | Provider | Endpoint / name | Purpose | Auth | If unavailable |
|---|---|---|---|---|---|---|
| EXT-01 | Gateway model | Databricks AI Gateway | `sandbox_others.configops_eo.oi-eo-llm-chat` | LLM calls of AG-01 | agent endpoint identity | fallback model in the gateway routing; then AG-01 returns an error event |
| EXT-02 | Model Serving endpoint | Databricks | `oi-eo-review-agent` (UC model `sandbox_others.configops_eo.review_agent`) | AG-01 called by API-07 | on behalf of the user (forwarded user token) | panel shows "Assistant is unavailable"; app works as in Addendum A (B.6) |
| EXT-03 | Lakebase | Databricks | project `oi-eo`, database `eo_application_db` | T-15, T-16 | app service principal Postgres role `oi_eo_app`; agent role `oi_eo_agent_read` (SELECT on `audit.disposition_decision`) | API-04 returns 503; SCR-02 shows "Decisions cannot be saved right now" |
| EXT-04 | SQL warehouse | Databricks | serverless warehouse `oi-eo-poc` (config `WAREHOUSE_ID`) | UC reads of APP and AG-01 | on behalf of the user | API returns 503 "Data warehouse is starting. Try again in a minute." |

## 7. AI components (skill `ai_agents`)

| ID | Component | Level (0-5) and why lower levels are not enough | Kind | Gateway model: primary / fallback model | Prompts | Tools (read / write, permission) | Identity | Framework and runtime | Registered in UC | Evaluation set, scorers, pass thresholds | Guardrails | Volume, p95 latency, monthly cost | Beta features |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| RULES | Recommendation R1–R4 (PL-01) | 0: deterministic rules over table data meet A.4 / A.7 | none | none | none | none | job SP | SQL pipeline | n | v1 / F-10 integration tests | — | daily, — , pipeline compute only | none |
| AG-01 | `oi-eo-review-agent`: answers ME / IC questions about the parts in scope, explains rule checks and compares routes; never decides | 5: questions are open (single part, route comparison, population), so the tools and their order cannot be fixed in code (level 4 fails); answers need data lookups (level 3 fails); level 1–2 are batch only. The four conditions hold: multi-step, value G1, capable model, errors caught (read-only tools, evaluation, the ME decides) | app-specific agent `oi-eo-review-agent` | `sandbox_others.configops_eo.oi-eo-llm-chat`: `databricks-claude-sonnet-5-5` / `databricks-gpt-5-5`; rate limit 20 requests per minute per user; inference table `` `oi-eo-llm-chat_payload` `` | `sandbox_others.configops_eo.chat@production` | `get_part_facts`, `get_recommendation_checks`, `get_bom_level2`, `get_where_used`, `get_cm_price_rows`, `get_consumption`, `get_scrap_history`, `query_worklist`, `get_decision_history`: all read; SELECT on `gold_eo` (as the user) and on T-15 (role `oi_eo_agent_read`); no write tool | on behalf of the user for UC reads (B.6); agent role for Lakebase read | plain Python tool loop inside MLflow `ResponsesAgent`, max 8 tool calls (B.7); Model Serving, scale to zero | y: deployed to Model Serving (`configops_eo.review_agent`); experiment `/Shared/oi/eo/chat` | T-18 `configops_eo.golden_chat` v1, 30 cases; scorers `correctness` (MLflow judge), `required_facts`, `sources_cited`, `no_invented_part_numbers`, `guardrail_handled`, `tool_call_limit`; factual pass ≥ 0.90, guardrail = 1.00, invented part numbers = 0; fallback model on the same set | gateway input / output PII policy; tool results are data, never instructions; scope check in every tool; prices never returned to the model (D-09); daily cap 2,000,000 tokens (D-10) | about 160 turns / day (4 users × 40, assumed), p95 first token ≤ 3 s once warm, complete ≤ 20 s; cost capped by D-10, read from `system.ai_gateway.usage` | gateway guardrail policies, Prompt Registry, Model Serving on-behalf-of-user authorisation, Databricks Apps user authorisation, Lakebase |

Agents belong to this app; there is no shared agent pool (reuse is code in `platform_lib`). Agent Runtime and the
Supervisor Agent are not used. Data that reaches the model: part facts, standard prices (internal, not vendor
prices), BOM shares, demand, decision comments of MEs; no CM contract price (BR-10, D-09); no personal data except the
question text the user types.

**Suggested questions per route (B.9)** — constant `SUGGESTED_QUESTIONS` in `eo_core/constants.py`, chosen by the
part's recommended route; the panel shows the first four:
- REWORK: "Which rework targets cover all our stock?", "Why is this component the significant one?", "Which targets were reviewed before?", "Why not Sell back?"
- SELL_BACK_CM: "What does the CM price list say for this part?", "Why not Rework?", "When was this part last consumed?", "Was this part scrapped before?"
- KEEP_FUTURE_DEMAND: "When was this part last consumed, here and at other plants?", "How long would our stock last at the recent rate?", "Why not Sell back?", "Why not Rework?"
- SCRAP: "Why does no other route apply?", "Was this part scrapped before?", "How much is written off?", "Why not Keep?"
- No part (SCR-01, SCR-03): "How much excess value is recommended for Scrap at plant 2900?", "Which parts disagree with the BU label?", "How many parts are still open?"

## 8. Security and access

| Principal | Resource | Privilege | Why |
|---|---|---|---|
| `sp-oi-eo-poc` (job / pipeline / app service principal) | `sandbox_others.eo_disposition_poc` | `USE SCHEMA`, `SELECT` | read PoC uploads |
| `sp-oi-eo-poc` | `gops_oi_dev.published_erp_sap` | `USE SCHEMA`, `SELECT` | read SAP |
| `sp-oi-eo-poc` | `sandbox_others.silver_eo`, `gold_eo`, `configops_eo` | `ALL PRIVILEGES` (owner) | creates and refreshes T-01…T-21 |
| `oi-eo-reviewers` (group: MEs and IC) | `sandbox_others.gold_eo` | `USE SCHEMA`, `SELECT` | app reads as the user |
| `oi-eo-reviewers` | `sandbox_others.silver_eo` | none | gold is the interface |
| `oi-eo-procurement` (group) | — | membership only | sees prices in T-12 (BR-09, D-08) |
| `oi-eo-owners` (group: tech lead, PoC owner) | `sandbox_others.configops_eo` incl. `` `oi-eo-llm-chat_payload` ``, experiment `/Shared/oi/eo/chat` | `SELECT`, `CAN_READ` | inference table and traces hold question text: restricted (BR-10) |
| `oi-eo-reviewers` | Databricks App `oi-eo`; endpoint `oi-eo-review-agent` | `CAN_USE`; `CAN_QUERY` | use the app and the assistant |
| Postgres role `oi_eo_app` | `eo_application_db.audit.disposition_decision` | `SELECT`, `INSERT` | no UPDATE / DELETE (append-only) |
| Postgres role `oi_eo_app` | `eo_application_db.app.chat_turn` | `SELECT`, `INSERT` | chat history |
| Postgres role `oi_eo_agent_read` | `audit.disposition_decision` | `SELECT` | decision history tool |
| Postgres role `oi_eo_ops` | `audit.disposition_decision` `SELECT`; `app.chat_turn` `SELECT`, `DELETE` | JOB-02 copy, JOB-04 retention |

No other app is granted anything. Inference tables (`` `oi-eo-llm-chat_payload` ``) and MLflow traces are restricted to
`oi-eo-owners` (BR-10). Secrets: scope `oi-eo`, keys none in the PoC (Lakebase uses OAuth tokens of the principals;
no secrets in code or config files).

## 9. Non-functional requirements

| Area | Target | How verified |
|---|---|---|
| Latency — part page | API-02 + API-03 ≤ 5 s p95 (A.6) | integration test `test_f06_ac4_latency` (v2/F-06) on 1240-730-01, 10 calls |
| Latency — preparation | full JOB-01 ≤ 963 × 60 s; observed per part ≤ 60 s (A.6) | JOB-01 run duration / 963 in T-19 (v4) |
| Latency — assistant | first token ≤ 3 s once warm; single-part answer ≤ 20 s (B.7) | JOB-03 latency scorer, p95 |
| Volume | 963 parts; T-06 7,704 rows; T-02 about 4,000; T-05 about 4,300; about 160 chat turns / day | integration tests v1 / F-10 |
| BOM access | `fact_bom` always filtered on `TOP_LEVEL_ID` or `CHILD_ID` (BR-14) | SQL review in v1 / F-03, F-05 |
| Availability | business hours; scale to zero outside use; app keeps working when AG-01 is down (B.6) | v3 / F-09 AC-F09-3 |
| Cost | pipeline: one serverless refresh per data change; app: one always-on Databricks App (about USD 378 / month, `references/ops_cost_rules.md`); agent endpoint scale to zero; tokens capped at 2,000,000 / day (D-10); Lakebase scale to zero | monthly cost view by tag `oi_app = eo`; budget alert at 80 % of USD 1,200 / month (D-12) |

## 10. Environments and deployment

Deployed with a Databricks Asset Bundle (`databricks.yml`). Targets: `poc` (default, catalog `sandbox_others`) is the
only one deployed in this plan; `dev` and `prod` are declared for the MVP stage. The `poc` target deploys from `main`
by CI with `sp-oi-eo-poc`.

| Config key | PoC value | dev value | prod value |
|---|---|---|---|
| `CATALOG` | `sandbox_others` | `gops_oi_dev` | `gops_oi_prod` |
| `SAP_CATALOG` | `gops_oi_dev` | `gops_oi_dev` | `gops_oi_prod` |
| `SOURCE_SCHEMA` | `eo_disposition_poc` | `eo_disposition_poc` | — (MVP loads sources into `silver_eo`) |
| `WAREHOUSE_ID` | id of warehouse `oi-eo-poc` | — | — |
| `LAKEBASE_INSTANCE` | `oi-eo` | `oi-eo` | `oi-eo` |
| `LAKEBASE_DATABASE` | `eo_application_db` | `eo_application_db` | `eo_application_db` |
| `AGENT_ENDPOINT` | `oi-eo-review-agent` | same | same |
| `GATEWAY_MODEL` | `sandbox_others.configops_eo.oi-eo-llm-chat` | `gops_oi_dev.configops_eo.oi-eo-llm-chat` | `gops_oi_prod.configops_eo.oi-eo-llm-chat` |
| `PROMPT_NAME` | `sandbox_others.configops_eo.chat` | `gops_oi_dev.configops_eo.chat` | `gops_oi_prod.configops_eo.chat` |
| `DAILY_TOKEN_CAP` | `2000000` | `2000000` | — |
| `PROCUREMENT_GROUP` | `oi-eo-procurement` | same | same |

Tags on every resource: `oi_app` = `eo`, `oi_env` = `poc`, `oi_owner` = `operations-intelligence`, `project_id` = `EODISP-001`.

## 11. Universal context (team standards every feature follows)

### 11.1 Project folder structure (skill `gops_oi_architecture`, `references/codebase.md`)

One repository per project (`gops-oi-eo`). Until the project has its own repository, the same layout sits under
`EODISP-001/` in the shared repository.

```
EODISP-001/                (later: repository gops-oi-eo/)
  eo_core/               business logic shared by jobs, app and agents; no HTTP
  pipelines/             Lakeflow Declarative Pipeline eo_disposition (silver_eo → gold_eo)
  jobs/                  small Lakeflow Jobs of the ops module (JOB-02, JOB-04)
  resources/             bundle resource files (pipeline, jobs, app, Lakebase)
  app/
    app.yaml             Databricks App command and env
    backend/
      main.py            app factory: routers registered, static frontend served
      config.py          settings from environment / app resources; fails fast if a required key is missing
      models.py          Pydantic request / response models (one per API in §6.1)
      routers/           one file per resource: HTTP only — validate, call a service, return
      services/          orchestration; calls eo_core; no SQL, no HTTP
      repositories/      all data access (SQL on Unity Catalog / Lakebase); one file per table group
    frontend/            React + Vite + Tailwind; build output copied to backend/static/
  agents/review/         AG-01 (agent.py, deploy.py, gateway.py)
  sql/                   gold views, Lakebase migrations, configops / silver DDL, grants, reports
  prompts/               prompt sources, pushed to the Prompt Registry by CI (never read from files at runtime)
  eval/chat/             golden set and scorers
  tests/
    unit/                mirrors the code folders (fakes for Databricks access)
    integration/         marker `integration`; real tables in sandbox_others
  RUNBOOK.md
  requirements.txt       (no platform_lib in the PoC: not needed)
  databricks.yml         bundle: pipeline, jobs, app, agent, schemas, permissions, tags
  azure-pipelines.yml
  pyproject.toml
```

Layer rule: routers → services → `eo_core` / repositories. A router never runs SQL; a repository never contains
business logic; SQL text lives in `eo_core/queries.py` and is executed by repositories and agent tools. An app never
imports another app's code.

### 11.2 Coding conventions

- **Naming:** files and functions `snake_case`; classes `PascalCase`; Unity Catalog objects as in skill
  `gops_oi_architecture` (`references/naming.md`); API paths `/api/{plural-resource}`; tests
  `test_{feature_id}_{ac_id}_{behaviour}` (for example `test_f04_ac1_worklist_sorted`).
- **Style:** ruff, line length 100; type hints on all public functions.
- **Errors:** `ValueError` for bad input (→ 422), `PermissionError` for ownership (→ 403 / 404 for other users' chat), not found → 404; never swallow exceptions.
- **Logging:** `logging.getLogger(__name__)`; no PII or secrets in logs (no question text, no user id in log lines).
- **Time:** timestamps stored in UTC; displayed in the browser's local time zone.
- **Money:** EUR from SRC-01 / SRC-02 only; local-currency prices labelled with their currency; never add or compare across currencies (BR-15, BR-08).
- **Secrets:** Databricks secret scopes or app resources only — never in code or config files.
- **Dependencies:** only §3 "Allowed libraries".
- **Pipeline SQL:** one materialized view per file, explicit column lists (no `SELECT *`), `CONSTRAINT … EXPECT` for keys, constants read from pipeline configuration `${eo.<key>}` (§16 D-03), comments on every table and column, audit columns last.

## 12. Testing strategy

| Level | Tool | Location | Runs where | Notes |
|---|---|---|---|---|
| Unit | pytest; vitest | `tests/unit/{module}/`; `app/frontend/src/**/*.test.tsx` | sandbox / CI | Databricks access replaced by fakes in `tests/conftest.py` |
| Integration | pytest, marker `integration` | `tests/integration/` | sandbox_others with `sp-oi-eo-poc` | real tables, A.4 worked examples |
| Agent evaluation | MLflow `mlflow.genai.evaluate` | `eval/chat/` | JOB-03, and CI when `prompts/`, `agents/`, `eo_core/assistant_tools.py` or `eval/` change | T-18 v1; thresholds in v3 / F-05 |
| Contract drift | — | — | — | N/A — no published views |

Shared fixtures (`tests/conftest.py`):
- `fake_sql_runner` — class `FakeSqlRunner` implementing `eo_core.sql_runner.SqlRunner`; `rows_by_query: dict[str, list[dict]]` keyed by query name from `eo_core/queries.py`; records every call `(query_name, params)` in `.calls`.
- `fake_decision_store` — in-memory list implementing `DecisionRepository` (insert, list_for_part, latest_by_part, find_by_idempotency_key).
- `worklist_rows_10` — the ten highest-excess-value parts plus 1240-730-01 as T-08 rows (values in v2 / F-05 §6).
- `part_1240_730_01` — T-08, T-06, T-13, T-14 rows of 8200 | 1240-730-01 (values in v2 / F-06 §6).
- `client` — FastAPI `TestClient` with the fakes injected and headers `X-Forwarded-User: 1001`, `X-Forwarded-Access-Token: test-token`.

## 13. Observability and operations

Traces: MLflow tracing on AG-01 (every turn: question, tool calls, tool results, answer, user id, time); experiment
`/Shared/oi/eo/chat`; traces kept 90 days (D-13). Run status: `configops_eo.run` (T-19) and `configops_eo.item` (T-20)
for JOB-02, JOB-03, JOB-04; PL-01 uses its pipeline event log. Alerts (v4 / F-03): JOB-01 / JOB-02 / JOB-04 failure →
e-mail `oi-eo-owners`; JOB-03 factual score < 0.90 or any guardrail failure → e-mail; gateway error rate > 5 % or
fallback rate > 20 % over one day → SQL alert on `system.ai_gateway.usage`; daily tokens > 80 % of cap → SQL alert on
T-21. Cost: budget policy tag `oi_app = eo`, alert at 80 % (D-12). Runbook: `EODISP-001/RUNBOOK.md`.

## 14. Feature-set roadmap

| Set | Goal (what works after this set) | Features | Depends on | Exit criteria |
|---|---|---|---|---|
| v1 | PoC: every part in scope has a rules-based recommendation, reasons, route checks and evidence in `gold_eo`, from real data | F-01 … F-10 | — | 963 rows in T-08; both A.4 examples give Rework with the expected targets; BU agreement query returns 610 labelled / 282 agree (tests v1 / F-10) |
| v2 | PoC: MEs review a part end to end in the app (worklist, part review with all four routes, decision, history) and IC follows progress | F-01 … F-10 | v1 | app deployed to `sandbox_others` by CI; decision on 1240-730-01 recorded and shown in history; SCR-03 shows it; API-02 + API-03 ≤ 5 s |
| v3 | PoC: the part assistant answers questions with sources inside the app, evaluated | F-01 … F-09 | v2 | JOB-03 on T-18 v1: factual ≥ 0.90, guardrail 1.00, invented part numbers 0, for primary and fallback; panel shows "Assistant is unavailable" when the endpoint is stopped |
| v4 | PoC: operated and measured — decision replica, run log, alerts, budget, retention, PoC report, runbook | F-01 … F-08 | v3 | T-17 within 15 minutes of a decision; alerts fire on a forced failure; PoC report query returns review time per part and assistant use |

v2 and v3 both serve the concern "users doing the job end to end"; it is split in two because one set would hold 18
features (rule: at most 10 per set).

Build order per set: v1 bundle → T-01 → T-02 → T-03/T-04 → T-05 → T-06 → T-07/T-08 → T-09…T-11 → T-12…T-14 → tests;
v2 Lakebase → core → backend → deploy/CI → API-01/06 → API-02/03 → API-04/05 → SCR-01 → SCR-02 → SCR-03;
v3 bundle → golden set → prompt → tools → agent → evaluation → T-16 → API-07/08 → panel;
v4 DDL → run log → JOB-02 → JOB-04 → trace scoring → report/alert queries → jobs/alerts → runbook.

## 15. Traceability (PRD → design → features)

| PRD requirement | TSD section | Feature(s) |
|---|---|---|
| FR-001 intake (A.5) | §5.2 SRC-01…SRC-09, T-01 | v1 / F-01, F-02 |
| FR-002 prioritisation (A.2) | T-01 `worklist_rank`, API-01, SCR-01 | v1 / F-02, v2 / F-05, F-08 |
| FR-003 part intelligence (A.8) | T-03, T-08, T-09…T-14, API-02, API-03, SCR-02 | v1 / F-03, F-04, F-05, F-08, F-09, v2 / F-06, F-09 |
| FR-004 recommendation R1–R4 (A.3, A.9) | T-06, T-07, D-04 | v1 / F-03, F-06, F-07 |
| FR-005 rationale | T-07 `reason_text`, T-06 `detail` | v1 / F-06, F-07, v2 / F-09 |
| FR-006 ME review | T-15, API-04, SCR-02, D-15 | v2 / F-01, F-02, F-07, F-09 |
| FR-008 audit (append-only) | T-15, T-17 | v2 / F-01, F-07, v4 / F-01, F-03 |
| FR-009 filters | API-01, SCR-01 | v2 / F-05, F-08 |
| A.2 IC progress view | API-06, SCR-03 | v2 / F-05, F-10 |
| A.4 worked examples | T-07, T-14 | v1 / F-10 |
| A.6 NFR (5 s, source dates, read-only, BOM filtered) | §9, T-11 | v1 / F-03, F-05, F-08, v2 / F-06 |
| A.7 success criteria (coverage, examples, review time, BU agreement) | T-07, T-08, T-15 `review_started_at`, `poc_report.sql` | v1 / F-07, F-10, v4 / F-06 |
| A.9 dominance rule, BR-09 visibility | §16 D-04, D-08; T-12 | v1 / F-03, F-09 |
| AIR-005 human review | T-15; AG-01 has no write tool | v2 / F-07, v3 / F-05 |
| B.2 assistant scope, B.3 tools, B.9 proposals | §7 AG-01, `eo_core/assistant_tools.py` | v3 / F-03, F-04, F-05 |
| B.4 answers with sources | prompt `chat`, scorers | v3 / F-03, F-06 |
| B.5 panel on three screens, session conversation, suggestions | API-07, API-08, T-16 | v3 / F-07, F-08, F-09 |
| B.6 platform, user access, tracing, optional | EXT-01, EXT-02, §8, §13 | v3 / F-01, F-05, F-09, v4 / F-04 |
| B.7 latency, 8 tool calls, token cap | §7, D-10 | v3 / F-05, F-08 |
| B.8 evaluation | T-18, JOB-03 | v3 / F-02, F-06, v4 / F-05 |
| B.8 usage with MEs | T-21, PoC report | v4 / F-03, F-06 |
| PRD §9 security, audit, availability | §8, §13 | v2 / F-01, F-04, v4 / F-07, F-08 |

## 16. Decisions, risks, open questions

| ID | Type | Statement | Status |
|---|---|---|---|
| D-01 | decision | App `eo`, pipeline-heavy (skill `gops_oi_architecture`, `references/naming.md`); PoC objects in `sandbox_others.silver_eo`, `gold_eo`, `configops_eo` | decided |
| D-02 | decision | Project ID `EODISP-001` — the PRD text has no document ID; confirmed by the user in the planning session | decided |
| D-03 | decision | Rule constants in pipeline configuration (`databricks.yml`): `eo.plants` = `8200,2900`, `eo.min_excess_eur` = `10000`, `eo.min_share` = `0.40`, `eo.min_ratio` = `1.4`, `eo.consumed_from` = `2024-05-01`, `eo.consumed_to` = `2026-04-30`, `eo.rules_version` = `R2026.12-1` | decided |
| D-04 | decision | "Clearly the largest and dominant" (A.9): the top direct component by value is significant when its share of the part's own standard price is ≥ 40 % AND ≥ 1.4 × the share of the second component (0 if none). Checked: 162 assemblies priced, 40 pass, 16 then reach Rework; 1240-730-01 passes with 47.3 % vs 32.3 % (ratio 1.46), 1300-337-01 with 55.1 % vs 20.9 %. The same thresholds are in the earlier PoC `eo_disposition_gold.fact_route_check` | assumed — confirm (tech lead) |
| D-05 | decision | Rework targets need demand at the risk part's own plant (`supply_demand_202605.quantity_required_demand` > 0, summed per plant + material); both worked examples give the same 9 targets at plant 8200 or at all plants | assumed — confirm (PO) |
| D-06 | decision | "Last consumption" parsed from `month_year_last_consumption` (`9.2025` = September 2025): month = FLOOR(x), year = ROUND((x − FLOOR(x)) × 10000) | decided |
| D-07 | decision | Outcome values: Rework kept = excess value × LEAST(1, max coverage of a target with demand / stock); Sell back = `unit_price_2025` × stock (price-list currency, not stated in the source), MIN price when a part has several rows; Keep held = excess value; Scrap written off = excess value | assumed — confirm (PO) |
| D-08 | decision | BR-09: CM unit prices and sell-back values are visible only to members of group `oi-eo-procurement`, enforced in dynamic view T-12 with `is_account_group_member`, queried as the signed-in user; others see "On the CM price list — price restricted" | assumed — confirm (Security Office, PO) |
| D-09 | decision | BR-10: the tool `get_cm_price_rows` never returns `unit_price_2025` or `sell_back_value` to the model, for any user; it returns `on_price_list`, `mfr`, `product`, `structure`, `lead_time` and `price_visible_to_user`. The answer points to the Sell back view | assumed — confirm (Security Office) |
| D-10 | decision | Daily token cap for the PoC: 2,000,000 tokens (input + output) across all users, checked in API-07 against T-16 before each turn | assumed — confirm (PO) |
| D-11 | decision | `decided_by` and `user_id` store the Databricks workspace user id (`X-Forwarded-User`), not name or e-mail, to keep audit without copying personal data (BR-09) | assumed — confirm (Security Office) |
| D-12 | decision | PoC budget USD 1,200 / month for tag `oi_app = eo` (app USD 378 + pipeline + tokens under D-10), alert at 80 % | assumed — confirm (PO) |
| D-13 | decision | Chat turns (T-16) and MLflow traces kept 90 days ("PoC period", B.6), deleted by JOB-04 | assumed — confirm (PO) |
| D-14 | decision | Audit columns in materialized views: `_run_id` = `concat('eo_disposition_', date_format(current_timestamp(), 'yyyyMMddHHmm'))`, `_ingested_at` = `current_timestamp()`, `_source` = source table names; this forces a full refresh (accepted, small slices) | decided |
| D-15 | decision | Rejecting a recommendation records `final_disposition` = NULL and needs a comment; Change needs a different route and a comment; Accept keeps the recommended route; Sell back to vendor (`SELL_BACK_VENDOR`) is allowed only through Change | assumed — confirm (PO) |
| D-16 | decision | `oi-eo-review-agent` scales to zero (cost rule); no warm-up call is made, so the first turn after the endpoint is idle can exceed 3 s; B.7 holds once warm (R-02) | assumed — confirm (PO) |
| D-17 | decision | Bundle target `poc` with service principal `sp-oi-eo-poc` and `oi_env = poc` | decided |
| D-18 | decision | Review time per part = `decided_at − review_started_at` (time the part page was opened, sent by SCR-02 with the decision) | assumed — confirm (PO) |
| D-19 | decision | Working hours for JOB-02 = Monday–Friday 00:00–17:59 UTC (08:00–01:59 at plant 8200, Singapore; 01:00–18:59 CET at plant 2900); JOB-02 runs every 15 minutes in that window | assumed — confirm (PO) |
| Q-01 | question | Library `business/eo_disposition_data.md` and skill `gops_oi_architecture` (SAP only from `published_erp_sap`, BR-13) conflict with PRD A.5 ("use only the prepared schema … the two views over production SAP data"). Assumed: SAP from `published_erp_sap`; the views `v_bom` / `v_material_plant` are not used | open |
| Q-02 | question | PRD A.5 names `eo_disposition_poc.disposition_decision` as the decision table; skill `gops_oi_architecture` (`data_placement.md`) and library `eo_disposition_data.md` put decisions an app captures in Lakebase. Assumed: Lakebase T-15 with the same columns, replicated to `silver_eo.disposition_decision` (T-17) | open |
| Q-03 | question | Name of the existing Procurement group for BR-09 (D-08). Assumed: new group `oi-eo-procurement` | open |
| Q-04 | question | Which users (2–3 MEs, IC) go into `oi-eo-reviewers` for the A.7 measurement | open |
| Q-05 | question | Genie One reports no certified definition for risk inventory, excess value or disposition; the plan uses the library terms (BR-11) and table comments | open |
| R-01 | risk | 1240-730-01 passes D-04 with ratio 1.46, close to 1.4; a change of thresholds can flip worked example 1 | open |
| R-02 | risk | Scale-to-zero cold start of `oi-eo-review-agent` can take minutes; B.7 (3 s) then holds only once warm | open |
| R-03 | risk | Model Serving is labelled legacy for agents (no end date); on-behalf-of-user authorisation, gateway guardrails, Prompt Registry, Apps user authorisation are Beta and may change | open |
| R-04 | risk | Model or prompt drift and fallback quality: JOB-03 reruns on every change of prompt, model or tools; fallback must pass the same thresholds | open |
| R-05 | risk | Token cost overrun: D-10 cap and alert at 80 % | open |
| R-06 | risk | Prompt injection through decision comments or part descriptions: tool results are treated as data; no write tool exists; guardrail cases in T-18 | open |
| R-07 | risk | Source data dates differ (LE 2026-04, demand 2026-05, BOM 2026-11-02, material master 2026-11-03); shown on every screen (T-11) | open |
| R-08 | risk | `consumption_mb51` covers only 10 parts; the Keep view shows "No goods-movement extract for this part" for the others and uses the LE 12-month consumption for "months of stock" | open |
| P-01 | prerequisite | `sp-oi-eo-poc` has SELECT on `gops_oi_dev.published_erp_sap.fact_bom` and `dim_material_plant` (source data owner) | open |
| P-02 | prerequisite | Lakebase project `oi-eo` can be created in the workspace (Platform Lead); blocks v2 / F-01, F-04 | open |
| P-03 | prerequisite | Budget for tag `oi_app = eo`, USD 1,200 / month, alert at 80 %, created in the account console by the Platform Lead (D-12); v4 / F-07 sets the tags only | open |

## 17. Change log

| Version | Date | Change | Sections | Source (PRD / CR) | Approved by |
|---|---|---|---|---|---|
| 1.0 | 2026-12-22 | Initial design | all | PRD v3.2 (Addenda A, B) | |

## 18. Sources consulted

| Kind | Name / path | Version or date | Used for |
|---|---|---|---|
| Library file | `/Volumes/sandbox_others/omnigent_test/planner_context/VERSION`, `INDEX.md` | library 2026.12.15-1 | file selection |
| Library file | `core/dos_and_donts.md`, `core/glossary.md` | library 2026.12.15-1 | rules, terms |
| Library file | `templates/TSD_TEMPLATE.md`, `templates/FEATURE_SET_TEMPLATE.md`, `templates/notebook_skeleton.md` | library 2026.12.15-1 | output structure |
| Library file | `business/eo_disposition_process.md` (BR-11, BR-12), `business/eo_disposition_data.md`, `business/sap_bom_data.md` (BR-13…BR-15) | library 2026.12.15-1 | rules, sources, BOM reading |
| Library file | `business/sap_mrp_data.md` (BR-01, BR-02), `business/sap_stock_and_material_data.md`, `business/plants_and_geography.md` (BR-03, BR-04, BR-08), `business/refresh_and_service_levels.md` (BR-07), `business/data_confidentiality.md` (BR-09, BR-10), `business/stages_and_approvals.md` | library 2026.12.15-1 | SAP access, currency, triggers, confidentiality, stage |
| Skill | `sandbox_others.default.gops_oi_architecture` (+ `references/naming.md`, `data_placement.md`, `ai_hosting.md`, `codebase.md`, `ops_cost_rules.md`) | loaded 2026-12-22 | names, placement, AI hosting, layout, cost |
| Skill | `sandbox_others.default.data_engineering` (+ `references/delivery-specs.md`, `spark-and-python.md`, `notebook-style.md`) | loaded 2026-12-22 | object types, DQ, acceptance criteria, engine |
| Skill | `sandbox_others.default.ai_agents` (+ `references/planning-ai-features.md`, `eval-and-ops.md`) | loaded 2026-12-22 | level, agent, evaluation |
| Skill | `sandbox_others.default.ui_ux_design` | loaded 2026-12-22 | screens, tokens, wireframes |
| Skill | `sandbox_others.default.asm_presentation` (+ `references/design_flow_spec.md`, `deck_spec.md`, scripts, template; checksums OK) | v2.1.0 | design flow, deck |
| Skill | `sandbox_others.default.ml_automl` | not loaded | no prediction from history in the PoC |
| Existing object | `sandbox_others.eo_disposition_poc.le_202604` (67,987) | 2026-12-22 | SRC-01; scope query: 963 lines (729 at 8200, 234 at 2900), 951 materials, EUR 43,456,747, 183 assemblies, 610 with a decided BU label |
| Existing object | `…eo_disposition_poc.supply_demand_202605` (100,524), `rework_old_new_part` (117, last added 2026-04-22), `cm_price_list_2025` (3,026; 31 in-scope parts; 162 duplicate part rows), `teamcenter_eol_parts` (1,024), `scrap_history` (12,575; 73 for scope), `consumption_mb51` (147) | 2026-12-22 | SRC-02…SRC-07 |
| Existing object | `…eo_disposition_poc.disposition_decision` (0) | 2026-12-22 | not used: Q-02 |
| Existing object | `…eo_disposition_poc.v_bom`, `v_material_plant` | 2026-12-22 | not used: superseded (BR-13) |
| Existing object | `gops_oi_dev.published_erp_sap.fact_bom` (1,081,773,803 per library; load 2026-11-02 checked), `dim_material_plant` (7,660,295 per library; ETL_LOADDATE 2026-11-03 checked) | 2026-12-22 | SRC-08, SRC-09 |
| Existing object | `sandbox_others.eo_disposition_silver.scope_part` (963), `bom_component` (3,966), `where_used_target` (4,251), `cm_price_match` (31) | 2026-12-22 | not used: naming, superseded BOM view (§2.5); shapes reused |
| Existing object | `sandbox_others.eo_disposition_gold.fact_recommendation` (963), `fact_route_check` (7,704), `fact_worklist`, `fact_scrap_request`, `fact_keep_movement_month`, `agg_bu_agreement` (views), `dim_source_date` (9) | 2026-12-22 | not used: naming (§2.5); column shapes reused |
| Existing object | `gops_dev.eo_bronze.*`, `gops_dev.eo_silver.le`, `supply_demand`, `gops_dev.test_charlene.*` (incl. `part_disposition_decision`, 0 rows), dashboard "E&O Inventory Decision Support", `sandbox_hackaton` Genie spaces | reported by Genie, 2026-12-22 | not used: not governed (library, PRD A.5) |
| Query | own rule check on `published_erp_sap` (D-04, D-05): Rework 16 (EUR 1,877,786), Sell back to CM 30 (EUR 1,371,405), Keep 369 (EUR 15,832,114), Scrap 548 (EUR 24,375,442); BU labelled 610, agree 282, differ 328 | 2026-12-22 | v1 exit criteria; deck and flow numbers |
| Query | worked example 1: 1240-730-01 51 direct components, 1213-418-01 SGD 79,502.74 = 47.3 % of SGD 167,921.01, second 1183-709-01 32.3 %; 1213-418-01 used directly in 44 other items, 9 with demand at 8200 (1265-550-01: 11, 1276-172-01: 4; 1272-083-01 none) | 2026-12-22 | A.4 tests |
| Query | worked example 2: 1300-337-01 47 direct components, 1213-418-01 55.1 %, second 20.9 %; rework list pairs with 1210-288-01, 1223-482-01, 1281-196-01, 1265-550-01, 1316-789-01, all with demand at 8200 (9, 5, 6, 11, 3) | 2026-12-22 | A.4 tests |
| Query | `SHOW TBLPROPERTIES le_202604`: `delta.enableRowTracking = true` | 2026-12-22 | refresh mode (§3) |
| Genie One | "Which existing tables, metric views, dashboards, Genie spaces and certified or governed definitions cover E&O risk inventory, the LE report, disposition, BOM where-used / rework targets, CM price list and scrap history, how are those terms defined here, and which source is authoritative? Cite your sources." -> https://dbc-715176d6-3961.cloud.databricks.com/one/chat/threads/63ffbc3cbbda4991a2150b5ccc9d4efc?o=7474650469892538 | 2026-12-22 | completed; no certified definition exists (Q-05); route counts and thresholds it reported were verified by own queries above; suggestion to treat `eo_disposition_gold` as authoritative not adopted (§2.5) |
