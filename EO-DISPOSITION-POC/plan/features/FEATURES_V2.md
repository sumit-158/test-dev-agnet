# Feature Set v2 — Risk Inventory Disposition Intelligence Platform, PoC (EO-DISPOSITION-POC) — ME review app

| Field | Value |
|---|---|
| Feature set | v2 — PoC: ME review app |
| TSD version | TSD-EO-DISPOSITION-POC v1.0 |
| Source PRD(s) | PRD-001 A.2, A.6, A.8 (Worklist, Part review), A.9 |
| Status | Approved |
| Approved by / date | Sumit/08-12-2026 |
| Depends on sets | v1 merged |
| Context library version | 2026.12.02-1 |

## 1. What this feature set delivers

**Goal:** After this set is merged, MEs open the Databricks App, filter and sort the worklist of 963 parts, open a part, see the analysis behind each of the four routes (prices only for the price group), and save accept, change or reject decisions that are kept as append-only history.

**Builds on (already exists before this set):** T-01 to T-06, T-10 tables and T-07, T-08, T-09, T-12 views in `sandbox_others.eo_disposition_silver` and `eo_disposition_gold`, filled daily by JOB-01 (v1); T-11 `eo_disposition_poc.disposition_decision`.

**Adds:** APP-01 (FastAPI + React); API-01, API-02, API-03, API-04, API-08, API-09, API-11; screens SCR-01 and SCR-02; the app resource in `databricks.yml`.

| In scope | Out of scope (later set or never) |
|---|---|
| Worklist, part review, decision write, roles, price masking (library BR-09) | IC progress screen and API-10 (v3) |
| Source dates on screen | Execution tracking, GPM routing, supplier portal (never in PoC) |
| Desktop layout 1440 x 900 | Tablet and mobile (the PRD names no device) |

## 2. Set exit criteria

| ID | The set is done when… | Checked by |
|---|---|---|
| EX-v2-1 | An ME opens the app, sees 963 parts and the summary (total excess EUR 43,456,747; Rework 16, Sell back 30, Keep 369, Scrap 548; 0 reviewed) | `tests/integration/test_f02_worklist_api.py` and manual step in v2 / F-06 |
| EX-v2-2 | Golden examples 1 and 2 open with the recommendation Rework and the evidence of all four routes | `tests/integration/test_f04_route_api.py` |
| EX-v2-3 | A decision (accept, change, reject) is saved as a new row of T-11 and the worklist status changes; rows are never updated or deleted | `tests/unit/services/test_f05_decision_service.py`, `tests/integration/test_f05_decisions_api.py` |
| EX-v2-4 | A user without the price group sees no contract price in any API response or on screen; a user in no group gets 403 | `tests/unit/services/test_f01_access_service.py`, `test_f04_route_evidence_service.py` |

## 3. Build order

| # | Feature | Title | Module | Depends on / related to | Size | Status | PR |
|---|---|---|---|---|---|---|---|
| 1 | v2/F-01 | App skeleton, config, access and `GET /api/me` | `backend` | v1 merged | M | To do | |
| 2 | v2/F-02 | Worklist and summary APIs | `backend` | v2/F-01 | S | To do | |
| 3 | v2/F-03 | Part header API | `backend` | v2/F-01 | M | To do | |
| 4 | v2/F-04 | Route evidence API | `backend` | v2/F-03 | M | To do | |
| 5 | v2/F-05 | Decision APIs | `backend` | v2/F-03 | M | To do | |
| 6 | v2/F-06 | Worklist screen SCR-01 and app shell | `frontend` | v2/F-02 | M | To do | |
| 7 | v2/F-07 | Part review screen SCR-02 | `frontend` | v2/F-03, v2/F-04, v2/F-05, v2/F-06 | M | To do | |

Feature references are written `v{set}/F-{nn}`. Status: To do → In progress → In review → Human testing → Done (Blocked, Dropped). Only a human sets Done.

**Rules for all features of this set.** Layers: router → service → repository (TSD §11.1). Route codes are exactly `KEEP_FUTURE_DEMAND`, `REWORK`, `SELL_BACK_CM`, `SCRAP` (and `SELL_BACK_VENDOR` for decisions only). Review status values are exactly `OPEN`, `ACCEPTED`, `CHANGED`, `REJECTED`. Part keys in paths: `{plant}` is `8200` or `2900`, `{material}` is the part number as text. Table names in SQL are built from config: `f"{settings.catalog}.{settings.schema_gold}.fact_worklist"` (never a literal). SQL parameters use `:name`. Error bodies are `{"detail": "<text>"}`. Frontend fetches only `/api/...` paths with the typed client in `frontend/src/api.ts`.

---

## 4. Features

### v2/F-01 — App skeleton, config, access and `GET /api/me`

| Field | Value |
|---|---|
| Module / layer | `backend` — config, repositories (`sql_client`), services (`access_service`), routers (`me`) (TSD §4) |
| Type | API |
| Size | M |
| Depends on / related to | v1 merged |
| PRD refs | PRD-001 A.1 (channel), A.6 (role-based access), A.9 (prices) |
| TSD refs | §6.1 API-11, §6.2 EXT-01, EXT-02, §8, §10; D-04, D-06, D-07 |
| Standards applied | BR-09, skill:data_engineering §8 (no secrets in code), TSD §11.1, §11.2 |

#### 1. Context

Everything in the app needs a database connection, the user's identity and a role check. This feature creates them once, and adds the app to the bundle.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-07 | v1 | extends | `EO-DISPOSITION-POC/databricks.yml` (job `eo_disposition_daily_prepare`, variables `catalog`, `warehouse_id`, `alert_email`); this feature adds the app resource | To do |

**Rules carried over from those features:** config keys are those of TSD §10; the catalog and schema names come only from config.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/backend/main.py` | app factory, registers routers, serves `backend/static/` |
| create | `EO-DISPOSITION-POC/backend/config.py` | `Settings` |
| create | `EO-DISPOSITION-POC/backend/models.py` | `MeResponse` and the error model |
| create | `EO-DISPOSITION-POC/backend/repositories/sql_client.py` | `SqlClient` |
| create | `EO-DISPOSITION-POC/backend/services/access_service.py` | identity and roles |
| create | `EO-DISPOSITION-POC/backend/routers/me.py` | API-11 |
| create | `EO-DISPOSITION-POC/app.yaml`, `EO-DISPOSITION-POC/pyproject.toml` | app command and pinned dependencies (TSD §3) |
| modify | `EO-DISPOSITION-POC/databricks.yml` | add app `eo_disposition_app` with the SQL warehouse resource |
| create | `EO-DISPOSITION-POC/tests/conftest.py` | shared fixtures of TSD §12 |
| create | `EO-DISPOSITION-POC/tests/unit/services/test_f01_access_service.py`, `tests/unit/routers/test_f01_me_router.py` | tests |

No other files may be created or changed.

#### 4. Data

None — no table is read or written by this feature.

**Joins (this feature):** none.

#### 5. Interfaces

**API (TSD §6.1):** `GET /api/me` — no request body → `200 {email: str, roles: list[str], can_decide: bool, can_see_prices: bool}`. Roles are the strings `me`, `ic`, `price_viewer`. A user in no group gets `roles: []`, `can_decide: false`, `can_see_prices: false` (the frontend shows the permission state). 503 `{"detail": "Cannot check your access. Try again."}` when the group lookup fails.

**Functions added by this feature:**

```python
class Settings(BaseModel):
    catalog: str; schema_source: str; schema_silver: str; schema_gold: str; warehouse_id: str
    role_group_me: str; role_group_ic: str; role_group_price: str; databricks_host: str
    display_timezone: str = "Asia/Singapore"
def get_settings() -> Settings:
    """Read the environment keys CATALOG, SCHEMA_SOURCE, SCHEMA_SILVER, SCHEMA_GOLD, WAREHOUSE_ID, ROLE_GROUP_ME, ROLE_GROUP_IC, ROLE_GROUP_PRICE, DATABRICKS_HOST. Raises RuntimeError naming the first missing key."""

class SqlClient:
    def query(self, sql: str, params: dict | None = None) -> list[dict]: ...
    def execute(self, sql: str, params: dict | None = None) -> None: ...
def get_sql_client() -> SqlClient: ...  # FastAPI dependency; one databricks-sql-connector connection per call, closed after use

class Identity(BaseModel):
    email: str; roles: list[str]
def get_current_identity(request: Request) -> Identity:
    """Read X-Forwarded-Email and X-Forwarded-Access-Token; call WorkspaceClient(host=..., token=...).current_user.me(); map group display names to roles; cache per email for 300 seconds. Raises HTTPException(401) without the email header; HTTPException(503) when the lookup fails."""
def require_role(*allowed: str):
    """FastAPI dependency factory: returns the Identity when it has one of the allowed roles, otherwise raises HTTPException(403, 'You do not have access to this app. Ask for the <group> group.')."""
```

| Input | Output |
|---|---|
| groups `["eo_disposition_me"]` | roles `["me"]`, `can_decide` true, `can_see_prices` false |
| groups `["eo_disposition_ic"]` | roles `["ic"]`, `can_decide` false |
| groups `["eo_disposition_me","eo_disposition_price_viewers"]` | roles `["me","price_viewer"]`, `can_see_prices` true |
| groups `[]` | roles `[]` |

#### 6. Implementation steps

1. `config.py`: `get_settings()` as above, cached with `functools.lru_cache`.
2. `sql_client.py`: implement `SqlClient` with `databricks.sql.connect(server_hostname=settings.databricks_host, http_path=f"/sql/1.0/warehouses/{settings.warehouse_id}", credentials_provider=<databricks-sdk Config(host=...).authenticate>)`; `query` returns `list[dict]` using `cursor.fetchall()` and column names; named parameters `:name` with `parameters=params`.
3. `access_service.py`: `get_current_identity`, `require_role`, `roles_from_groups(groups: list[str], settings: Settings) -> list[str]`, and `can_decide(roles)`, `can_see_prices(roles)` helpers; `group display names` come from `me.groups[*].display`.
4. `routers/me.py`: `GET /api/me` returns `MeResponse`; it uses `get_current_identity` only (any signed-in user).
5. `main.py`: create the FastAPI app, include the router, mount `StaticFiles(directory="backend/static", html=True)` at `/` when the folder exists.
6. `databricks.yml`: add `resources.apps.eo_disposition_app` (`source_code_path: .`, `config.command: ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]`, env keys of TSD §10 from variables, resource `sql_warehouse` with `CAN_USE`). `pyproject.toml` lists exactly the §3 backend pins.
7. `tests/conftest.py`: the fixtures of TSD §12 (`fake_sql_client`, `user_me`, `user_ic`, `user_none`, `user_price`, `client`, `part_1240_730_01`, `part_1300_337_01`). `client` overrides `get_sql_client` and `get_current_identity`.

Constants: identity cache time 300 seconds.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No email header | request without `X-Forwarded-Email` | 401 `{"detail": "Sign in to use this app."}` |
| Group lookup fails | SDK raises | 503 `{"detail": "Cannot check your access. Try again."}`; no roles are cached |
| Missing config key | `WAREHOUSE_ID` unset | `RuntimeError("Missing config key WAREHOUSE_ID")` at start |
| User in no group on a protected route | `user_none` | 403 `{"detail": "You do not have access to this app. Ask for the eo_disposition_me group."}` |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/services/test_f01_access_service.py`, `tests/unit/routers/test_f01_me_router.py` · fixtures: `user_me`, `user_ic`, `user_none`, `user_price`, `client`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F01-1 | Given group lists, when `roles_from_groups` runs (proves BR-09 role) | `test_f01_ac1_roles_from_groups` | `["eo_disposition_me","eo_disposition_price_viewers"]` | `["me","price_viewer"]` |
| AC-F01-2 | Given `user_ic`, when `GET /api/me` | `test_f01_ac2_me_ic` | `user_ic` | `200 {"email":"ic.test@example.invalid","roles":["ic"],"can_decide":false,"can_see_prices":false}` |
| AC-F01-3 | Given `user_none`, when a route protected by `require_role("me","ic")` is called | `test_f01_ac3_forbidden` | `user_none` | `403` with the detail text of §7 |
| AC-F01-4 | Given the identity lookup raises, when `GET /api/me` | `test_f01_ac4_lookup_fails` | fake raising `RuntimeError` | `503` and `{"detail":"Cannot check your access. Try again."}` |

Integration / evaluation checks (human, dev): `databricks bundle deploy -t dev`, open the app URL as a member of `eo_disposition_me`; `GET /api/me` shows `"roles":["me"]`.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** any data route; creating the groups or service principals (platform team, D-04); caching anything except identities.

**How a human tests it:** 1) Deploy the bundle to dev. 2) Open the app as an ME and as a user without a group. 3) Call `/api/me` in the browser address bar.

---

### v2/F-02 — Worklist and summary APIs

| Field | Value |
|---|---|
| Module / layer | `backend` — routers `worklist`, services `worklist_service`, repositories `worklist_repository` |
| Type | API |
| Size | S |
| Depends on / related to | v2/F-01 (depends on) |
| PRD refs | PRD-001 A.2 (FR-002, FR-009), A.8 Worklist |
| TSD refs | §5.2 T-09, §6.1 API-01, API-02 |
| Standards applied | BR-12, skill:data_engineering `references/delivery-specs.md` §2 (explicit column list, gold view only), TSD §11.1 |

#### 1. Context

The worklist is the start page. API-02 feeds the summary cards and chart, API-01 the table with filters, search and sorting done on the server.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-01 | v2 | depends on | `get_settings()`, `SqlClient.query(sql, params)`, `get_sql_client`, `require_role("me","ic")`, fixtures `client`, `fake_sql_client` | To do |
| v1/F-01 | v1 | depends on | view `eo_disposition_gold.fact_worklist` (columns in v1/F-01 §6) | To do |

**Rules carried over from those features:** review status values `OPEN`, `ACCEPTED`, `CHANGED`, `REJECTED`; route codes as in the set rules.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/backend/routers/worklist.py` | API-01, API-02 |
| create | `EO-DISPOSITION-POC/backend/services/worklist_service.py` | validation and shaping |
| create | `EO-DISPOSITION-POC/backend/repositories/worklist_repository.py` | SQL on T-09 |
| modify | `EO-DISPOSITION-POC/backend/models.py` | add `WorklistItem`, `WorklistPage`, `RouteSummary`, `WorklistSummary` |
| modify | `EO-DISPOSITION-POC/backend/main.py` | register the router |
| create | `EO-DISPOSITION-POC/tests/unit/services/test_f02_worklist_service.py`, `tests/integration/test_f02_worklist_api.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-09 `fact_worklist` | `plant`, `material`, `material_desc`, `stock_qty`, `excess_value_eur`, `recommended_route`, `rule_id`, `rework_possible`, `sell_back_possible`, `keep_possible`, `scrap_possible`, `bu_disposition`, `bu_route`, `bu_agrees`, `review_status`, `recommendation_changed_since_review` | — | — |

**Joins (this feature):** none (T-09 is already joined).

#### 5. Interfaces

**API-01** `GET /api/worklist` — query `plant: "8200"|"2900"` (optional), `route` (optional, one of the four codes), `status` (optional, one of the four review statuses), `q` (optional, 1 to 40 characters), `sort` (`material`|`stock_qty`|`excess_value_eur`, default `excess_value_eur`), `dir` (`asc`|`desc`, default `desc`), `page` (default 1, minimum 1), `page_size` (default 50, 1 to 200) → `200 {total: int, page: int, page_size: int, items: [WorklistItem]}`; `WorklistItem` = the 16 columns above. Error `422 {"detail": "Unknown route 'X'"}` (same pattern for plant, status, sort, dir, page_size, and `"Search text is too long"`).

**API-02** `GET /api/worklist/summary` — query `plant` (optional) → `200 {total_parts: int, total_excess_eur: float, reviewed_parts: int, routes: [{route: str, parts: int, excess_value_eur: float}]}`; `routes` always has the four routes in the order `REWORK`, `SELL_BACK_CM`, `KEEP_FUTURE_DEMAND`, `SCRAP`, with 0 for an empty route. `reviewed_parts` counts parts whose `review_status <> 'OPEN'`. The summary ignores `route`, `status` and `q`.

**Functions added by this feature:**

```python
def validate_worklist_query(plant: str | None, route: str | None, status: str | None, q: str | None, sort: str, dir: str, page: int, page_size: int) -> None:
    """Raises ValueError with the message of the error table when a value is not allowed."""
def fetch_worklist(client: SqlClient, settings: Settings, filters: dict, sort: str, dir: str, page: int, page_size: int) -> tuple[int, list[dict]]: ...
def fetch_summary(client: SqlClient, settings: Settings, plant: str | None) -> list[dict]: ...
```

| Input | Output |
|---|---|
| `route=REWORK` | only parts with `recommended_route = 'REWORK'` |
| `q=1240-7` | parts whose `material` or `material_desc` contains `1240-7` (case-insensitive) |

#### 6. Implementation steps

1. Repository `fetch_worklist` builds the statement from a fixed whitelist (never string-concatenating user text): `sort` and `dir` map through dictionaries to the column names and `ASC`/`DESC`.

```sql
SELECT plant, material, material_desc, stock_qty, excess_value_eur, recommended_route, rule_id,
  rework_possible, sell_back_possible, keep_possible, scrap_possible, bu_disposition, bu_route, bu_agrees,
  review_status, recommendation_changed_since_review
FROM {gold}.fact_worklist
WHERE (:plant IS NULL OR plant = :plant)
  AND (:route IS NULL OR recommended_route = :route)
  AND (:status IS NULL OR review_status = :status)
  AND (:q IS NULL OR lower(material) LIKE concat('%', lower(:q), '%') OR lower(material_desc) LIKE concat('%', lower(:q), '%'))
ORDER BY {sort_column} {direction}, material ASC
LIMIT :limit OFFSET :offset
```
   and a second statement `SELECT COUNT(*) AS n FROM ... WHERE <same filters>` for `total`.
2. `fetch_summary`:

```sql
SELECT recommended_route AS route, COUNT(*) AS parts, CAST(SUM(excess_value_eur) AS DOUBLE) AS excess_value_eur,
  SUM(CASE WHEN review_status <> 'OPEN' THEN 1 ELSE 0 END) AS reviewed
FROM {gold}.fact_worklist WHERE (:plant IS NULL OR plant = :plant) GROUP BY recommended_route
```
3. Service: validate, call the repository, fill missing routes with zero, sum the totals, return the models.
4. Router: both routes use `Depends(require_role("me","ic"))` and `Depends(get_sql_client)`; `ValueError` is turned into `HTTPException(422)`.

Constants: `ALLOWED_PLANTS = ("8200","2900")`, `ROUTES = ("REWORK","SELL_BACK_CM","KEEP_FUTURE_DEMAND","SCRAP")`, `STATUSES = ("OPEN","ACCEPTED","CHANGED","REJECTED")`, `SORT_COLUMNS = {"material": "material", "stock_qty": "stock_qty", "excess_value_eur": "excess_value_eur"}`, in `backend/services/worklist_service.py`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Unknown route | `route=X` | 422 `{"detail": "Unknown route 'X'"}` |
| Empty result | `q=zzzz` | `200 {total: 0, items: []}` |
| Page past the end | `page=999` | `200` with `items: []` and the real `total` |
| No group | `user_none` | 403 |
| Route filtered summary | `route=REWORK` on API-02 | the parameter is not accepted by API-02 and is ignored |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/services/test_f02_worklist_service.py` · fixtures: `fake_sql_client`, `client`, `user_me`, `user_none`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F02-1 | Given a bad route, when `validate_worklist_query` runs | `test_f02_ac1_bad_route` | `route="X"` | `ValueError("Unknown route 'X'")` → API returns 422 |
| AC-F02-2 | Given the fake returns 4 summary rows (REWORK 16 / 1877786.0, SELL_BACK_CM 30 / 1371405.0, KEEP_FUTURE_DEMAND 369 / 15832114.0, SCRAP 548 / 24375442.0, reviewed 0) | `test_f02_ac2_summary` | the 4 rows | `total_parts=963`, `routes` in the order of §5, `reviewed_parts=0` |
| AC-F02-3 | Given a missing route in the data, when summary runs | `test_f02_ac3_missing_route_zero` | rows without SCRAP | `routes[3] == {"route":"SCRAP","parts":0,"excess_value_eur":0.0}` |
| AC-F02-4 | Given `user_none`, when `GET /api/worklist` | `test_f02_ac4_forbidden` | `user_none` | 403 |

Integration / evaluation checks (human, dev): `pytest -m integration tests/integration/test_f02_worklist_api.py` runs `GET /api/worklist/summary` against dev; expected `total_parts=963` and `routes` as in EX-v2-1; `GET /api/worklist?route=REWORK&sort=material&dir=asc&page_size=5` returns 5 items, `total=16`.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** KPU, supplier or value-range filters (not in PRD A.2); export; caching.

**How a human tests it:** 1) Open `/api/worklist/summary` in the browser. 2) Open `/api/worklist?route=REWORK`. 3) Open `/api/worklist?route=X` and read the 422.

---

### v2/F-03 — Part header API

| Field | Value |
|---|---|
| Module / layer | `backend` — routers `parts`, services `part_service`, repositories `part_repository` |
| Type | API |
| Size | M |
| Depends on / related to | v2/F-01 (depends on) |
| PRD refs | PRD-001 A.3 (reasons), A.6 (source dates, 5 seconds), A.8 Part review (key facts, route outcomes) |
| TSD refs | §5.2 T-01, T-05, T-06, T-09, T-10, §6.1 API-03; D-06, D-09 |
| Standards applied | BR-09, BR-15, skill:data_engineering `references/delivery-specs.md` §2, §4 |

#### 1. Context

Opening a part must show the facts, the recommendation with its reason, the four route outcomes with money, and the source dates in one call.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-01 | v2 | depends on | `require_role`, `Identity`, `can_see_prices(roles) -> bool`, `get_sql_client`, `get_settings()` | To do |
| v2/F-02 | v2 | related | `backend/routers/worklist.py` pattern; constants `ROUTES`, `STATUSES` in `backend/services/worklist_service.py` | To do |
| v1/F-05 | v1 | depends on | T-05 `fact_recommendation`, T-06 `fact_route_check`, T-10 `dim_source_date` (columns in v1/F-01 §6) | To do |

**Rules carried over from those features:** `reason` and check `detail` never contain a price (v1/F-05); sell-back price fields are confidential and are returned only to `price_viewer` (D-06).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/backend/routers/parts.py` | API-03 (API-04 is added by v2/F-04) |
| create | `EO-DISPOSITION-POC/backend/services/part_service.py` | assembles the response |
| create | `EO-DISPOSITION-POC/backend/repositories/part_repository.py` | SQL on T-01, T-05, T-06, T-09, T-10 |
| modify | `EO-DISPOSITION-POC/backend/models.py` | add `PartFacts`, `PartRecommendation`, `RouteOutcome`, `Check`, `SourceDate`, `PartResponse` |
| modify | `EO-DISPOSITION-POC/backend/main.py` | register the router |
| create | `EO-DISPOSITION-POC/tests/unit/services/test_f03_part_service.py`, `tests/integration/test_f03_part_api.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-01 `scope_part` | `plant`, `material`, `material_desc`, `stock_qty`, `excess_value_eur`, `standard_price_local`, `currency`, `standard_price_eur`, `procurement_type`, `demand_18m_plant`, `demand_18m_global`, `last_consumption_month`, `x_plant_material_status`, `is_eol`, `kpu_description`, `vendor_desc`, `lead_time_days`, `has_sd_row`, `has_material_plant_row`, `bu_disposition`, `bu_route` | — | — |
| T-05 `fact_recommendation` | `recommended_route`, `rule_id`, `reason`, `rework_possible`, `sell_back_possible`, `keep_possible`, `scrap_possible`, `rework_value_kept_eur`, `sell_back_recovery`, `keep_value_eur`, `scrap_writeoff_eur`, `months_of_cover`, `bu_agrees`, `target_count` | — | — |
| T-06 `fact_route_check` | `route`, `check_no`, `check_name`, `result`, `detail` | — | — |
| T-09 `fact_worklist` | `review_status`, `recommendation_changed_since_review` | — | — |
| T-10 `dim_source_date` | `source_name`, `source_date`, `date_note` | — | — |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| T-01 s | T-05 r | INNER | `r.plant = s.plant AND r.material = s.material` | `s.plant = :plant AND s.material = :material` | one row or none |
| T-05 r | T-09 w | INNER | `w.plant = r.plant AND w.material = r.material` | same filter | one row |

T-06 and T-10 are read in separate statements (no join).

#### 5. Interfaces

**API-03** `GET /api/parts/{plant}/{material}` → `200 {facts: PartFacts, recommendation: PartRecommendation, routes: [RouteOutcome x4], source_dates: [SourceDate]}`; `404 {"detail": "Part not in the review scope"}` when T-01 has no row; `422` when plant is not `8200` or `2900`.
- `PartFacts`: the T-01 columns of §4 (dates as `YYYY-MM`, i.e. `last_consumption_month` as text `2025-03`), plus `months_of_cover`.
- `PartRecommendation`: `recommended_route`, `rule_id`, `reason`, `bu_disposition`, `bu_route`, `bu_agrees`, `review_status`, `recommendation_changed_since_review`.
- `RouteOutcome` (4 items, order `REWORK`, `SELL_BACK_CM`, `KEEP_FUTURE_DEMAND`, `SCRAP`): `{route, possible: bool, is_recommended: bool, outcome: dict, checks: [Check]}`; `Check` = `{check_no, check_name, result, detail}`. `outcome` by route: REWORK `{value_kept_eur: float|null, note: "Rework cost needs a supplier quote", target_count: int}`; SELL_BACK_CM `{on_list: bool, estimated_recovery: float|null, price_hidden: bool, note: "Price-list currency is not stated"}`; KEEP_FUTURE_DEMAND `{value_held_eur: float, months_of_cover: float|null}`; SCRAP `{writeoff_eur: float}`.
- `SourceDate`: `{source_name, source_date: "YYYY-MM-DD", date_note}`.
- Price masking: `estimated_recovery` is `null` and `price_hidden` is `true` unless `can_see_prices(identity.roles)`; when the part is not on the list `price_hidden` is `false`.

**Functions added by this feature:**

```python
def get_part(client: SqlClient, settings: Settings, identity: Identity, plant: str, material: str) -> PartResponse:
    """Build the API-03 response. Raises LookupError('Part not in the review scope') when T-01 has no row; ValueError('Unknown plant ...') for a bad plant."""
```

#### 6. Implementation steps

1. Repository functions (explicit columns, `{silver}` and `{gold}` from config): `fetch_part_row(plant, material)` joining T-01, T-05, T-09 (the join of §4); `fetch_checks(plant, material)` = `SELECT route, check_no, check_name, result, detail FROM {gold}.fact_route_check WHERE plant = :plant AND material = :material ORDER BY route, check_no`; `fetch_source_dates()` = `SELECT source_name, source_date, date_note FROM {gold}.dim_source_date ORDER BY source_name`.
2. Service: group checks by route; build the four `RouteOutcome` items in the fixed order; set `is_recommended` for the route equal to `recommended_route`; mask the price; format dates.
3. Router: `GET /api/parts/{plant}/{material}`, `Depends(require_role("me","ic"))`; `LookupError` → 404, `ValueError` → 422.

Constants: route order `("REWORK","SELL_BACK_CM","KEEP_FUTURE_DEMAND","SCRAP")` (imported from `worklist_service.ROUTES`).

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Unknown part | `/api/parts/8200/NOPE` | 404 `{"detail": "Part not in the review scope"}` |
| Bad plant | `/api/parts/1000/1240-730-01` | 422 `{"detail": "Unknown plant '1000'"}` |
| No price right | `user_me` | `estimated_recovery: null`, `price_hidden: true` when the part is on the list |
| Missing data | part without supply-and-demand row | `last_consumption_month: null`, `has_sd_row: false` returned as is |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/services/test_f03_part_service.py` · fixtures: `fake_sql_client`, `part_1240_730_01`, `user_me`, `user_price`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F03-1 | Given the rows of golden example 1, when `get_part` runs | `test_f03_ac1_example_1` | `part_1240_730_01` | `recommendation.recommended_route="REWORK"`, `reason` starts `Rework: component 1213-418-01 is 47%`, 4 routes in the fixed order, route REWORK `is_recommended=true`, `outcome.target_count=9` |
| AC-F03-2 | Given a part on the CM list and `user_me`, when `get_part` runs (proves BR-09) | `test_f03_ac2_price_hidden` | sell-back row with `sell_back_recovery=373144.02` | `outcome.estimated_recovery=null`, `price_hidden=true`; with `user_price`: `373144.02`, `price_hidden=false` |
| AC-F03-3 | Given no T-01 row | `test_f03_ac3_not_found` | empty rows | `LookupError('Part not in the review scope')` → 404 |
| AC-F03-4 | Given the 9 source-date rows | `test_f03_ac4_source_dates` | rows incl. `("Supply and demand","2026-05-01")` | `source_dates` has 9 items, sorted by `source_name`, dates as `YYYY-MM-DD` |

Integration / evaluation checks (human, dev): `pytest -m integration tests/integration/test_f03_part_api.py` calls `/api/parts/8200/1240-730-01` 5 times; expected 200, `recommended_route` `REWORK`, each call under 5 seconds.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** the evidence tables behind each route (v2/F-04); decisions (v2/F-05); any write.

**How a human tests it:** 1) Open `/api/parts/8200/1240-730-01` as an ME. 2) Check `routes[1].outcome` on a part on the CM list (`1193-264-01`): price hidden. 3) Open `/api/parts/8200/NOPE`.

---

### v2/F-04 — Route evidence API

| Field | Value |
|---|---|
| Module / layer | `backend` — routers `parts`, services `route_evidence_service`, repositories `route_evidence_repository` |
| Type | API |
| Size | M |
| Depends on / related to | v2/F-03 (extends) |
| PRD refs | PRD-001 A.8 Part review (one view per route) |
| TSD refs | §5.2 T-02, T-03, T-04, T-06, T-07, T-08, T-10, §6.1 API-04; D-06, D-20, D-22 |
| Standards applied | BR-09, BR-13 (T-02, T-03 are the BOM answers; the app never reads `v_bom`), BR-15, skill:data_engineering `references/delivery-specs.md` §4 |

#### 1. Context

Each route has its own evidence behind the checks: BOM components and where-used targets for Rework, price-list rows for Sell back, monthly goods issues for Keep, earlier scrap requests for Scrap.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-03 | v2 | extends | `backend/routers/parts.py` (router object `router`), `Check` model, `RouteOutcome` model, `backend/repositories/part_repository.py::fetch_checks(plant, material)` | To do |
| v2/F-01 | v2 | depends on | `can_see_prices(roles)`, `Identity` | To do |
| v1/F-03, v1/F-04 | v1 | depends on | T-02 `bom_component`, T-03 `where_used_target`, T-04 `cm_price_match` (columns in v1/F-01 §6) | To do |
| v1/F-01 | v1 | depends on | views T-07 `fact_keep_movement_month`, T-08 `fact_scrap_request` | To do |

**Rules carried over from those features:** route codes in the path are `rework`, `sell_back`, `keep`, `scrap`; prices only for `price_viewer`; the part must exist in T-01 (404 otherwise).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EO-DISPOSITION-POC/backend/routers/parts.py` | add API-04 |
| create | `EO-DISPOSITION-POC/backend/services/route_evidence_service.py` | evidence per route, masking |
| create | `EO-DISPOSITION-POC/backend/repositories/route_evidence_repository.py` | SQL |
| modify | `EO-DISPOSITION-POC/backend/models.py` | add `ReworkData`, `SellBackData`, `KeepData`, `ScrapData`, `RouteEvidence` |
| create | `EO-DISPOSITION-POC/tests/unit/services/test_f04_route_evidence_service.py`, `tests/integration/test_f04_route_api.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-02 | `component_id`, `component_qty`, `component_price_local`, `component_value_local`, `price_share`, `share_rank`, `is_significant` | — | — |
| T-03 | `target_id`, `target_desc`, `target_demand_18m`, `has_demand`, `covered_units`, `covers_stock_all`, `target_share`, `reviewed_before`, `target_rank` | — | — |
| T-04 | `cm_row_no`, `cm_name`, `unit_price`, `lead_time_days` | — | — |
| T-07 | `movement_month`, `plant_scope`, `issued_qty`, `movement_count` | — | — |
| T-08 | `request_id`, `request_plant`, `created_date`, `posting_date`, `quantity`, `status`, `request_total_eur` | — | — |
| T-01 | `currency`, `standard_price_local`, `stock_qty`, `last_consumption_month`, `demand_18m_plant`, `demand_18m_global`, `consumption_12m` | — | — |
| T-05 | `scrap_writeoff_eur`, `months_of_cover`, `sell_back_recovery` | — | — |
| T-10 | `source_date` where `source_name = 'Goods movements (MB51)'` | — | — |

**Joins (this feature):** none; each route reads its tables by `plant` and `material` (T-04 by `material` only).

#### 5. Interfaces

**API-04** `GET /api/parts/{plant}/{material}/routes/{route}` — `route` is `rework`, `sell_back`, `keep` or `scrap`; query `show_all: bool = false` (rework components), `demand_only: bool = true` (rework targets), `months: int = 12` (keep; only 12 or 24). → `200 {route, checks: [Check], data: <by route>}`; `404 {"detail": "Part not in the review scope"}`; `422 {"detail": "Unknown route 'x'"}` or `{"detail": "months must be 12 or 24"}`.
- `rework` data: `{part_price_local, currency, components_total, components: [{component_id, component_qty, component_price_local, component_value_local, price_share, is_significant}], targets_total, targets: [{target_id, target_desc, target_demand_18m, has_demand, covers_stock_all, covered_units, target_share, reviewed_before}]}`; components ordered by `price_share DESC NULLS LAST, component_id`, only the first 10 unless `show_all`; targets ordered by `target_rank NULLS LAST, target_id`, only `has_demand` rows when `demand_only`.
- `sell_back` data: `{on_list, price_hidden, currency_note: "Price-list currency is not stated", estimated_recovery, rows: [{cm_name, lead_time_days, unit_price}]}`; `rows` with `cm_name`, `lead_time_days` always; `unit_price`, `estimated_recovery` null when the user is not a `price_viewer` (then `price_hidden = true` if `on_list`). When not on the list: `{on_list: false, price_hidden: false, rows: [], estimated_recovery: null, message: "Not on the CM price list"}`.
- `keep` data: `{months, has_movements, months_list: [{month: "YYYY-MM", this_plant, other_plants}], totals: {this_plant, other_plants}, last_consumption_month, demand_18m_plant, demand_18m_global, consumption_12m, months_of_cover, movements_note}`; `months_list` has exactly `months` entries ending with the month of the MB51 date (T-10), zeros for months without issues; `has_movements` false gives `movements_note: "No goods movements loaded for this part"` and an empty list.
- `scrap` data: `{writeoff_eur, request_count, requests: [{request_id, request_plant, created_date, posting_date, quantity, status, request_total_eur}], total_note: "Request total (EUR) covers the whole request"}` ordered by `created_date DESC`.

**Functions added by this feature:**

```python
def get_route_evidence(client: SqlClient, settings: Settings, identity: Identity, plant: str, material: str, route: str, show_all: bool, demand_only: bool, months: int) -> RouteEvidence:
    """Return checks and data of one route. Raises LookupError for a part outside T-01; ValueError for a bad route or months."""
def month_range(end_month: date, months: int) -> list[date]:
    """The `months` first days of month ending with end_month, oldest first."""
```

| Input | Output |
|---|---|
| `month_range(date(2026,5,1), 3)` | `[date(2026,3,1), date(2026,4,1), date(2026,5,1)]` |

#### 6. Implementation steps

1. Repository SQL, all with `WHERE plant = :plant AND material = :material` (T-04: `WHERE material = :material ORDER BY cm_row_no`), explicit columns as in §4. Examples: components `SELECT component_id, component_qty, component_price_local, component_value_local, price_share, is_significant FROM {silver}.bom_component WHERE plant = :plant AND material = :material ORDER BY price_share DESC NULLS LAST, component_id`; targets `SELECT ... FROM {silver}.where_used_target WHERE plant = :plant AND material = :material AND (:demand_only = false OR has_demand) ORDER BY target_rank ASC NULLS LAST, target_id`; keep `SELECT movement_month, plant_scope, issued_qty FROM {gold}.fact_keep_movement_month WHERE plant = :plant AND material = :material AND movement_month >= :from_month AND movement_month <= :to_month`; scrap `SELECT request_id, request_plant, created_date, posting_date, quantity, status, request_total_eur FROM {gold}.fact_scrap_request WHERE material = :material ORDER BY created_date DESC`.
2. Service: check the part exists (T-01 row), fetch checks of the route with `fetch_checks` (from v2/F-03) and filter by the route code (`rework` → `REWORK`, `sell_back` → `SELL_BACK_CM`, `keep` → `KEEP_FUTURE_DEMAND`, `scrap` → `SCRAP`), build the data, mask prices, count rows for `components_total` and `targets_total`.
3. Router: `GET /api/parts/{plant}/{material}/routes/{route}` with `Depends(require_role("me","ic"))`.

Constants: `COMPONENTS_TOP = 10`; `ALLOWED_MONTHS = (12, 24)`; route map as in step 2.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Part without BOM | `rework` for a part with no components | `components: []`, `components_total: 0`, checks show the failure of check 1 or 2 |
| Rework target list empty | `demand_only=true` and no target with demand | `targets: []`, `targets_total` = all targets |
| No MB51 rows | any part except the 8 | `has_movements: false`, `months_list: []`, note text of §5 |
| Bad months | `months=6` | 422 `{"detail": "months must be 12 or 24"}` |
| No price right | `user_me` on `sell_back` | `unit_price` null in every row, `estimated_recovery` null |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/services/test_f04_route_evidence_service.py` · fixtures: `fake_sql_client`, `part_1240_730_01`, `part_1300_337_01`, `user_me`, `user_price`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F04-1 | Given 51 component rows of example 1 and `show_all=false` | `test_f04_ac1_components_top10` | `part_1240_730_01` | `components` has 10 entries, first `1213-418-01` with `price_share=0.473` and `is_significant=true`, `components_total=51` |
| AC-F04-2 | Given 9 targets with demand and 1 without, `demand_only=true` then `false` | `test_f04_ac2_targets_filter` | targets incl. `1265-550-01` (11.0, covers all) and `1272-083-01` (0.0) | true: 9 entries without `1272-083-01`; false: 10 entries incl. it with `has_demand=false` |
| AC-F04-3 | Given a CM row with `unit_price=23321.5011`, when `user_me` then `user_price` calls `sell_back` (proves BR-09) | `test_f04_ac3_price_masking` | stock 16 | me: `unit_price=null`, `estimated_recovery=null`, `price_hidden=true`; price: `unit_price=23321.5011`, `estimated_recovery=373144.02` |
| AC-F04-4 | Given `months=12` and issue rows in 2025-11 (this plant 5, other plants 2), MB51 date 2026-05-25 | `test_f04_ac4_keep_months` | rows | 12 entries from `2025-06` to `2026-05`; `2025-11` has `this_plant=5`, `other_plants=2`; totals equal the sums |
| AC-F04-5 | Given `months=6` | `test_f04_ac5_bad_months` | — | `ValueError('months must be 12 or 24')` → 422 |

Integration / evaluation checks (human, dev): `pytest -m integration tests/integration/test_f04_route_api.py`: `/api/parts/8200/1300-337-01/routes/rework` returns 5 targets with `reviewed_before=true`; `/api/parts/8200/1240-730-01/routes/scrap` returns `writeoff_eur` equal to the part's excess value.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** an API for BOM levels below 1; filtering scrap requests by plant; any calculation of the rework cost.

**How a human tests it:** 1) Open `/api/parts/8200/1240-730-01/routes/rework?show_all=true`. 2) Open `/api/parts/8200/1193-264-01/routes/sell_back` as an ME and as a price viewer. 3) Open `/api/parts/8200/1240-730-01/routes/keep?months=24`.

---

### v2/F-05 — Decision APIs

| Field | Value |
|---|---|
| Module / layer | `backend` — routers `decisions`, services `decision_service`, repositories `decision_repository` |
| Type | API |
| Size | M |
| Depends on / related to | v2/F-03 (depends on) |
| PRD refs | PRD-001 A.1 (ME accepts, changes or rejects with a comment; recommendation and decision stored separately), A.2 (FR-006, FR-008), A.6 (audit) |
| TSD refs | §5.2 T-11, §6.1 API-08, API-09; D-13, D-14, D-23 |
| Standards applied | BR-12 (recommendation, decision and outcome kept apart), skill:data_engineering §7 (no deletion; append-only), TSD §11.2 errors |

#### 1. Context

The ME's decision is appended to T-11 as a new row. The recommendation and its reason are copied into the row at write time so that history stays true when a later run changes the recommendation.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-01 | v2 | depends on | `require_role("me")`, `Identity.email`, `SqlClient.execute`, `SqlClient.query` | To do |
| v2/F-03 | v2 | depends on | `part_repository` function `fetch_part_row(plant, material)` returning `recommended_route`, `reason`; router file `backend/routers/parts.py` pattern | To do |
| v1/F-03 | v1 | depends on | T-03 `where_used_target` columns `plant`, `material`, `target_id`, `has_demand` | To do |

**Rules carried over from those features:** T-11 columns exactly `decision_id, plant, material, recommended_disposition, recommendation_reason, me_decision, final_disposition, selected_candidate_pn, decision_comments, decided_by, decided_at`; route codes of the set rules plus `SELL_BACK_VENDOR`; no UPDATE or DELETE statement exists in the code base.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/backend/routers/decisions.py` | API-08, API-09 |
| create | `EO-DISPOSITION-POC/backend/services/decision_service.py` | validation and write |
| create | `EO-DISPOSITION-POC/backend/repositories/decision_repository.py` | INSERT and SELECT on T-11, target check on T-03 |
| modify | `EO-DISPOSITION-POC/backend/models.py` | add `DecisionIn`, `DecisionOut`, `DecisionCreated` |
| modify | `EO-DISPOSITION-POC/backend/main.py` | register the router |
| create | `EO-DISPOSITION-POC/tests/unit/services/test_f05_decision_service.py`, `tests/integration/test_f05_decisions_api.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-11 `disposition_decision` | all 11 columns (history) | all 11 columns | append one row per call (`INSERT INTO`), never UPDATE |
| T-05 `fact_recommendation` | `recommended_route`, `reason` | — | — |
| T-03 `where_used_target` | `target_id`, `has_demand` | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

**API-09** `POST /api/parts/{plant}/{material}/decisions` — body `{me_decision: "ACCEPTED"|"MODIFIED"|"REJECTED", final_disposition: str|null, selected_candidate_pn: str|null, decision_comments: str|null}` → `201 {decision: DecisionOut, review_status: "ACCEPTED"|"CHANGED"|"REJECTED"}`. Errors: `403` for roles other than `me`; `404 {"detail": "Part not in the review scope"}`; `422` with the detail of §7.
**API-08** `GET /api/parts/{plant}/{material}/decisions` → `200 {items: [DecisionOut]}` newest first (by `decided_at DESC, decision_id DESC`); `DecisionOut` has the 11 columns with `decided_at` as ISO-8601 UTC text.

**Functions added by this feature:**

```python
ROUTE_CODES = ("KEEP_FUTURE_DEMAND", "REWORK", "SELL_BACK_CM", "SELL_BACK_VENDOR", "SCRAP")
def create_decision(client: SqlClient, settings: Settings, identity: Identity, plant: str, material: str, body: DecisionIn) -> DecisionCreated:
    """Validate, copy the current recommendation, append one T-11 row, return it. Raises LookupError('Part not in the review scope'), ValueError(<detail>)."""
def list_decisions(client: SqlClient, settings: Settings, plant: str, material: str) -> list[DecisionOut]: ...
def status_for(me_decision: str) -> str:
    """ACCEPTED -> ACCEPTED, MODIFIED -> CHANGED, REJECTED -> REJECTED."""
```

| Input | Output |
|---|---|
| `{"me_decision":"ACCEPTED"}` on a part recommended `REWORK` | row with `final_disposition="REWORK"`, `recommended_disposition="REWORK"`, status `ACCEPTED` |
| `{"me_decision":"MODIFIED","final_disposition":"SCRAP","decision_comments":"Supplier quote too high"}` on `REWORK` | row `final_disposition="SCRAP"`, status `CHANGED` |
| `{"me_decision":"REJECTED","decision_comments":"Need GPM view on demand"}` | row `final_disposition=NULL`, status `REJECTED` |

#### 6. Implementation steps

1. Service `create_decision`: (a) load the recommendation row (`recommended_route`, `reason`) with a statement on T-05; none → `LookupError`. (b) Validate by `me_decision`:
   - `ACCEPTED`: `final_disposition` must be null or equal to the recommended route (otherwise `ValueError("Accepting keeps the recommended route; use change to pick another")`); set `final_disposition = recommended_route`.
   - `MODIFIED`: `final_disposition` in `ROUTE_CODES` and different from the recommended route, else `ValueError("Pick a route that differs from the recommendation")`; comment required.
   - `REJECTED`: `final_disposition` must be null, else `ValueError("A rejection has no route")`; comment required.
   - comment: stripped; when required and empty `ValueError("A comment is required")`; longer than 1,000 characters `ValueError("Comment is too long (maximum 1000 characters)")`.
   - `selected_candidate_pn`: allowed only when the final route is `REWORK`, else `ValueError("A rework target can only be picked for the Rework route")`; when given it must exist in T-03 for the part with `has_demand = true`, else `ValueError("Not a rework target with demand")`.
   (c) `decision_id = str(uuid.uuid4())`; INSERT:

```sql
INSERT INTO {poc}.disposition_decision
  (decision_id, plant, material, recommended_disposition, recommendation_reason, me_decision,
   final_disposition, selected_candidate_pn, decision_comments, decided_by, decided_at)
VALUES (:decision_id, :plant, :material, :recommended, :reason, :me_decision,
        :final, :candidate, :comment, :decided_by, current_timestamp())
```
   `decided_by = identity.email`. (d) Read the row back with `SELECT ... WHERE decision_id = :decision_id` and return it.
2. `list_decisions`: `SELECT <11 columns> FROM {poc}.disposition_decision WHERE plant = :plant AND material = :material ORDER BY decided_at DESC, decision_id DESC`.
3. Router: POST with `Depends(require_role("me"))`, GET with `Depends(require_role("me","ic"))`; `LookupError` → 404, `ValueError` → 422.

Constants: `MAX_COMMENT = 1000`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| IC user posts | `user_ic` | 403, nothing written |
| Modified without comment | `MODIFIED`, comment empty | 422 `{"detail": "A comment is required"}`, nothing written |
| Modified to the same route | `final_disposition = recommended` | 422 `{"detail": "Pick a route that differs from the recommendation"}` |
| Candidate not a target | `selected_candidate_pn="1272-083-01"` | 422 `{"detail": "Not a rework target with demand"}` |
| Unknown part | `/api/parts/8200/NOPE/decisions` | 404 |
| Two decisions in a row | accept then change | two rows; API-08 lists the newest first; the worklist status shows the newest |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/services/test_f05_decision_service.py` · fixtures: `fake_sql_client`, `client`, `user_me`, `user_ic`, `part_1240_730_01`

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F05-1 | Given example 1 recommended `REWORK`, when ACCEPTED is posted by `user_me` (proves FR-006) | `test_f05_ac1_accept` | body `{"me_decision":"ACCEPTED"}` | `201`; `fake_sql_client.executed` has exactly one INSERT with `final=REWORK`, `recommended=REWORK`, `decided_by="me.test@example.invalid"`, and no UPDATE or DELETE |
| AC-F05-2 | Given the same part, when MODIFIED to `SCRAP` with comment `Supplier quote too high` | `test_f05_ac2_change` | body of §5 | `201`, `review_status="CHANGED"`, row `final_disposition="SCRAP"`, `recommended_disposition="REWORK"` (recommendation kept apart, BR-12) |
| AC-F05-3 | Given REJECTED without comment | `test_f05_ac3_reject_needs_comment` | `{"me_decision":"REJECTED"}` | `422 {"detail":"A comment is required"}`; no INSERT executed |
| AC-F05-4 | Given `user_ic` | `test_f05_ac4_ic_cannot_decide` | any body | `403`; no INSERT executed |
| AC-F05-5 | Given an ACCEPTED decision on a Rework recommendation with `selected_candidate_pn` `1272-083-01`, a target without demand | `test_f05_ac5_candidate_check` | T-03 rows with `1272-083-01` `has_demand=false` | `422 {"detail":"Not a rework target with demand"}` |

Integration / evaluation checks (human, dev): `pytest -m integration tests/integration/test_f05_decisions_api.py` posts one ACCEPTED decision for `8200|1240-730-01` with a test user, expects 201, then `SELECT COUNT(*) FROM sandbox_others.eo_disposition_poc.disposition_decision WHERE material = '1240-730-01'` returns 1; the test cleans nothing (append-only): run it once and tell the data owner.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** UPDATE, DELETE or "undo" of a decision; GPM routing; execution status; notifying anyone.

**How a human tests it:** 1) As an ME, post an accept decision with the app (v2/F-07) or `curl`. 2) Open `/api/parts/8200/1240-730-01/decisions`. 3) Open the worklist and see the status `ACCEPTED`.

---

### v2/F-06 — Worklist screen SCR-01 and app shell

| Field | Value |
|---|---|
| Module / layer | `frontend` — `App.tsx`, `main.tsx`, `api.ts`, `components/AppShell.tsx`, `pages/WorklistPage.tsx` |
| Type | app page |
| Size | M |
| Depends on / related to | v2/F-02 (depends on) |
| PRD refs | PRD-001 A.2 (FR-002, FR-009), A.8 Worklist |
| TSD refs | §4 Screens SCR-01, §6.1 API-01, API-02, API-11 |
| Standards applied | skill:ui_ux_design §2 to §9 (desktop 1440, tokens, Overview and List archetypes, states, copy, accessibility), skill:data_engineering `references/delivery-specs.md` §3 (freshness shown) |

#### 1. Context

SCR-01 is the start page: summary cards and chart that double as route filters, and the table. Layout follows skill `ui_ux_design` (Overview + List archetype, desktop, tokens `asm.*`).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-02 | v2 | depends on | `GET /api/worklist` (query and item fields in v2/F-02 §5), `GET /api/worklist/summary` (`total_parts`, `total_excess_eur`, `reviewed_parts`, `routes[]`) | To do |
| v2/F-01 | v2 | depends on | `GET /api/me` (`roles`, `can_decide`, `can_see_prices`) | To do |

**Rules carried over from those features:** route codes and labels: `REWORK` = "Rework", `SELL_BACK_CM` = "Sell back to CM", `KEEP_FUTURE_DEMAND` = "Keep for future demand", `SCRAP` = "Scrap"; statuses `OPEN` = "Open", `ACCEPTED` = "Accepted", `CHANGED` = "Changed", `REJECTED` = "Rejected".

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/frontend/package.json`, `vite.config.ts`, `tailwind.config.ts`, `postcss.config.js`, `tsconfig.json`, `index.html`, `src/index.css` | build setup; Tailwind config defines the `asm.*` colours of skill `ui_ux_design` §3 |
| create | `EO-DISPOSITION-POC/frontend/src/main.tsx`, `src/App.tsx` | routes `/` → `WorklistPage`, `/parts/:plant/:material` → `PartReviewPage` (v2/F-07), `/progress` → `ProgressPage` (v3/F-02); until those exist the route renders text "Coming soon" |
| create | `EO-DISPOSITION-POC/frontend/src/api.ts` | typed `getJson<T>(path)` and `postJson<T>(path, body)` |
| create | `EO-DISPOSITION-POC/frontend/src/components/AppShell.tsx` | header (navy, product name, user email, links Worklist and Progress), permission and error states |
| create | `EO-DISPOSITION-POC/frontend/src/pages/WorklistPage.tsx` and `components/RouteSummaryCards.tsx`, `ExcessByRouteChart.tsx`, `WorklistTable.tsx` | SCR-01 |
| create | `EO-DISPOSITION-POC/frontend/src/__tests__/f06_worklist.test.tsx` | tests |
| modify | `EO-DISPOSITION-POC/backend/main.py` | none besides serving `backend/static/` (already in v2/F-01) |

No other files may be created or changed. The frontend build output is copied to `backend/static/` by the command `npm run build` (script `build` runs `vite build --outDir ../backend/static --emptyOutDir`).

#### 4. Data

None read directly; the page uses API-01, API-02, API-11.

**Joins (this feature):** none.

#### 5. Interfaces

**Page SCR-01 `WorklistPage`** (layout 1440 px wide, content max width 1280 px):
1. Title "Risk inventory worklist"; right of it the source line "LE report April 2026 · supply and demand May 2026" (text fixed; full dates are on SCR-02).
2. `RouteSummaryCards`: 5 cards in one row: "Excess value at risk" (value `EUR 43.5M`, note "963 parts"; format millions with one decimal), "Reviewed" (value `0 of 963`), then the four routes (label, parts, `EUR x.xM`). A route card is a button with `aria-pressed`; clicking selects it (outline `asm.blue`), clicking it again clears the filter. Plant filter changes the summary (API-02 `plant`).
3. `ExcessByRouteChart`: inline SVG horizontal bars of `excess_value_eur` by route, same order; bar fill `asm.cyan`, the selected route `asm.blue`; clicking a bar behaves like clicking the card; each bar has a text label (route, value) so colour is not the only carrier.
4. Filters row: Plant (All plants / 8200 / 2900), Route (All routes + four), Status (All statuses + four), search box "Search part or description" (debounce 300 ms), sort control by Part, Stock, Excess value (clicking a column header toggles asc/desc; default Excess value desc).
5. `WorklistTable` columns: Plant, Part (monospace), Description (truncated with `title`), Stock (right-aligned), Excess EUR (right-aligned, thousands separators), Recommended (chip), Possible routes (four small marks R, S, K, X in order Rework, Sell back, Keep, Scrap; possible = filled with a text label in `title`; not possible = outline), BU label (text, with "agrees" chip `Agrees` / `Differs`, nothing when `bu_agrees` is null), Status (chip; "Changed since review" marker when `recommendation_changed_since_review`). Clicking a row navigates to `/parts/{plant}/{material}`.
6. Pagination: 50 rows per page, buttons "Previous" and "Next", text "1 to 50 of 963".
7. States: loading = skeleton rows; empty = "No parts match these filters." with button "Clear filters"; error = "The worklist could not be loaded." with button "Try again" (input kept); permission = AppShell shows "You do not have access to this app. Ask for the eo_disposition_me group." when API-11 returns `roles: []`.

**Functions added by this feature (TypeScript):**

```ts
export function formatEurMillions(value: number): string   // 43456747 -> "EUR 43.5M"
export function routeLabel(route: string): string          // "SELL_BACK_CM" -> "Sell back to CM"
export function statusLabel(status: string): string        // "CHANGED" -> "Changed"
```

| Input | Output |
|---|---|
| `formatEurMillions(1877786)` | `EUR 1.9M` |
| `formatEurMillions(43456747)` | `EUR 43.5M` |
| `routeLabel("KEEP_FUTURE_DEMAND")` | `Keep for future demand` |

#### 6. Implementation steps

1. Create the build setup with exactly the §3 frontend pins in `package.json`; Tailwind theme colours `asm.ink #1A1F36`, `asm.navy #003B5C`, `asm.blue #0E5CAD`, `asm.cyan #00B4D8`, `asm.mist #E6EEF5`, `asm.paper #F7F9FC`, `asm.line #D7DEE8`, `asm.muted #6B7280`, `asm.ok #10B981`, `asm.warn #F59E0B`, `asm.err #EF4444`; font Inter; component classes `btn-primary`, `btn-outline`, `btn-ghost`, `card`, `chip-ok`, `chip-warn`, `chip-err`, `chip-mute` in `index.css`.
2. `api.ts`: `getJson` throws `ApiError(status, detail)` for non-2xx responses.
3. Build `AppShell` (fetches `/api/me` once) and the page with the structure of §5. State is kept in the URL query (`?route=REWORK&plant=8200&status=OPEN&q=...&sort=...&dir=...&page=1`) so a part page can return with its filters (browser back).
4. Keyboard: all cards, chips, rows are focusable; visible focus ring `asm.blue` 3 px.
5. Copy follows `ui_ux_design` §8 (sentence case, the button names above).

Constants: `PAGE_SIZE = 50`, `SEARCH_DEBOUNCE_MS = 300`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| API-01 returns 0 items | filters exclude all | empty state with "Clear filters" |
| API-01 fails | network error | error state, filters and search text kept, "Try again" re-runs the call |
| User in no group | API-11 `roles: []` | permission state; no data call is made |
| Very long description | 80 characters | truncated with ellipsis, full text in `title` |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/frontend/src/__tests__/f06_worklist.test.tsx` · fixtures: fake `getJson` returning the API-02 rows of v2/F-02 AC-F02-2 and 3 worklist items (`1089-829-06` 1004814 SCRAP, `1300-337-01` 676411 REWORK, `1240-730-01` 337325 REWORK)

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F06-1 | Given the summary fixture, when the page renders | `test_f06_ac1_summary_cards` | API-02 rows | texts `EUR 43.5M`, `963 parts`, `0 of 963`, and four route cards `Rework 16`, `Sell back to CM 30`, `Keep for future demand 369`, `Scrap 548` |
| AC-F06-2 | Given the cards, when "Rework" is clicked, then clicked again | `test_f06_ac2_route_filter_toggle` | click twice | first click: `getJson` called with `route=REWORK` and the card has `aria-pressed="true"`; second click: called without `route` and `aria-pressed="false"` |
| AC-F06-3 | Given the table, when the row of `1300-337-01` is clicked | `test_f06_ac3_open_part` | row | navigates to `/parts/8200/1300-337-01` |
| AC-F06-4 | Given an empty list | `test_f06_ac4_empty_state` | `items: []` | text `No parts match these filters.` and button `Clear filters` |
| AC-F06-5 | Given `roles: []` | `test_f06_ac5_permission` | API-11 | text `You do not have access to this app. Ask for the eo_disposition_me group.`; no call to `/api/worklist` |

Integration / evaluation checks (human, dev): open the deployed app as an ME; expected: cards `EUR 43.5M`, `963 parts`, the table shows `1089-829-06` first (excess 1,004,814), click "Rework" and see 16 rows.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** the part page, the progress page, tablet and mobile layouts, a chart library, export, saved filters, bulk actions.

**How a human tests it:** 1) Open the app. 2) Click the Scrap card, then the Scrap card again. 3) Search `1240-7`, open the row.

---

### v2/F-07 — Part review screen SCR-02

| Field | Value |
|---|---|
| Module / layer | `frontend` — `pages/PartReviewPage.tsx`, `components/RouteOutcomeCards.tsx`, `RouteAnalysis.tsx`, `DecisionPanel.tsx` |
| Type | app page |
| Size | M |
| Depends on / related to | v2/F-03, v2/F-04, v2/F-05, v2/F-06 (depends on) |
| PRD refs | PRD-001 A.2 (FR-003 to FR-006, FR-008), A.8 Part review |
| TSD refs | §4 Screens SCR-02, §6.1 API-03, API-04, API-08, API-09 |
| Standards applied | skill:ui_ux_design §2 to §9 (Detail and Review / approve archetypes, states, copy), BR-09, BR-12, skill:data_engineering `references/delivery-specs.md` §3 |

#### 1. Context

SCR-02 is where the review time goes from 30 to about 5 minutes: the ME sees the recommendation with its reason, four route outcomes, the checks and data behind each route, and a decision panel that stays in view (Review / approve archetype).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-03 | v2 | depends on | `GET /api/parts/{plant}/{material}` → `{facts, recommendation, routes[], source_dates[]}` (shapes in v2/F-03 §5) | To do |
| v2/F-04 | v2 | depends on | `GET /api/parts/{plant}/{material}/routes/{route}` with `route` in `rework`, `sell_back`, `keep`, `scrap`; query `show_all`, `demand_only`, `months`; data shapes in v2/F-04 §5 | To do |
| v2/F-05 | v2 | depends on | `GET` and `POST /api/parts/{plant}/{material}/decisions`; POST body `{me_decision, final_disposition, selected_candidate_pn, decision_comments}`; error `422 {detail}` | To do |
| v2/F-06 | v2 | depends on | `api.ts` (`getJson`, `postJson`, `ApiError`), `AppShell`, `routeLabel`, `statusLabel`, `formatEurMillions`, route `/parts/:plant/:material` | To do |

**Rules carried over from those features:** route labels and codes of v2/F-06; the decision rules of v2/F-05 §6; prices arrive as `null` for non-price viewers and are never computed in the browser; the UI never shows `SELL_BACK_VENDOR` as a recommendation, only as a choice when changing.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/frontend/src/pages/PartReviewPage.tsx` | SCR-02 |
| create | `EO-DISPOSITION-POC/frontend/src/components/RouteOutcomeCards.tsx` | four outcome cards |
| create | `EO-DISPOSITION-POC/frontend/src/components/RouteAnalysis.tsx` | checks and data of the open route |
| create | `EO-DISPOSITION-POC/frontend/src/components/DecisionPanel.tsx` | decision form and history |
| modify | `EO-DISPOSITION-POC/frontend/src/App.tsx` | replace "Coming soon" of the part route by `PartReviewPage` |
| create | `EO-DISPOSITION-POC/frontend/src/__tests__/f07_part_review.test.tsx` | tests |

No other files may be created or changed.

#### 4. Data

None read directly; the page uses API-03, API-04, API-08, API-09.

**Joins (this feature):** none.

#### 5. Interfaces

**Page SCR-02 `PartReviewPage`** at `/parts/:plant/:material`:
1. Breadcrumb "Worklist / {plant} {material}" (link back keeps the worklist query); title = part number (monospace) and description; right: status chip.
2. Recommendation block: "Recommended: {route label}" with `rule_id`, the `reason` text, and "BU label: {bu_disposition}" with chip `Agrees` / `Differs` / nothing; note "BU label is shown for comparison only". When `recommendation_changed_since_review` is true: warning "The recommendation changed after this review."
3. `RouteOutcomeCards`: four cards in order Rework, Sell back to CM, Keep for future demand, Scrap, each a button; the recommended card has a "Recommended" chip; a card for a route with `possible = false` shows "Not possible" in text. Content: Rework "Excess value kept EUR {value_kept_eur}" and "Rework cost needs a supplier quote"; Sell back "Estimated recovery {value}" (price-list currency note), or "Price hidden for your role" when `price_hidden`, or "Not on the price list"; Keep "Excess value held EUR {value_held_eur}" and "Stock lasts {months_of_cover} months at the recent rate" or "No consumption in the last 12 months"; Scrap "Excess value written off EUR {writeoff_eur}". Selecting a card opens its analysis (default: the recommended route).
4. Key facts (two-column grid): Stock, Excess value EUR, Standard price (local currency and EUR), Procurement type (F "Bought in", E "Made in-house"), Demand this plant, Demand all plants, Last consumption (`Mar 2025`), Cross-plant status, End-of-life ("Yes" or "No"), KPU, Supplier, Lead time (days). Missing values show "Not available" with a hint "No supply-and-demand row" or "No material master row" when `has_sd_row` or `has_material_plant_row` is false.
5. `RouteAnalysis` for the selected route: the checks list (icon + word PASS "Pass", FAIL "Fail", NOT_REACHED "Not reached", name, detail), then the data:
   - Rework: components table (Component, Qty, Price local, Value local, Share of part price; significant row highlighted with `asm.mist` and the word "Significant"); first 10 rows with button "Show all {components_total} components" (calls API-04 with `show_all=true`); where-used table (Part, Description, Demand, Covers our stock ("All {stock} units" / "{n} of {stock} units" / "No demand"), Share of target price, Reviewed before) with switch "With demand" / "All" (`demand_only`); each target row has a radio "Use as target" (only when the ME changes to or accepts Rework).
   - Sell back: rows of CM name ("CM not named in the list" when null), lead time, unit price (or "Hidden"), estimated recovery; or "Not on the CM price list".
   - Keep: 12 / 24 months switch; a monthly table (Month, This plant, Other plants) with totals; last consumption, demand, stock cover; note when `has_movements` is false.
   - Scrap: earlier requests table (Request, Plant, Created, Quantity, Status, Request total EUR) and "Value written off".
6. Source dates strip: "Data as of: LE report 2026-04-30 · Supply and demand 2026-05-01 · BOM 2026-11-02 · …" built from `source_dates` (all nine).
7. `DecisionPanel` (sticky on the right, 360 px): radio "Accept recommendation ({route label})", "Change route" with a route select (the five codes with labels, `SELL_BACK_VENDOR` = "Sell back to vendor", excluding the recommended route), "Reject recommendation"; textarea "Comment" (required for change and reject; counter "0 / 1000"); primary button "Save decision" (disabled for role `ic`, with text "Only MEs can save decisions"); on success toast "Decision saved" and the status chip and history refresh; on a 422 the detail is shown above the form and the input is kept. Below: "Decision history" (newest first): date-time in `Asia/Singapore`, user, decision ("Accepted", "Changed to {route}", "Rejected"), comment.
8. States: loading skeletons; 404 "This part is not in the review scope." with link to the worklist; error with "Try again"; permission state of the shell.

**Functions added by this feature (TypeScript):**

```ts
export function coverText(stockQty: number, coveredUnits: number, hasDemand: boolean): string
export function sourceDatesLine(items: {source_name: string; source_date: string}[]): string
export function monthLabel(isoMonth: string): string   // "2025-03" -> "Mar 2025"
```

| Input | Output |
|---|---|
| `coverText(3, 3, true)` | `All 3 units` |
| `coverText(7, 4, true)` | `4 of 7 units` |
| `coverText(3, 0, false)` | `No demand` |
| `monthLabel("2025-03")` | `Mar 2025` |

#### 6. Implementation steps

1. Fetch API-03 and API-08 on mount; fetch API-04 for the selected route when it is first opened and when `show_all`, `demand_only` or `months` change; cache per route in component state.
2. Build the components of §5; decision state `{mode: "accept"|"change"|"reject", route, comment, candidate}`; POST via `postJson`; on success refetch API-03 (status) and API-08.
3. Keep the decision panel sticky (`position: sticky; top: 72px`).
4. Accessibility: radios and buttons have labels; check results carry text, not only colour; focus ring as in v2/F-06.

Constants: `MAX_COMMENT = 1000`; `COMPONENTS_PREVIEW = 10`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Not a scope part | API-03 returns 404 | text "This part is not in the review scope." |
| Price hidden | `price_hidden: true` | "Price hidden for your role" instead of numbers, in cards and table |
| Change without comment | mode `change`, empty comment | button stays enabled; the API 422 text "A comment is required" is shown; input kept |
| No targets with demand | Rework data `targets: []` | text "No other part that uses this component has demand." |
| IC user | `can_decide: false` | the form is read-only, button disabled with the explanation |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/frontend/src/__tests__/f07_part_review.test.tsx` · fixtures: fake `getJson` / `postJson` with the data of golden example 1 (`8200|1240-730-01`: REWORK, 51 components, 9 targets with demand, stock 3)

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F07-1 | Given API-03 of example 1, when the page renders | `test_f07_ac1_recommendation_block` | reason `Rework: component 1213-418-01 is 47% of the part's standard price; used in 9 other parts that have demand.` | the reason text is shown; chip `Recommended` is on the Rework card; text `Rework cost needs a supplier quote` |
| AC-F07-2 | Given Rework data, when the Rework analysis opens | `test_f07_ac2_rework_tables` | 10 of 51 components, first `1213-418-01` significant | 10 component rows, the first has the word `Significant`; button `Show all 51 components`; where-used shows `1265-550-01` with `All 3 units` |
| AC-F07-3 | Given the decision panel, when "Change route" with Scrap and comment `Supplier quote too high` is saved | `test_f07_ac3_change_decision` | route `SCRAP` | `postJson` called with `{me_decision:"MODIFIED", final_disposition:"SCRAP", selected_candidate_pn:null, decision_comments:"Supplier quote too high"}`; toast `Decision saved` |
| AC-F07-4 | Given `can_decide: false` | `test_f07_ac4_ic_read_only` | API-11 as IC | `Save decision` is disabled and the text `Only MEs can save decisions` is shown |
| AC-F07-5 | Given a 422 with detail `A comment is required` | `test_f07_ac5_error_keeps_input` | POST rejects | the detail is shown above the form; the comment field keeps its text |
| AC-F07-6 | Given `price_hidden: true` on Sell back | `test_f07_ac6_price_hidden` | sell-back data | text `Price hidden for your role`; no number in the price column |

Integration / evaluation checks (human, dev): in the deployed app open `8200 | 1240-730-01`, check the four outcome cards, open Rework and see 51 components after "Show all", accept the recommendation, then return to the worklist and see status "Accepted"; open `8200 | 1300-337-01` and see five targets marked "Reviewed before".

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** editing facts; a "next part" shortcut; undoing a decision; an input for the rework cost or supplier quote; a Sell back to vendor recommendation; the progress page.

**How a human tests it:** 1) Open a part from the worklist. 2) Open each of the four routes. 3) Change the route to Scrap with a comment, save, and see the history row.

---

## 5. Change log

| Date | Change | Features | Source (PRD / CR) | Approved by |
|---|---|---|---|---|
| 2026-12-03 | Initial set | all | PRD-001 | |
