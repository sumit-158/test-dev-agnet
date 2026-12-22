# Feature Set v2 — Risk Inventory Disposition Intelligence Platform, PoC (EO-DISPOSITION-POC) — PoC ME review

| Field | Value |
|---|---|
| Feature set | v2 — PoC ME review |
| TSD version | TSD-EO-DISPOSITION-POC v1.0 |
| Context library version | 2026.12.02-1 |
| Source PRD(s) | PRD-001 v3.1 A.1, A.2, A.6, A.8, A.9 |
| Status | Approved |
| Approved by / date | Sumit / 22-12-2026 |
| Depends on sets | v1 merged |

## 1. What this feature set delivers

**Goal:** (PoC) An ME opens the worklist, sees the value at risk by route, opens a part, checks the analysis behind each of the four routes, and saves accept, change or reject with a comment; the decision history is kept append-only.

**Builds on (already exists before this set):** T-01 to T-11 rebuilt by v1 (`eo_disposition_silver.scope_part`, `bom_component`, `where_used_target`, `cm_price_match`; `eo_disposition_gold.fact_recommendation`, `fact_route_check`, `dim_source_date`, `fact_worklist`, `fact_keep_movement_month`, `fact_scrap_request`, `agg_bu_agreement`), T-12 `eo_disposition_poc.disposition_decision`, `pyproject.toml` and `databricks.yml` (v1/F-06).

**Adds:** APP-01 backend (API-01 to API-07), the React frontend shell, SCR-01 and SCR-02.

| In scope | Out of scope (later set or never) |
|---|---|
| API-01 to API-07, roles, price visibility (D-05), SCR-01, SCR-02, decision history | IC progress API-08 and SCR-03, app deployment resource (v3) |
| Filters plant, route, status; search; sort by part, stock, excess value | GPM routing, execution tracking, export, tablet or mobile layout |
| Accept, change, reject with comment | Edit or delete of a decision, rework cost entry |

## 2. Set exit criteria

| ID | The set is done when… | Checked by |
|---|---|---|
| EX-v2-1 | `pytest tests/unit` and `vitest run` pass | CI run |
| EX-v2-2 | API-04 for `8200|1300-337-01` answers in under 3 s at p95 over 20 calls on the dev warehouse | `tests/integration/test_f04_latency.py` |
| EX-v2-3 | A price-less user receives no price field in API-04 and API-05 (BR-09) | AC-F04-4, AC-F05-5 |
| EX-v2-4 | One ME saves a decision in the dev app and the worklist shows its status; T-12 holds one row | human test of v2/F-08 |
| EX-v2-5 | The 5-second target (PRD A.6): SCR-02 shows facts and recommendation within 5 s on dev | human test of v2/F-08 with a stopwatch |

## 3. Build order

| # | Feature | Title | Module | Depends on / related to | Size | Status | PR |
|---|---|---|---|---|---|---|---|
| 1 | v2/F-01 | Backend core, SQL client and roles (API-01) | `access` | v1/F-06 | M | To do | |
| 2 | v2/F-02 | Frontend shell | `access` | v2/F-01 | M | To do | |
| 3 | v2/F-03 | Worklist API (API-02, API-03) | `worklist` | v2/F-01 | M | To do | |
| 4 | v2/F-04 | Part API (API-04) | `part_review` | v2/F-01 | M | To do | |
| 5 | v2/F-05 | Route evidence API (API-05) | `part_review` | v2/F-04 | M | To do | |
| 6 | v2/F-06 | Decision APIs (API-06, API-07) | `decisions` | v2/F-04 | M | To do | |
| 7 | v2/F-07 | Worklist screen (SCR-01) | `worklist` | v2/F-02, v2/F-03 | M | To do | |
| 8 | v2/F-08 | Part review screen (SCR-02) | `part_review` | v2/F-02, v2/F-04, v2/F-05, v2/F-06 | M | To do | |

Feature references are written `v{set}/F-{nn}`. Status: To do → In progress → In review → Human testing → Done (Blocked, Dropped). Only a human sets Done.

Rules for the whole set (carried by every feature): routes are the strings `KEEP_FUTURE_DEMAND`, `REWORK`, `SELL_BACK_CM`, `SCRAP` plus, for the ME's choice only, `SELL_BACK_VENDOR`; labels are `Keep for future demand`, `Rework`, `Sell back to CM`, `Scrap`, `Sell back to vendor`; review status values are `OPEN`, `ACCEPTED`, `CHANGED`, `REJECTED`; the fixed route order in every list is Rework, Sell back to CM, Keep for future demand, Scrap; every SQL parameter is a named parameter `:name`; table names are built only from `Settings` (never from request data); a response never holds a contract price unless `can_see_prices` is true.

---

## 4. Features

### v2/F-01 — Backend core, SQL client and roles (API-01)

| Field | Value |
|---|---|
| Module / layer | `access` — core, repositories, services, routers (TSD §4, §11.1) |
| Type | API |
| Size | M |
| Depends on / related to | v1/F-06 (extends `pyproject.toml`) |
| PRD refs | PRD-001 A.6 (role-based access), A.9 (price visibility) |
| TSD refs | §6.1 API-01, §6.2 EXT-01, EXT-02, §8, §10; D-05, D-12 |
| Standards applied | BR-09, skill:data_engineering §8, TSD §11.2 |

#### 1. Context
Every later route needs settings, one place that talks to the warehouse, and the signed-in user with role and price visibility.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v1/F-06 | v1 | extends | `EO-DISPOSITION-POC/pyproject.toml` (ruff line length 100), `databricks.yml` | To do |

**Rules carried over from those features:** none beyond the set rules.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/backend/__init__.py`, `backend/routers/__init__.py`, `backend/services/__init__.py`, `backend/repositories/__init__.py` | empty package files |
| create | `EO-DISPOSITION-POC/backend/config.py` | `Settings` and `get_settings()` |
| create | `EO-DISPOSITION-POC/backend/models.py` | `Me` model (later features add models here) |
| create | `EO-DISPOSITION-POC/backend/repositories/sql_client.py` | `run_query` |
| create | `EO-DISPOSITION-POC/backend/services/access_service.py` | roles and price visibility |
| create | `EO-DISPOSITION-POC/backend/routers/me.py` | `GET /api/me` and the dependency `get_user_context` |
| create | `EO-DISPOSITION-POC/backend/main.py` | app factory |
| create | `EO-DISPOSITION-POC/app.yaml` | Databricks App start command and env |
| create | `EO-DISPOSITION-POC/requirements.txt` | pinned backend libraries of TSD §3 |
| modify | `EO-DISPOSITION-POC/pyproject.toml` | add `[project] dependencies` and `[tool.pytest.ini_options] markers = ["integration"]` |
| create | `EO-DISPOSITION-POC/tests/conftest.py` | fixtures `fake_sql_client`, `user_me`, `user_ic`, `user_price` (TSD §12) |
| create | `EO-DISPOSITION-POC/tests/unit/services/test_f01_access.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| none | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

**API (TSD §6.1):** `GET /api/me` — no request body → `200 {"email": str, "roles": ["ME" | "IC"], "can_decide": bool, "can_see_prices": bool}`; `401 {"detail": "Sign in to open this app."}` when the header `X-Forwarded-Email` is missing; `403 {"detail": "You do not have access to this app. Ask the app owner to add you to a role group."}` when the user is in neither group.

```python
# backend/config.py
@dataclass(frozen=True)
class Settings:
    catalog: str; schema_poc: str; schema_silver: str; schema_gold: str; warehouse_id: str
    me_group: str; ic_group: str; price_viewer_group: str; display_timezone: str; mb51_window_end: str
    def table(self, schema_key: str, name: str) -> str:
        """schema_key is 'poc', 'silver' or 'gold'. Returns '<catalog>.<schema>.<name>'. Raises ValueError for another key."""
def get_settings() -> Settings:
    """Read env CATALOG, SCHEMA_POC, SCHEMA_SILVER, SCHEMA_GOLD, WAREHOUSE_ID, ME_GROUP, IC_GROUP, PRICE_VIEWER_GROUP, DISPLAY_TIMEZONE, MB51_WINDOW_END. Raises RuntimeError('Missing setting: <KEY>') for the first missing key."""

# backend/repositories/sql_client.py
def run_query(sql: str, params: dict | None = None) -> list[dict]:
    """Run one statement on the warehouse WAREHOUSE_ID with named parameters; return rows as dicts (Decimal as float, date and datetime as ISO strings)."""

# backend/services/access_service.py
@dataclass(frozen=True)
class UserContext:
    email: str; roles: tuple[str, ...]; can_decide: bool; can_see_prices: bool
def list_user_groups(email: str) -> set[str]:
    """EXT-02: group display names of the user; cached 300 seconds per email."""
def build_user_context(email: str, groups: set[str], settings: Settings) -> UserContext:
    """roles = ME if me_group in groups, IC if ic_group in groups (that order). can_decide = ME in roles. can_see_prices = price_viewer_group in groups. Raises PermissionError when roles is empty."""
```

| Input | Output |
|---|---|
| groups `{eo_poc_me, eo_poc_price_viewers}` | roles `("ME",)`, can_decide True, can_see_prices True |
| groups `{eo_poc_ic}` | roles `("IC",)`, can_decide False, can_see_prices False |
| groups `{eo_poc_price_viewers}` | `PermissionError` |

#### 6. Implementation steps

1. `config.py`: frozen dataclass; `get_settings()` reads the ten env keys of TSD §10 and the defaults are not used (missing key raises).
2. `sql_client.py`: `from databricks import sql`, `from databricks.sdk.core import Config`; `cfg = Config()`; `sql.connect(server_hostname=cfg.host.replace("https://", ""), http_path=f"/sql/1.0/warehouses/{settings.warehouse_id}", credentials_provider=lambda: cfg.authenticate)`; open a connection per call, `cursor.execute(sql, params)`, `fetchall()`; convert `Decimal` to `float`, `date` and `datetime` to `isoformat()`. Any connector error raises `ConnectionError("The data could not be read. Try again.")`.
3. `access_service.py`: `list_user_groups` calls `WorkspaceClient().users.list(filter=f'userName eq "{email}"', attributes="userName,groups")`, returns the `display` of each group; cache in a dict with expiry `time.time() + 300`. The email is validated with the pattern `^[^\s"\\]+@[^\s"\\]+$`, otherwise `ValueError("Invalid email")` (quote safety).
4. `routers/me.py`: `get_user_context(request: Request) -> UserContext` reads `X-Forwarded-Email`; missing → `HTTPException(401)`; builds the context; `PermissionError` → `HTTPException(403)`; `ConnectionError` → `HTTPException(503, "The data could not be read. Try again.")`. Route `GET /api/me` returns the `Me` model.
5. `main.py`: `create_app()` registers `me.router`, serves `backend/static` (if it exists) with `StaticFiles(html=True)` mounted at `/`; `app = create_app()`.
6. `app.yaml`: `command: ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]`; `env` entries for the ten keys with `value` of TSD §10 dev column, and `WAREHOUSE_ID` from `valueFrom: sql-warehouse`.

Constants: `GROUP_CACHE_SECONDS = 300` in `backend/services/access_service.py`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| No identity header | request without `X-Forwarded-Email` | 401 with the message of §5 |
| User in no role group | groups `{}` | 403 with the message of §5 |
| Quote in email | `a"b@x.com` | `ValueError` → 422 |
| Missing setting | env without `ME_GROUP` | app start raises `RuntimeError("Missing setting: ME_GROUP")` |
| Warehouse down | connector raises | 503 `The data could not be read. Try again.` |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/services/test_f01_access.py` · fixtures: `fake_sql_client`, `user_me`, `user_ic`, `user_price`.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F01-1 | Given groups `{"eo_poc_me","eo_poc_price_viewers"}`, when `build_user_context("me.test@example.com", groups, settings)`, then ME with prices | `test_f01_ac1_me_with_prices` | those groups | `roles == ("ME",)`, `can_decide is True`, `can_see_prices is True` |
| AC-F01-2 | Given groups `{"eo_poc_ic"}`, when built, then read-only | `test_f01_ac2_ic_read_only` | `{"eo_poc_ic"}` | `can_decide is False`, `can_see_prices is False` |
| AC-F01-3 | Given groups `{"eo_poc_price_viewers"}`, when built, then no access | `test_f01_ac3_price_group_alone_denied` | `{"eo_poc_price_viewers"}` | `PermissionError` |
| AC-F01-4 | Given no `X-Forwarded-Email`, when `GET /api/me`, then 401 | `test_f01_ac4_missing_identity` | no header | `401 {"detail": "Sign in to open this app."}` |
| AC-F01-5 | Given a user in `eo_poc_ic`, when `GET /api/me` with header `X-Forwarded-Email: ic.test@example.com` and `list_user_groups` patched to return `{"eo_poc_ic"}`, then the body | `test_f01_ac5_me_route` | patched groups | `{"email": "ic.test@example.com", "roles": ["IC"], "can_decide": false, "can_see_prices": false}` |
| AC-F01-6 | Given the cache, when `list_user_groups` is called twice within 300 s, then the SDK is called once | `test_f01_ac6_group_cache` | SDK mock | call count `1` |

Integration / evaluation checks (run by a human in dev): after deploy (v3/F-03), `GET /api/me` in the browser shows the user's roles.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Any query on a data table; token handling; user lists; logging of emails.

**How a human tests it:** 1) Run `pytest tests/unit/services/test_f01_access.py`; 6 tests pass. 2) Start the app locally with the ten env keys and `X-Forwarded-Email` sent by curl. 3) `curl -H "X-Forwarded-Email: x@y.com" localhost:8000/api/me` returns 403 when the user is in no group.

---

### v2/F-02 — Frontend shell

| Field | Value |
|---|---|
| Module / layer | `access` — frontend (TSD §4) |
| Type | app page |
| Size | M |
| Depends on / related to | v2/F-01 (calls API-01) |
| PRD refs | PRD-001 A.2 (screens), A.6 |
| TSD refs | §3 allowed libraries, §4 frontend shell, API-01 |
| Standards applied | skill:ui_ux_design §3, §4, §6, §8, §9, §10 |

#### 1. Context
One layout, the ASM tokens, the API client and the permission state for the three screens.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-01 | v2 | depends on | route `GET /api/me` (API-01) returning `{email, roles, can_decide, can_see_prices}` | To do |

**Rules carried over from those features:** 401 and 403 bodies carry `detail` strings (v2/F-01).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| create | `EO-DISPOSITION-POC/frontend/package.json`, `tsconfig.json`, `vite.config.ts`, `tailwind.config.ts`, `postcss.config.js`, `index.html` | build setup; `vite.config.ts` sets `build.outDir = "../backend/static"` and the dev proxy `/api` → `http://localhost:8000` |
| create | `EO-DISPOSITION-POC/frontend/src/tokens.css` | `--asm-*` variables and fonts |
| create | `EO-DISPOSITION-POC/frontend/src/main.tsx`, `src/App.tsx` | entry and routes |
| create | `EO-DISPOSITION-POC/frontend/src/api.ts`, `src/types.ts` | API client, shared types and formatters |
| create | `EO-DISPOSITION-POC/frontend/src/components/AppShell.tsx`, `Chip.tsx`, `AccessDenied.tsx`, `Skeleton.tsx` | layout and shared components |
| create | `EO-DISPOSITION-POC/frontend/src/components/AppShell.test.tsx`, `src/types.test.ts` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| none | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

```ts
// src/types.ts
export type Route = "REWORK" | "SELL_BACK_CM" | "KEEP_FUTURE_DEMAND" | "SCRAP";
export type ChoiceRoute = Route | "SELL_BACK_VENDOR";
export const ROUTES: Route[] = ["REWORK", "SELL_BACK_CM", "KEEP_FUTURE_DEMAND", "SCRAP"];
export const ROUTE_LABELS: Record<ChoiceRoute, string> = { REWORK: "Rework", SELL_BACK_CM: "Sell back to CM", KEEP_FUTURE_DEMAND: "Keep for future demand", SCRAP: "Scrap", SELL_BACK_VENDOR: "Sell back to vendor" };
export type ReviewStatus = "OPEN" | "ACCEPTED" | "CHANGED" | "REJECTED";
export const STATUS_LABELS: Record<ReviewStatus, string> = { OPEN: "Open", ACCEPTED: "Accepted", CHANGED: "Changed", REJECTED: "Rejected" };
export interface Me { email: string; roles: ("ME" | "IC")[]; can_decide: boolean; can_see_prices: boolean }
export function formatEur(value: number | null): string;      // 676411.45 -> "EUR 676,411"; null -> "n/a"
export function formatQty(value: number | null): string;      // 7 -> "7"; 5.055 -> "5.055"
export function formatDate(iso: string | null): string;       // "2026-04-30" -> "30 Apr 2026"; null -> "n/a"
export function formatMonth(iso: string | null): string;      // "2025-01-01" -> "Jan 2025"
// src/api.ts
export class ApiError extends Error { status: number; detail: string }
export async function getJson<T>(path: string): Promise<T>;   // throws ApiError with `detail` of the body
export async function postJson<T>(path: string, body: unknown): Promise<T>;
```

Components: `AppShell({ me, children })` renders the header (56 px, `--asm-navy`): text mark `ASM`, app name `Risk inventory disposition`, tabs `Worklist` (`/`) and `Progress` (`/progress`), right side the user's email; `Chip({ tone: "ok" | "warn" | "err" | "mute", children })` always renders an icon (lucide `CheckCircle2`, `AlertTriangle`, `XCircle`, `Circle`) and the text; `AccessDenied({ message })` shows the title `No access` and the message; `Skeleton({ rows })` renders grey bars.

Colours: CSS variables `--asm-ink #1A1F36`, `--asm-navy #003B5C`, `--asm-blue #0E5CAD`, `--asm-cyan #00B4D8`, `--asm-mist #E6EEF5`, `--asm-paper #F7F9FC`, `--asm-line #D7DEE8`, `--asm-muted #6B7280`, `--asm-ok #10B981`, `--asm-warn #F59E0B`, `--asm-err #EF4444`; Tailwind `theme.extend.colors.asm` maps each name to its variable; fonts Inter (400, 500, 600) and JetBrains Mono (400) from `@fontsource`; part numbers use the mono font; numbers use `font-variant-numeric: tabular-nums`.

| Input | Output |
|---|---|
| `formatEur(676411.45)` | `EUR 676,411` |
| `formatDate("2026-04-30")` | `30 Apr 2026` |
| `formatMonth("2025-01-01")` | `Jan 2025` |

#### 6. Implementation steps

1. Create the build files with the libraries and pins of TSD §3; scripts `dev`, `build` (`tsc --noEmit && vite build`), `test` (`vitest run`).
2. `App.tsx`: on mount call `getJson<Me>("/api/me")`; while loading show `Skeleton`; 401 or 403 → `AccessDenied` with the `detail`; success → `AppShell` with react-router routes `/` → placeholder text `Worklist` (replaced by v2/F-07), `/parts/:plant/:material` → placeholder `Part review` (replaced by v2/F-08), `/progress` → placeholder `Progress` (replaced by v3/F-02).
3. `api.ts`: `fetch(path, { headers: { Accept: "application/json" } })`; non-2xx → `ApiError(status, body.detail ?? "The request failed. Try again.")`; network failure → `ApiError(0, "No connection. Check your network and try again.")`.
4. Implement the four formatters exactly as the examples; `formatEur` rounds half away from zero and uses `en-US` grouping.
5. `AppShell`: the active tab has a 3 px `--asm-cyan` underline and `aria-current="page"`; all targets are at least 44 px high; focus ring is 3 px `--asm-blue`.

Constants: `HEADER_HEIGHT_PX = 56` in `AppShell.tsx`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| 403 from API-01 | no role | `AccessDenied` shows the detail text |
| Network down | fetch rejects | `ApiError` status 0, message `No connection. Check your network and try again.` |
| `formatEur(null)` | null | `n/a` |
| Long email | 60 characters | truncated with ellipsis, full text in `title` |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/frontend/src/components/AppShell.test.tsx` and `src/types.test.ts` · fixtures: mocked `getJson`.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F02-1 | Given the formatters, when called with the examples, then exact strings | `types: formats` | `676411.45`, `"2026-04-30"`, `"2025-01-01"`, `null` | `EUR 676,411`, `30 Apr 2026`, `Jan 2025`, `n/a` |
| AC-F02-2 | Given `/api/me` returns ME, when `App` renders, then the shell shows tabs `Worklist` and `Progress` and the email | `AppShell: shows tabs and email` | `{"email":"me.test@example.com","roles":["ME"],"can_decide":true,"can_see_prices":false}` | two tabs, text `me.test@example.com` |
| AC-F02-3 | Given `/api/me` returns 403 with detail `You do not have access to this app. Ask the app owner to add you to a role group.`, when `App` renders, then `AccessDenied` shows it | `App: access denied` | 403 | title `No access` and the detail text |
| AC-F02-4 | Given `Chip tone="err"`, when rendered, then it has an icon and the text (colour is not the only signal) | `Chip: icon and text` | `Failed` | one `svg` and the text `Failed` |

Integration / evaluation checks (run by a human in dev): `npm run build` writes `backend/static/index.html`; opening `/` in the app shows the header.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Screen content; dark mode; tablet layout; a chart library; any hex value outside `tokens.css`.

**How a human tests it:** 1) `npm run test` passes 4 tests. 2) `npm run dev` with the backend running shows the header with the tabs. 3) Open the page with an account in no group; the page shows `No access`.

---

### v2/F-03 — Worklist API (API-02, API-03)

| Field | Value |
|---|---|
| Module / layer | `worklist` — routers, services, repositories (TSD §4, §11.1) |
| Type | API |
| Size | M |
| Depends on / related to | v2/F-01 (`run_query`, `Settings.table`, `get_user_context`) |
| PRD refs | PRD-001 FR-002, FR-009, A.8 Worklist |
| TSD refs | §6.1 API-02, API-03; §5.2 T-01, T-07, T-08 |
| Standards applied | BR-09, BR-12, skill:data_engineering §8 |

#### 1. Context
SCR-01 needs totals, per-route numbers, the reviewed count, the source dates, and a filterable, sortable page of parts. All values come from the view T-08 and from `dim_source_date`; the PoC volume is 963 rows.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-01 | v2 | depends on | `backend.config.get_settings() -> Settings` with `Settings.table(schema_key, name) -> str`; `backend.repositories.sql_client.run_query(sql, params) -> list[dict]`; `backend.routers.me.get_user_context` (FastAPI dependency returning `UserContext`) | To do |
| v1/F-05 | v1 | depends on | view `eo_disposition_gold.fact_worklist` (cols `plant, material, material_desc, stock_qty, excess_value_eur, recommended_route, rule_id, rework_possible, sell_back_possible, keep_possible, scrap_possible, bu_disposition, bu_route, bu_agrees, review_status, final_disposition, decided_at, recommendation_changed_since_review`) | To do |
| v1/F-04 | v1 | depends on | `eo_disposition_gold.dim_source_date` (cols `source_name, source_date`) | To do |

**Rules carried over from those features:** set rules (routes, statuses, named parameters, no price in a response).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EO-DISPOSITION-POC/backend/models.py` | add `RouteSummary`, `SourceDate`, `WorklistSummary`, `WorklistItem`, `WorklistPage` |
| create | `EO-DISPOSITION-POC/backend/repositories/worklist_repository.py` | SQL |
| create | `EO-DISPOSITION-POC/backend/services/worklist_service.py` | validation and shaping |
| create | `EO-DISPOSITION-POC/backend/routers/worklist.py` | API-02, API-03 |
| modify | `EO-DISPOSITION-POC/backend/main.py` | register `worklist.router` |
| create | `EO-DISPOSITION-POC/tests/unit/services/test_f03_worklist.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-08 `fact_worklist` | all 18 columns above | — | — |
| T-01 `scope_part` | `has_sd_row` | — | — |
| T-07 `dim_source_date` | `source_name, source_date` | — | — |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| `fact_worklist` w | `scope_part` s | INNER | `s.plant = w.plant AND s.material = w.material` | the user's filters | one row per w (963 without filters) |

#### 5. Interfaces

**API-02:** `GET /api/worklist/summary` → `200 {"parts_total": int, "excess_eur_total": float, "reviewed_parts": int, "routes": [{"route": Route, "parts": int, "excess_eur": float}], "sources": [{"name": str, "date": "YYYY-MM-DD"}]}`; `routes` always has the four routes in the fixed order, zeros when absent; `sources` ordered by name.

**API-03:** `GET /api/worklist?plant=&route=&status=&q=&sort=&dir=&page=&page_size=` → `200 {"total": int, "page": int, "page_size": int, "items": [WorklistItem]}` where `WorklistItem = {plant, material, material_desc, stock_qty, excess_value_eur, recommended_route, rework_possible, sell_back_possible, keep_possible, scrap_possible, bu_disposition, bu_agrees (bool | null), review_status, has_data_gap}`. Query rules: `plant` in `8200`, `2900`; `route` one of the four; `status` one of the four statuses; `q` 1 to 60 characters, matches `material` or `material_desc` case-insensitively with `LIKE`; `sort` in `part`, `stock`, `excess` (default `excess`); `dir` in `asc`, `desc` (default `desc`); `page` ≥ 1 (default 1); `page_size` 1 to 200 (default 50). Invalid value → `422 {"detail": "Invalid <name>"}`.

```python
SORT_COLUMNS = {"part": "w.material", "stock": "w.stock_qty", "excess": "w.excess_value_eur"}
def fetch_summary() -> dict: ...        # worklist_repository
def fetch_page(plant, route, status, q, sort, direction, limit, offset) -> tuple[int, list[dict]]: ...
def get_summary() -> WorklistSummary: ...   # worklist_service
def get_page(plant: str | None, route: str | None, status: str | None, q: str | None, sort: str, direction: str, page: int, page_size: int) -> WorklistPage:
    """Validate, call the repository, shape items. Raises ValueError('Invalid <name>') for a bad argument."""
```

#### 6. Implementation steps

1. Repository summary SQL (three statements):

```sql
SELECT COUNT(*) AS parts_total, SUM(excess_value_eur) AS excess_eur_total,
       COUNT_IF(review_status <> 'OPEN') AS reviewed_parts
FROM {gold}.fact_worklist;
SELECT recommended_route AS route, COUNT(*) AS parts, SUM(excess_value_eur) AS excess_eur
FROM {gold}.fact_worklist GROUP BY recommended_route;
SELECT source_name AS name, CAST(source_date AS STRING) AS date FROM {gold}.dim_source_date ORDER BY source_name;
```
(three separate `run_query` calls).
2. Repository page SQL (the `ORDER BY` column comes only from `SORT_COLUMNS`; direction only from the strings `ASC` and `DESC`; filters appended only when given):

```sql
SELECT w.plant, w.material, w.material_desc, w.stock_qty, w.excess_value_eur, w.recommended_route,
       w.rework_possible, w.sell_back_possible, w.keep_possible, w.scrap_possible,
       w.bu_disposition, w.bu_agrees, w.review_status, (NOT s.has_sd_row) AS has_data_gap
FROM {gold}.fact_worklist w JOIN {silver}.scope_part s ON s.plant = w.plant AND s.material = w.material
WHERE (:plant IS NULL OR w.plant = :plant) AND (:route IS NULL OR w.recommended_route = :route)
  AND (:status IS NULL OR w.review_status = :status)
  AND (:q IS NULL OR lower(w.material) LIKE concat('%', lower(:q), '%') OR lower(w.material_desc) LIKE concat('%', lower(:q), '%'))
ORDER BY {sort_column} {direction}, w.material ASC
LIMIT :limit OFFSET :offset
```
plus `SELECT COUNT(*) AS total FROM ... WHERE` the same filters.
3. Service: build the four-route list in the fixed order with zeros; escape `%` and `_` in `q` by prefixing `\` (and add `ESCAPE '\\'` to both LIKE clauses).
4. Router: both routes depend on `get_user_context`; `ValueError` → 422; `ConnectionError` → 503.

Constants: `DEFAULT_PAGE_SIZE = 50`, `MAX_PAGE_SIZE = 200`, `ROUTE_ORDER = ["REWORK", "SELL_BACK_CM", "KEEP_FUTURE_DEMAND", "SCRAP"]` in `backend/services/worklist_service.py`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Unknown route | `route=FOO` | 422 `Invalid route` |
| Page beyond the end | `page=99` | 200 with `items: []` and the real `total` |
| Search with `%` | `q=100%` | the `%` is matched literally |
| No result | `q=zzz` | 200 `{"total": 0, "items": []}` |
| Route without parts | no `SELL_BACK_CM` row | summary row `{"route": "SELL_BACK_CM", "parts": 0, "excess_eur": 0.0}` |
| `bu_agrees` NULL | BU label not decided | JSON `null` |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/services/test_f03_worklist.py` · fixtures: `fake_sql_client`, `worklist_rows`, `user_me`.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F03-1 | Given route rows for REWORK (16, 1877786.0) and SCRAP (548, 24375442.0) only, when `get_summary()`, then four routes in the fixed order | `test_f03_ac1_summary_has_four_routes` | those two rows | routes `["REWORK","SELL_BACK_CM","KEEP_FUTURE_DEMAND","SCRAP"]`, `SELL_BACK_CM.parts == 0` |
| AC-F03-2 | Given totals `963`, `43456747.0`, `0`, when `get_summary()`, then totals are passed through | `test_f03_ac2_totals` | `{"parts_total":963,"excess_eur_total":43456747.0,"reviewed_parts":0}` | same numbers |
| AC-F03-3 | Given `sort="stock", direction="asc"`, when `get_page`, then the SQL ends `ORDER BY w.stock_qty ASC, w.material ASC` | `test_f03_ac3_sort_whitelist` | `fake_sql_client` records SQL | substring present |
| AC-F03-4 | Given `sort="material; DROP TABLE x"`, when `get_page`, then `ValueError("Invalid sort")` | `test_f03_ac4_sort_injection` | that string | `ValueError`, route 422 |
| AC-F03-5 | Given `worklist_rows`, when `GET /api/worklist?plant=8200&route=REWORK`, then the params `plant=8200`, `route=REWORK` reach the SQL and item 1 has `material == "1300-337-01"`, `excess_value_eur == 676411.45` | `test_f03_ac5_filters_to_sql` | `worklist_rows[0]` | as stated |
| AC-F03-6 | Given `page_size=500`, when called, then 422 `Invalid page_size` | `test_f03_ac6_page_size_limit` | `500` | 422 |

Integration / evaluation checks (run by a human in dev): `curl .../api/worklist/summary` returns `parts_total 963` and `excess_eur_total 43456747.0` (rounded) with routes `REWORK 16`, `SELL_BACK_CM 30`, `KEEP_FUTURE_DEMAND 369`, `SCRAP 548`.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Price fields; per-KPU or supplier filters (PRD FR-009 full list is deferred, A.2); CSV export; writes.

**How a human tests it:** 1) `pytest tests/unit/services/test_f03_worklist.py` passes 6 tests. 2) Call both routes on the dev app. 3) The first item of `/api/worklist` is `2900 | MC106S10200` or `8200 | 1089-829-06` by excess value (EUR 1,004,814 first).

---

### v2/F-04 — Part API (API-04)

| Field | Value |
|---|---|
| Module / layer | `part_review` — routers, services, repositories (TSD §4, §11.1) |
| Type | API |
| Size | M |
| Depends on / related to | v2/F-01 |
| PRD refs | PRD-001 FR-003, FR-004, FR-005, A.8 Part review (recommendation, outcomes, key facts, checks) |
| TSD refs | §6.1 API-04; §5.2 T-01, T-05, T-06, T-07, T-08; D-05, D-07, D-08 |
| Standards applied | BR-09, BR-12, skill:data_engineering §8 |

#### 1. Context
One call returns everything SCR-02 shows above the route analysis: facts, the recommendation with its reasons, one outcome with money per route, and the checks of all four routes.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-01 | v2 | depends on | `Settings.table`, `run_query`, `get_user_context`, `UserContext.can_see_prices` | To do |
| v2/F-03 | v2 | related | `backend/models.py` exists; router file pattern `backend/routers/worklist.py` | To do |
| v1/F-04 | v1 | depends on | `fact_recommendation` (cols `recommended_route, rule_id, reason, rework_possible, sell_back_possible, keep_possible, significant_component_id, significant_share, target_count, rework_value_kept_eur, sell_back_unit_price, sell_back_recovery, keep_value_eur, scrap_writeoff_eur, months_of_cover, bu_agrees`), `fact_route_check` (cols `route, check_no, check_name, result, detail`) | To do |

**Rules carried over from those features:** `reason`, `detail` and `check_name` hold no price (v1/F-04).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EO-DISPOSITION-POC/backend/models.py` | add `PartFacts`, `Recommendation`, `Outcome`, `Check`, `PartResponse` |
| create | `EO-DISPOSITION-POC/backend/repositories/part_repository.py` | SQL |
| create | `EO-DISPOSITION-POC/backend/services/part_service.py` | shaping, outcomes, price removal |
| create | `EO-DISPOSITION-POC/backend/routers/parts.py` | API-04 |
| modify | `EO-DISPOSITION-POC/backend/main.py` | register `parts.router` |
| create | `EO-DISPOSITION-POC/tests/unit/services/test_f04_part.py` | tests |
| create | `EO-DISPOSITION-POC/tests/integration/test_f04_latency.py` | marker `integration`, p95 over 20 calls |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-01 `scope_part` | `plant, material, material_desc, is_assembly, stock_qty, excess_value_eur, standard_price_local, currency, standard_price_eur, procurement_type, demand_18m_plant, demand_18m_global, last_consumption_month, x_plant_material_status, is_eol, kpu_description, vendor_desc, lead_time_days, bu_disposition, bu_route, has_sd_row` | — | — |
| T-05 `fact_recommendation` | columns of §2 | — | — |
| T-08 `fact_worklist` | `review_status, final_disposition, decided_at, recommendation_changed_since_review` | — | — |
| T-06 `fact_route_check` | `route, check_no, check_name, result, detail` | — | — |
| T-07 `dim_source_date` | `source_name, source_date` | — | — |

**Joins (this feature):**

| Left | Right | Type | Condition | Filters | Expected result |
|---|---|---|---|---|---|
| `scope_part` s | `fact_recommendation` r | INNER | `r.plant = s.plant AND r.material = s.material` | `s.plant = :plant AND s.material = :material` | 0 or 1 row |
| s | `fact_worklist` w | INNER | `w.plant = s.plant AND w.material = s.material` | same | 0 or 1 row |

#### 5. Interfaces

**API-04:** `GET /api/parts/{plant}/{material}` → `200`:

```json
{
  "facts": {"plant": "8200", "material": "1300-337-01", "material_desc": "INSTL-GP 2HCL/3ETCH/1DEP/2DOP", "stock_qty": 7.0,
            "excess_value_eur": 676411.45, "standard_price_local": 144308.19, "currency": "SGD", "standard_price_eur": 96643.0,
            "procurement_type": "F", "demand_18m_plant": 0.0, "demand_18m_global": 0.0, "last_consumption_month": "2025-01-01",
            "x_plant_material_status": "Eval (design)", "is_eol": false, "kpu_description": "EPI",
            "vendor_desc": "ICHOR SYSTEMS SINGAPORE PTE LTD", "lead_time_days": 56.0, "is_assembly": true, "has_data_gap": false},
  "recommendation": {"route": "REWORK", "rule_id": "R1", "reason": "...", "bu_disposition": "Rework", "bu_route": "REWORK",
                     "bu_agrees": true, "review_status": "OPEN", "final_route": null, "decided_at": null,
                     "recommendation_changed_since_review": false},
  "outcomes": [{"route": "REWORK", "label": "Rework", "possible": true, "recommended": true, "amount": 676411.0, "currency": "EUR",
                "price_hidden": false, "note": "Minus rework cost: supplier quote needed"}],
  "checks": [{"route": "REWORK", "check_no": 1, "check_name": "...", "result": "PASS", "detail": "..."}],
  "sources": [{"name": "LE report", "date": "2026-04-30"}]
}
```
`outcomes` has exactly four entries in the fixed order. Errors: `404 {"detail": "This part is not in the PoC scope."}`.

```python
def build_outcomes(row: dict, checks: list[dict], can_see_prices: bool) -> list[dict]:
    """Four outcomes (PRD A.8, TSD D-07)."""
def get_part(plant: str, material: str, can_see_prices: bool) -> PartResponse:
    """Raises LookupError when the part is not in scope."""
```

Outcome rules (`recommended` is true for the route of `recommendation.route`):

| Route | possible | amount | currency | note |
|---|---|---|---|---|
| REWORK | `rework_possible` | `round(rework_value_kept_eur)` or null | `EUR` | possible: `Minus rework cost: supplier quote needed`; not possible: the `detail` of the first check of the route with result `FAIL` |
| SELL_BACK_CM | `sell_back_possible` | `sell_back_recovery` only when possible, not null and `can_see_prices`; else null | `price-list currency (not stated)` | possible and prices visible: `Lowest price on the CM price list times stock`; possible and not visible: `On the CM price list. Price hidden.` and `price_hidden = true`; possible with null recovery: `On the CM price list. No usable price in the list.`; not possible: `Not on the price list` |
| KEEP_FUTURE_DEMAND | `keep_possible` | `round(keep_value_eur)` when possible else null | `EUR` | possible: `Excess value held`; not possible: the `detail` of the first FAIL check of the route |
| SCRAP | true | `round(scrap_writeoff_eur)` | `EUR` | `Excess value written off` |

#### 6. Implementation steps

1. Repository: one query for facts, recommendation and status:

```sql
SELECT s.plant, s.material, s.material_desc, s.stock_qty, s.excess_value_eur, s.standard_price_local, s.currency,
       s.standard_price_eur, s.procurement_type, s.demand_18m_plant, s.demand_18m_global,
       CAST(s.last_consumption_month AS STRING) AS last_consumption_month, s.x_plant_material_status, s.is_eol,
       s.kpu_description, s.vendor_desc, s.lead_time_days, s.is_assembly, (NOT s.has_sd_row) AS has_data_gap,
       s.bu_disposition, s.bu_route,
       r.recommended_route, r.rule_id, r.reason, r.rework_possible, r.sell_back_possible, r.keep_possible,
       r.rework_value_kept_eur, r.sell_back_recovery, r.keep_value_eur, r.scrap_writeoff_eur, r.bu_agrees,
       w.review_status, w.final_disposition, CAST(w.decided_at AS STRING) AS decided_at, w.recommendation_changed_since_review
FROM {silver}.scope_part s
JOIN {gold}.fact_recommendation r ON r.plant = s.plant AND r.material = s.material
JOIN {gold}.fact_worklist w ON w.plant = s.plant AND w.material = s.material
WHERE s.plant = :plant AND s.material = :material
```
2. Checks query: `SELECT route, check_no, check_name, result, detail FROM {gold}.fact_route_check WHERE plant = :plant AND material = :material ORDER BY check_no` (the service orders routes by the fixed order). Sources query as in v2/F-03.
3. Service builds the response; when `can_see_prices` is false the keys `sell_back_recovery` never leave the service.
4. Router `GET /api/parts/{plant}/{material}` with `plant` pattern `^(8200|2900)$` (else 404) and `material` length 1 to 40.
5. Integration test: 20 sequential calls for `8200|1300-337-01`; the 19th slowest value (p95) must be below 3.0 s.

Constants: `OUTCOME_CURRENCY_PRICE = "price-list currency (not stated)"` in `backend/services/part_service.py`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Not in scope | `8200/DOES-NOT-EXIST` | 404 `This part is not in the PoC scope.` |
| Plant other than 8200, 2900 | `1000` | 404 same message |
| On price list, user without price role | `8200|1173-999-01` | outcome SELL_BACK_CM `amount: null`, `price_hidden: true` |
| No supply-and-demand row | `has_sd_row = false` | `facts.has_data_gap = true` |
| Part decided earlier | `review_status = CHANGED` | `recommendation.final_route` holds `final_disposition` |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/services/test_f04_part.py` · fixtures: `fake_sql_client`, `part_1300_337_01`, `user_me`, `user_price`.

Fixture `part_1300_337_01` (rows returned by the fake): facts as in §5; `recommended_route REWORK`, `rule_id R1`, `reason "Rework: component 1213-418-01 is 55% of the part's standard price; used in 9 other parts that have demand (5 reviewed before by engineers)."`, `rework_possible true`, `sell_back_possible false`, `keep_possible true`, `rework_value_kept_eur 676411.45`, `sell_back_recovery null`, `keep_value_eur 676411.45`, `scrap_writeoff_eur 676411.45`, `bu_agrees true`, `review_status OPEN`; the 8 checks of v1/F-04 AC-F04-6.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F04-1 | Given `part_1300_337_01`, when `get_part("8200","1300-337-01", False)`, then four outcomes in the fixed order with REWORK recommended | `test_f04_ac1_four_outcomes` | fixture | routes `["REWORK","SELL_BACK_CM","KEEP_FUTURE_DEMAND","SCRAP"]`, `recommended` true only for REWORK |
| AC-F04-2 | Same, then amounts and notes | `test_f04_ac2_outcome_money` | fixture | REWORK `676411.0` `EUR` note `Minus rework cost: supplier quote needed`; SELL_BACK_CM `possible false`, `amount null`, note `Not on the price list`; KEEP `676411.0` note `Excess value held`; SCRAP `676411.0` note `Excess value written off` |
| AC-F04-3 | Given the 8 checks, then the response lists them grouped as given | `test_f04_ac3_checks` | fixture | 8 checks; `REWORK` check 3 `detail == "Component 1213-418-01 is 55% of the part's standard price"` |
| AC-F04-4 | Given a part on the price list with `sell_back_recovery = 212325.0` (fixture `part_on_list`), when `can_see_prices` is false, then the amount is null and `price_hidden` true; when true, the amount is `212325.0` | `test_f04_ac4_price_gating` | `part_on_list` | `None`/`True`; `212325.0`/`False`; the JSON of the first call contains no key `sell_back_recovery` |
| AC-F04-5 | Given an empty result, when `get_part`, then `LookupError`; the route returns 404 | `test_f04_ac5_not_found` | `[]` | 404 `This part is not in the PoC scope.` |
| AC-F04-6 | Given `has_sd_row = false`, then `facts.has_data_gap` is true | `test_f04_ac6_data_gap` | row with `has_sd_row false` | `True` |

Integration / evaluation checks (run by a human in dev): `pytest -m integration tests/integration/test_f04_latency.py` prints `p95 < 3.0` and passes (proves EX-v2-2).

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Evidence rows (v2/F-05); decision history (v2/F-06); caching; a rework cost estimate.

**How a human tests it:** 1) Run the unit tests (6 pass). 2) Call `/api/parts/8200/1300-337-01` on dev: REWORK outcome EUR 676,411 and 8 checks. 3) Call the same as an IC user without the price group; `price_hidden` shows only for sell-back parts.

---

### v2/F-05 — Route evidence API (API-05)

| Field | Value |
|---|---|
| Module / layer | `part_review` — routers, services, repositories (TSD §4, §11.1) |
| Type | API |
| Size | M |
| Depends on / related to | v2/F-04 (extends `routers/parts.py`) |
| PRD refs | PRD-001 A.8 (one view per route: rework BOM explosion and where-used, sell back, keep movements, scrap history) |
| TSD refs | §6.1 API-05; §5.2 T-02, T-03, T-04, T-05, T-09, T-10; D-09, D-10, D-23, D-27 |
| Standards applied | BR-09, BR-15, skill:data_engineering §8 |

#### 1. Context
The data behind each route, read on demand when the ME opens a route view.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-04 | v2 | extends | `backend/routers/parts.py` (router with prefix `/api/parts`), `backend/services/part_service.py`, error message `This part is not in the PoC scope.` | To do |
| v2/F-01 | v2 | depends on | `Settings.mb51_window_end` (`"2026-05-01"`), `run_query`, `get_user_context` | To do |
| v1/F-03 | v1 | depends on | `bom_component` (`component_id, component_qty, component_price_local, component_value_local, price_share, has_price, share_rank, is_significant`), `where_used_target` (`target_id, target_desc, target_demand_18m, has_demand, covered_units, covers_stock_all, target_share, reviewed_before, target_rank`) | To do |
| v1/F-02 | v1 | depends on | `cm_price_match` (`cm_row_no, cm_name, unit_price, lead_time_days, is_lowest_price`), `scope_part` (`stock_qty, standard_price_local, currency, demand_18m_plant, demand_18m_global, last_consumption_month, consumption_12m`) | To do |
| v1/F-05 | v1 | depends on | views `fact_keep_movement_month` (`movement_month, plant_scope, issued_qty`), `fact_scrap_request` (`request_id, request_plant, created_date, posting_date, quantity, status, request_total_eur`) | To do |

**Rules carried over from those features:** `unit_price`, `unit_price_raw` and recovery are removed unless `can_see_prices` (BR-09, v2/F-04).

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EO-DISPOSITION-POC/backend/models.py` | add `ReworkEvidence`, `SellBackEvidence`, `KeepEvidence`, `ScrapEvidence` |
| create | `EO-DISPOSITION-POC/backend/repositories/evidence_repository.py` | SQL per route |
| create | `EO-DISPOSITION-POC/backend/services/evidence_service.py` | shaping, month list, price removal |
| modify | `EO-DISPOSITION-POC/backend/routers/parts.py` | add route API-05 |
| create | `EO-DISPOSITION-POC/tests/unit/services/test_f05_evidence.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-02, T-03, T-04, T-01, T-09, T-10, T-05 | as in §2 plus `fact_recommendation.significant_component_id, significant_share, scrap_writeoff_eur` | — | — |

**Joins (this feature):** none; each route reads its own tables by `plant` and `material` (T-04 by `material` only). Counts: components per part from T-02, targets from T-03.

#### 5. Interfaces

**API-05:** `GET /api/parts/{plant}/{material}/evidence/{route}` with `route` one of the four (else `422 {"detail": "Invalid route"}`), `404 {"detail": "This part is not in the PoC scope."}`.

REWORK — query `all_components` (bool, default false), `all_targets` (bool, default false) → 
`{"significant_component_id": str|null, "significant_share": float|null, "part_price_local": float, "currency": str, "stock_qty": float, "components_total": int, "components": [{component_id, component_qty, component_price_local, component_value_local, price_share, has_price, share_rank, is_significant}], "targets_total": int, "targets_with_demand": int, "targets": [{target_id, target_desc, target_demand_18m, has_demand, covered_units, covers_stock_all, target_share, reviewed_before, target_rank}], "share_above_100": bool}`; components ordered `share_rank` ascending with NULL last, then `component_id`; only the first 10 unless `all_components`; targets ordered `target_rank` ascending with NULL last, then `target_share` descending, then `target_id`; only `has_demand` rows unless `all_targets`.

SELL_BACK_CM → `{"on_list": bool, "price_hidden": bool, "currency_note": "price-list currency (not stated)", "stock_qty": float, "rows": [{cm_row_no, cm_name, lead_time_days, is_lowest_price, unit_price?}], "estimated_recovery?": float}`; `unit_price` and `estimated_recovery` appear only when `can_see_prices`; `estimated_recovery = lowest unit_price × stock_qty`, absent when no price parses; `price_hidden = on_list and not can_see_prices`.

KEEP_FUTURE_DEMAND — query `window_months` in `12`, `24` (default 12; else `422 {"detail": "Invalid window_months"}`) →
`{"has_extract": bool, "window_months": int, "months": [{"month": "YYYY-MM-01", "this_plant_qty": float, "other_plants_qty": float}], "totals": {"this_plant": float, "other_plants": float}, "last_consumption_month": str|null, "demand_18m_plant": float, "demand_18m_global": float, "months_of_cover": float|null, "consumption_12m": float|null}`; `months` holds one entry per month of the window, oldest first, zeros filled; the window is the `window_months` months ending with the month of `Settings.mb51_window_end` (inclusive); `has_extract` is true when T-09 has at least one row for the part (any month); when false, `months` is `[]`.

SCRAP → `{"requests": [{request_id, request_plant, created_date, posting_date, quantity, status, request_total_eur}], "writeoff_eur": float, "note": "Request value is the total of the whole request."}`, newest `created_date` first, at most 50.

```python
def month_window(end_month: str, window_months: int) -> list[str]:
    """end_month 'YYYY-MM-01'. Returns window_months month strings 'YYYY-MM-01', oldest first, last equals end_month."""
def get_evidence(plant: str, material: str, route: str, can_see_prices: bool, all_components: bool = False, all_targets: bool = False, window_months: int = 12) -> dict: ...
```

| Input | Output |
|---|---|
| `month_window("2026-05-01", 12)` | `["2025-06-01", …, "2026-05-01"]` (12 items) |
| `month_window("2026-05-01", 24)[0]` | `"2024-06-01"` |

#### 6. Implementation steps

1. Repository SQL (parameters `:plant`, `:material`, `:limit`):
   - components: `SELECT component_id, component_qty, component_price_local, component_value_local, price_share, has_price, share_rank, is_significant FROM {silver}.bom_component WHERE plant = :plant AND material = :material ORDER BY share_rank ASC NULLS LAST, component_id` with `LIMIT :limit` (10 or the total count); count: `SELECT COUNT(*) AS n FROM {silver}.bom_component WHERE plant = :plant AND material = :material`.
   - targets: `SELECT target_id, target_desc, target_demand_18m, has_demand, covered_units, covers_stock_all, target_share, reviewed_before, target_rank FROM {silver}.where_used_target WHERE plant = :plant AND material = :material AND (:all_targets OR has_demand) ORDER BY target_rank ASC NULLS LAST, target_share DESC NULLS LAST, target_id`; counts `COUNT(*)` and `COUNT_IF(has_demand)`.
   - part and recommendation: `SELECT s.stock_qty, s.standard_price_local, s.currency, s.demand_18m_plant, s.demand_18m_global, CAST(s.last_consumption_month AS STRING) AS last_consumption_month, s.consumption_12m, r.significant_component_id, r.significant_share, r.scrap_writeoff_eur, r.months_of_cover FROM {silver}.scope_part s JOIN {gold}.fact_recommendation r ON r.plant = s.plant AND r.material = s.material WHERE s.plant = :plant AND s.material = :material`; zero rows → `LookupError`.
   - sell back: `SELECT cm_row_no, cm_name, unit_price, lead_time_days, is_lowest_price FROM {silver}.cm_price_match WHERE material = :material ORDER BY cm_row_no`.
   - keep: `SELECT CAST(movement_month AS STRING) AS month, plant_scope, issued_qty FROM {gold}.fact_keep_movement_month WHERE plant = :plant AND material = :material`.
   - scrap: `SELECT request_id, request_plant, CAST(created_date AS STRING) AS created_date, CAST(posting_date AS STRING) AS posting_date, quantity, status, request_total_eur FROM {gold}.fact_scrap_request WHERE part_plant = :plant AND material = :material ORDER BY created_date DESC LIMIT 50`.
2. Service: `share_above_100 = significant_share is not None and significant_share > 1.0` (D-23). Keep: sum `issued_qty` per month by `plant_scope` (`THIS_PLANT` → `this_plant_qty`, `OTHER_PLANTS` → `other_plants_qty`), restricted to months inside the window; `totals` are the sums over the window.
3. Price removal: delete `unit_price` from each sell-back row and `estimated_recovery` unless `can_see_prices`.
4. Router: `GET /api/parts/{plant}/{material}/evidence/{route}`; `LookupError` → 404; `ValueError` → 422.

Constants: `COMPONENT_LIMIT = 10`, `SCRAP_LIMIT = 50` in `backend/services/evidence_service.py`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Rework for a non-assembly | part without components | `components: []`, `components_total 0`, `significant_component_id null` |
| Share above 100% | `significant_share = 1.19` | `share_above_100: true` |
| Keep without MB51 rows (955 parts) | no T-09 rows | `has_extract: false`, `months: []`, totals 0 |
| Keep window 24 | `window_months=24` | 24 months, oldest `2024-06-01` |
| Sell back without a parseable price | `unit_price` null | row kept; no `estimated_recovery` |
| Scrap without requests | none | `requests: []`, `writeoff_eur` from T-05 |
| Unknown route | `FOO` | 422 `Invalid route` |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/services/test_f05_evidence.py` · fixtures: `fake_sql_client`, `user_me`, `user_price`.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F05-1 | Given 47 components of `8200|1300-337-01` (rank 1 `1213-418-01` share 0.551 significant, rank 2 `1183-709-01` share 0.209), when REWORK evidence is read without `all_components`, then 10 rows and `components_total == 47` | `test_f05_ac1_components_top_10` | 47 rows | `len(components) == 10`, first `component_id == "1213-418-01"`, `components_total == 47` |
| AC-F05-2 | Given 9 targets with demand and 1 without, when read without `all_targets`, then 9 rows, the first `1210-288-01` rank 1 reviewed before; with `all_targets=true` 10 rows | `test_f05_ac2_targets_filter` | targets of example 2 plus `1272-083-01` demand 0 | `targets_with_demand == 9`, lengths 9 and 10 |
| AC-F05-3 | Given T-09 rows `2026-05-01` THIS_PLANT 3.0 and OTHER_PLANTS 1.0 and `2025-07-01` THIS_PLANT 2.0, when KEEP `window_months=12`, then 12 months, totals 5.0 and 1.0 | `test_f05_ac3_keep_window` | 3 rows | `len(months) == 12`, `totals == {"this_plant": 5.0, "other_plants": 1.0}` |
| AC-F05-4 | Given no T-09 rows, when KEEP, then no extract | `test_f05_ac4_keep_no_extract` | `[]` | `has_extract False`, `months == []` |
| AC-F05-5 | Given two CM rows with prices 10.0 and 12.0 and stock 11, when SELL_BACK_CM without prices, then rows carry no `unit_price`, `price_hidden True`, no `estimated_recovery`; with prices `estimated_recovery == 110.0` | `test_f05_ac5_price_gating` | 2 rows, stock 11.0 | as stated |
| AC-F05-6 | Given `window_months=18`, when called, then `ValueError("Invalid window_months")`; `month_window("2026-05-01", 12)` has first `2025-06-01` | `test_f05_ac6_window_validation` | 18 | `ValueError`; `"2025-06-01"` |
| AC-F05-7 | Given `significant_share = 1.19`, then `share_above_100` is true | `test_f05_ac7_share_above_100` | row | `True` |

Integration / evaluation checks (run by a human in dev): `/api/parts/8200/1300-337-01/evidence/REWORK` returns `components_total 47`, `targets_with_demand 9`; `/evidence/KEEP_FUTURE_DEMAND?window_months=24` for `8200|1300-337-01` has `has_extract true`.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** BOM levels below 1; reading `v_bom`; an API for other parts' evidence; masked user columns.

**How a human tests it:** 1) `pytest tests/unit/services/test_f05_evidence.py` passes 7 tests. 2) Call the four evidence routes for `8200|1300-337-01` on dev. 3) Call SELL_BACK_CM for `8200|1173-999-01` as a non-price user: no `unit_price`.

---

### v2/F-06 — Decision APIs (API-06, API-07)

| Field | Value |
|---|---|
| Module / layer | `decisions` — routers, services, repositories (TSD §4, §11.1) |
| Type | API |
| Size | M |
| Depends on / related to | v2/F-04 |
| PRD refs | PRD-001 FR-006, FR-008, AIR-005, A.1 (accept, change, reject with a comment; separate storage) |
| TSD refs | §6.1 API-06, API-07; §5.2 T-12; D-06, D-12, D-13, D-14, D-25 |
| Standards applied | BR-12, skill:data_engineering §8 |

#### 1. Context
The one write of the product: one appended row per ME action. The recommendation and the decision stay separate rows of information (BR-12).

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-01 | v2 | depends on | `run_query`, `Settings.table`, `get_user_context`, `UserContext.can_decide`, `UserContext.email` | To do |
| v2/F-04 | v2 | related | `backend/routers/parts.py` pattern; `fact_recommendation.recommended_route, reason` read by the same table name | To do |
| v1/F-04 | v1 | depends on | `where_used_target.has_demand` for the candidate check | To do |

**Rules carried over from those features:** none beyond the set rules.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EO-DISPOSITION-POC/backend/models.py` | add `DecisionIn`, `DecisionSaved`, `DecisionHistoryItem`, `DecisionHistory` |
| create | `EO-DISPOSITION-POC/backend/repositories/decision_repository.py` | SQL |
| create | `EO-DISPOSITION-POC/backend/services/decision_service.py` | validation and mapping |
| create | `EO-DISPOSITION-POC/backend/routers/decisions.py` | API-06, API-07 |
| modify | `EO-DISPOSITION-POC/backend/main.py` | register `decisions.router` |
| create | `EO-DISPOSITION-POC/tests/unit/services/test_f06_decisions.py` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| T-12 `disposition_decision` | `decision_id, plant, material, recommended_disposition, me_decision, final_disposition, selected_candidate_pn, decision_comments, decided_by, decided_at` | all 11 columns | `INSERT INTO` (append) |
| T-05 `fact_recommendation` | `recommended_route, reason` | — | — |
| T-03 `where_used_target` | `target_id, has_demand` | — | — |

**Joins (this feature):** none (separate point reads).

#### 5. Interfaces

**API-06:** `POST /api/parts/{plant}/{material}/decisions` — body `{"me_decision": "ACCEPTED"|"MODIFIED"|"REJECTED", "final_route": ChoiceRoute|null, "selected_candidate_pn": str|null, "comment": str|null, "seen_recommended_route": Route}` → `201 {"decision_id": str, "review_status": "ACCEPTED"|"CHANGED"|"REJECTED", "decided_at": ISO UTC string}`.

Validation (all violations `422 {"detail": "<message>"}` unless stated):

| Rule | Message |
|---|---|
| user without `can_decide` → 403 | `Only Manufacturing Engineers can save a decision.` |
| part not in T-05 → 404 | `This part is not in the PoC scope.` |
| `seen_recommended_route` ≠ T-05 route → 409 | `The recommendation changed since you opened this part. Reload the part and review it again.` |
| `ACCEPTED` with `final_route` not null and not equal to the recommended route | `Accepting keeps the recommended route.` |
| `MODIFIED` without `final_route`, or `final_route` equal to the recommended route | `Pick a route that differs from the recommendation.` |
| `MODIFIED` or `REJECTED` with comment shorter than 3 or longer than 1000 characters after trimming | `Add a comment of 3 to 1,000 characters.` |
| `ACCEPTED` with comment longer than 1000 characters | `Add a comment of 3 to 1,000 characters.` |
| `REJECTED` with `final_route` not null | `A rejection has no replacement route.` |
| `selected_candidate_pn` not null and final route is not `REWORK` | `A rework target needs the route Rework.` |
| `selected_candidate_pn` not a target of this part with demand | `Pick a rework target that has demand.` |

Stored values: `final_disposition` = recommended route for ACCEPTED, `final_route` for MODIFIED, NULL for REJECTED; `decided_by` = the email of the user; `decided_at` = `current_timestamp()` (UTC); `decision_id` = `str(uuid.uuid4())`; `recommended_disposition` and `recommendation_reason` copied from T-05.

**API-07:** `GET /api/parts/{plant}/{material}/decisions` → `200 {"items": [{"decision_id", "decided_at", "decided_by", "me_decision", "recommended_route", "final_route", "selected_candidate_pn", "comment"}]}`, newest first, at most 50; empty list when none.

```python
STATUS_OF = {"ACCEPTED": "ACCEPTED", "MODIFIED": "CHANGED", "REJECTED": "REJECTED"}
def save_decision(plant: str, material: str, payload: DecisionIn, user: UserContext) -> DecisionSaved: ...
def list_decisions(plant: str, material: str) -> DecisionHistory: ...
```

#### 6. Implementation steps

1. Repository: `get_recommendation(plant, material) -> dict | None` (`SELECT recommended_route, reason FROM {gold}.fact_recommendation WHERE plant = :plant AND material = :material`); `is_target_with_demand(plant, material, target_id) -> bool` (`SELECT COUNT(*) AS n FROM {silver}.where_used_target WHERE plant = :plant AND material = :material AND target_id = :target_id AND has_demand`); `insert_decision(row: dict) -> None`:

```sql
INSERT INTO {poc}.disposition_decision
  (decision_id, plant, material, recommended_disposition, recommendation_reason, me_decision,
   final_disposition, selected_candidate_pn, decision_comments, decided_by, decided_at)
VALUES (:decision_id, :plant, :material, :recommended_disposition, :recommendation_reason, :me_decision,
        :final_disposition, :selected_candidate_pn, :decision_comments, :decided_by, current_timestamp())
```
`read_decided_at(decision_id) -> str` (`SELECT CAST(decided_at AS STRING) AS decided_at FROM {poc}.disposition_decision WHERE decision_id = :decision_id`); `list_rows(plant, material)` (`SELECT decision_id, CAST(decided_at AS STRING) AS decided_at, decided_by, me_decision, recommended_disposition, final_disposition, selected_candidate_pn, decision_comments FROM {poc}.disposition_decision WHERE plant = :plant AND material = :material ORDER BY decided_at DESC, decision_id DESC LIMIT 50`).
2. Service `save_decision` follows the validation table in the order of its rows; comment is stored trimmed, or NULL when empty.
3. The repository never issues `UPDATE`, `DELETE` or `MERGE` on T-12 (checked by test AC-F06-7).
4. Router: `PermissionError` → 403; `LookupError` → 404; `ValueError` → 422; a class `StaleRecommendation(Exception)` → 409.

Constants: `COMMENT_MIN = 3`, `COMMENT_MAX = 1000`, `HISTORY_LIMIT = 50` in `backend/services/decision_service.py`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| IC user posts | `can_decide` false | 403, nothing written |
| Stale page | `seen_recommended_route "SCRAP"`, T-05 says `REWORK` | 409, nothing written |
| Accept without comment | `{"me_decision":"ACCEPTED","comment":null,…}` | 201, `decision_comments` NULL |
| Change without comment | `MODIFIED`, `comment "  "` | 422 `Add a comment of 3 to 1,000 characters.` |
| Change to vendor sell back | `MODIFIED`, `final_route "SELL_BACK_VENDOR"` | 201, `final_disposition SELL_BACK_VENDOR` |
| Rework target without demand | `1272-083-01` on `1240-730-01` | 422 `Pick a rework target that has demand.` |
| Two decisions on one part | second POST | second row appended; the first stays |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/tests/unit/services/test_f06_decisions.py` · fixtures: `fake_sql_client`, `user_me`, `user_ic`.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F06-1 | Given T-05 `REWORK` for `8200|1300-337-01` and body `{"me_decision":"ACCEPTED","final_route":null,"selected_candidate_pn":"1210-288-01","comment":"Matches the rework list","seen_recommended_route":"REWORK"}` with `1210-288-01` a target with demand, when `save_decision`, then one INSERT with `me_decision ACCEPTED`, `final_disposition REWORK`, `decided_by me.test@example.com` | `test_f06_ac1_accept` | as stated | `review_status == "ACCEPTED"`; params as stated |
| AC-F06-2 | Given the body `{"me_decision":"MODIFIED","final_route":"SCRAP","selected_candidate_pn":null,"comment":"Supplier quote too high","seen_recommended_route":"REWORK"}`, then status CHANGED and `final_disposition SCRAP` | `test_f06_ac2_change` | as stated | `review_status == "CHANGED"` |
| AC-F06-3 | Given `REJECTED` with comment `no`, then 422 | `test_f06_ac3_reject_needs_comment` | `"no"` | `Add a comment of 3 to 1,000 characters.` |
| AC-F06-4 | Given `seen_recommended_route "SCRAP"` and T-05 `REWORK`, then 409 and no INSERT | `test_f06_ac4_stale` | as stated | 409; `fake_sql_client` has no INSERT |
| AC-F06-5 | Given `user_ic`, then 403 and no INSERT | `test_f06_ac5_ic_denied` | `user_ic` | `Only Manufacturing Engineers can save a decision.` |
| AC-F06-6 | Given three rows in T-12 for the part, when `list_decisions`, then newest first and `final_route` mapped | `test_f06_ac6_history_order` | rows at `2026-12-10T08:00:00`, `2026-12-10T09:00:00`, `2026-12-10T10:00:00` | first `decided_at == "2026-12-10T10:00:00"` |
| AC-F06-7 | Given the repository source, when the module text is read, then it contains no `UPDATE `, `DELETE ` or `MERGE ` | `test_f06_ac7_append_only` | `decision_repository.py` | none found |
| AC-F06-8 | Given `selected_candidate_pn "1272-083-01"` (demand 0) on `8200|1240-730-01`, then 422 | `test_f06_ac8_candidate_needs_demand` | count 0 | `Pick a rework target that has demand.` |

Integration / evaluation checks (run by a human in dev): post one decision for a part agreed with the product owner; T-12 has one row; `fact_worklist` shows the new status; the row stays after the check (the PoC has no delete).

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Update, delete or undo of a decision; GPM approval; notifications; execution status; writing to any table other than T-12.

**How a human tests it:** 1) `pytest tests/unit/services/test_f06_decisions.py` passes 8 tests. 2) Post an acceptance with `curl` as an ME. 3) `SELECT * FROM sandbox_others.eo_disposition_poc.disposition_decision` shows the row.

---

### v2/F-07 — Worklist screen (SCR-01)

| Field | Value |
|---|---|
| Module / layer | `worklist` — frontend (TSD §4) |
| Type | app page |
| Size | M |
| Depends on / related to | v2/F-02, v2/F-03 |
| PRD refs | PRD-001 FR-002, FR-009, A.8 Worklist |
| TSD refs | §4 Screens SCR-01; §6.1 API-02, API-03 |
| Standards applied | skill:ui_ux_design §3 to §9 (list and overview archetypes, states, copy) |

#### 1. Context
The start page: how much value is at risk, how it splits over the four routes, and the list of parts to review.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-02 | v2 | depends on | `src/api.ts` `getJson<T>`; `src/types.ts` `ROUTES`, `ROUTE_LABELS`, `STATUS_LABELS`, `formatEur`, `formatQty`; components `Chip`, `Skeleton`; route `/` placeholder in `App.tsx` | To do |
| v2/F-03 | v2 | depends on | API-02 `GET /api/worklist/summary` and API-03 `GET /api/worklist` with the fields of v2/F-03 §5 | To do |

**Rules carried over from those features:** route order Rework, Sell back to CM, Keep for future demand, Scrap; `bu_agrees` can be `null`.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EO-DISPOSITION-POC/frontend/src/types.ts` | add `WorklistSummary`, `WorklistItem`, `WorklistPage` types |
| create | `EO-DISPOSITION-POC/frontend/src/pages/WorklistPage.tsx` | page |
| create | `EO-DISPOSITION-POC/frontend/src/components/RouteSummary.tsx` | summary cards and bar chart |
| create | `EO-DISPOSITION-POC/frontend/src/components/WorklistTable.tsx` | table |
| modify | `EO-DISPOSITION-POC/frontend/src/App.tsx` | route `/` renders `WorklistPage` |
| create | `EO-DISPOSITION-POC/frontend/src/pages/WorklistPage.test.tsx` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| none (HTTP only) | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

URL state: the page reads and writes the query parameters `plant`, `route`, `status`, `q`, `sort`, `dir`, `page`; changing a filter resets `page` to 1.

Layout (desktop, 1440 px): page title `Risk inventory worklist`; row 1 summary: card `Excess value at risk` (`formatEur(excess_eur_total)` and `<parts_total> parts`), four route cards in the fixed order (route label, `<parts> parts`, `formatEur(excess_eur)`), card `Reviewed` (`<reviewed_parts> of <parts_total> parts`); a horizontal bar chart `Excess value by recommended route` next to the cards (bar length proportional to `excess_eur`, route label and `formatEur` at the bar's end). Clicking a route card or a bar sets `route=<route>`; clicking the active one clears `route`; the active card has a 2 px `--asm-blue` outline and `aria-pressed="true"`. Row 2: filters `Plant` (select: `All plants`, `8200`, `2900`), `Route` (select: `All routes` and the four labels), `Status` (select: `All statuses`, `Open`, `Accepted`, `Changed`, `Rejected`), search input `Search part or description`, button `Clear filters` (ghost, shown only when a filter is active). Row 3: table.

Table columns (left to right): `Plant`, `Part` (sortable, mono font), `Description` (truncated, `title` shows full text), `Stock` (sortable, right), `Excess value (EUR)` (sortable, right, default sort descending), `Recommended` (chip with the route label; a `Demand data missing` warn chip when `has_data_gap`), `Possible routes` (four small marks in the fixed order; a possible route is a filled mark with the label as `title`, an impossible one an outlined mark; each mark also has a text letter `R`, `S`, `K`, `X` for Rework, Sell back, Keep, Scrap), `BU label` (text plus chip `Agrees` ok, `Differs` warn, or `Not decided` mute from `bu_agrees` true, false, null), `Status` (chip: Open mute, Accepted ok, Changed warn, Rejected err). Whole row is a link to `/parts/{plant}/{material}`; hover `--asm-mist`; 50 rows per page; pager `Previous`, `Page n of m`, `Next`.

Under the summary a collapsed section `Data dates` lists `sources` as `name` and `formatDate(date)`.

Texts: loading → `Skeleton rows=8`; empty → `No parts match these filters.` and button `Clear filters`; error → `The worklist could not be loaded. Try again.` and button `Try again`; 403 → `AccessDenied`.

#### 6. Implementation steps

1. Add types to `types.ts` exactly as the JSON fields of v2/F-03 §5.
2. `WorklistPage` fetches `/api/worklist/summary` once and `/api/worklist?...` on every URL-state change, in parallel on first load; stale responses are ignored (compare a request counter).
3. `RouteSummary({ summary, activeRoute, onSelect })`: renders the cards and the bars; bars use Tailwind width classes through inline `style={{ width: pct + "%" }}` with `pct = excess_eur / max(excess_eur of the four routes) * 100`, minimum 2 when `excess_eur > 0`.
4. `WorklistTable({ items, sort, dir, onSort })`: header buttons toggle `dir` when the same column is clicked, else set `dir = desc` for `stock` and `excess`, `asc` for `part`.
5. Search input is debounced 300 ms.
6. Row `onClick` and `Enter` navigate with `useNavigate`.

Constants: `PAGE_SIZE = 50`, `SEARCH_DEBOUNCE_MS = 300` in `WorklistPage.tsx`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Route with 0 parts | `SELL_BACK_CM parts 0` | card shows `0 parts` and `EUR 0`; still clickable |
| Long description | 60 characters | truncated with ellipsis |
| `bu_agrees` null | BU label `Pending Review` | chip `Not decided` |
| API 503 | warehouse down | error text with `Try again` |
| Page beyond end | `page=99` | the page resets to 1 |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/frontend/src/pages/WorklistPage.test.tsx` · fixtures: mocked `getJson`; summary `{parts_total: 963, excess_eur_total: 43456747, reviewed_parts: 0, routes: [{REWORK,16,1877786},{SELL_BACK_CM,30,1371405},{KEEP_FUTURE_DEMAND,369,15832114},{SCRAP,548,24375442}], sources: [{name:"LE report",date:"2026-04-30"}]}`; items: `8200|1300-337-01` (REWORK, 676411.45, BU `Rework`, agrees true, OPEN) and `8200|1239-158-01` (SCRAP, 594145.62, BU `Sell to CM`, agrees false, OPEN).

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F07-1 | Given the fixture, when the page renders, then the cards show the totals | `WorklistPage: summary cards` | summary | `EUR 43,456,747`, `963 parts`, `Rework`, `16 parts`, `0 of 963 parts` |
| AC-F07-2 | Given the page, when the user clicks the card `Rework`, then the request URL has `route=REWORK` and the card has `aria-pressed=true`; clicking again removes `route` | `WorklistPage: route filter toggles` | click twice | URL contains then lacks `route=REWORK` |
| AC-F07-3 | Given the items, then row 1 shows `1300-337-01`, chip `Agrees`, status `Open`; row 2 shows chip `Differs` | `WorklistPage: rows` | items | texts present |
| AC-F07-4 | Given the click on header `Stock`, then the request has `sort=stock&dir=desc` | `WorklistPage: sort` | click | query string as stated |
| AC-F07-5 | Given `items: []`, then `No parts match these filters.` and `Clear filters` | `WorklistPage: empty` | `{total:0,items:[]}` | texts present |
| AC-F07-6 | Given a click on row 1, then the location is `/parts/8200/1300-337-01` | `WorklistPage: row opens part` | click | path as stated |
| AC-F07-7 | Given an API error 503, then `The worklist could not be loaded. Try again.` | `WorklistPage: error` | 503 | text present |

Integration / evaluation checks (run by a human in dev): open `/`; the cards show 16, 30, 369, 548 parts; click `Scrap`; the list shows 548 parts; open the first row.

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Prices; bulk actions; export; a chart library; tablet layout; saved filters.

**How a human tests it:** 1) `npm run test` passes the 7 tests of this file. 2) Open `/` in dev and compare the cards with `fact_worklist`. 3) Click `Rework`, then `Rework` again; the list returns to 963 parts.

---

### v2/F-08 — Part review screen (SCR-02)

| Field | Value |
|---|---|
| Module / layer | `part_review` — frontend (TSD §4) |
| Type | app page |
| Size | M |
| Depends on / related to | v2/F-02, v2/F-04, v2/F-05, v2/F-06 |
| PRD refs | PRD-001 FR-003 to FR-006, FR-008, AIR-005, A.8 Part review |
| TSD refs | §4 Screens SCR-02; §6.1 API-04 to API-07; D-05, D-08, D-09, D-13, D-23 |
| Standards applied | skill:ui_ux_design §3 to §9 (review / approve archetype, states, copy) |

#### 1. Context
The part page: the recommendation with its reasons, the money outcome of each route, the key facts, the analysis behind every route, and the decision panel with history.

#### 2. Related features — context from earlier work

| Feature | Set | Relationship | What it built that this feature uses (exact names) | Status |
|---|---|---|---|---|
| v2/F-02 | v2 | depends on | `getJson`, `postJson`, `ApiError`, `ROUTES`, `ROUTE_LABELS`, `STATUS_LABELS`, `formatEur`, `formatQty`, `formatDate`, `formatMonth`, `Chip`, `Skeleton`, `AccessDenied`, `Me` | To do |
| v2/F-04 | v2 | depends on | API-04 response `{facts, recommendation, outcomes, checks, sources}` (v2/F-04 §5) | To do |
| v2/F-05 | v2 | depends on | API-05 bodies for the four routes (v2/F-05 §5) | To do |
| v2/F-06 | v2 | depends on | API-06 body and errors (v2/F-06 §5), API-07 items | To do |

**Rules carried over from those features:** 409 detail is `The recommendation changed since you opened this part. Reload the part and review it again.`; comment 3 to 1,000 characters for change and reject.

#### 3. Files

| Action | Path | Purpose |
|---|---|---|
| modify | `EO-DISPOSITION-POC/frontend/src/types.ts` | add `PartResponse`, `Outcome`, `Check`, evidence types, `DecisionHistoryItem`, `DecisionIn` |
| create | `EO-DISPOSITION-POC/frontend/src/pages/PartReviewPage.tsx` | page |
| create | `EO-DISPOSITION-POC/frontend/src/components/OutcomeCards.tsx` | four outcome cards |
| create | `EO-DISPOSITION-POC/frontend/src/components/RouteAnalysis.tsx` | tabs, checks, evidence tables |
| create | `EO-DISPOSITION-POC/frontend/src/components/DecisionPanel.tsx` | decision form and history |
| modify | `EO-DISPOSITION-POC/frontend/src/App.tsx` | route `/parts/:plant/:material` renders `PartReviewPage` |
| create | `EO-DISPOSITION-POC/frontend/src/pages/PartReviewPage.test.tsx` | tests |

No other files may be created or changed.

#### 4. Data

| Table (TSD §5.2 ID) | Columns read | Columns written | Write mode |
|---|---|---|---|
| none (HTTP only) | — | — | — |

**Joins (this feature):** none.

#### 5. Interfaces

Layout (desktop 1440 px, content area two columns: main 2/3, decision panel 1/3 sticky below the header):

Main column, top to bottom:
1. Breadcrumb `Worklist` (link) `/` `<plant> <material>`; title `<material>` in mono font, then `material_desc`; chips: status (`STATUS_LABELS`), `Demand data missing` (warn, only when `has_data_gap`).
2. Recommendation card: heading `Recommendation: <route label>` and the rule line `Rule <rule_id>`; the `reason` text; a line `BU label: <bu_disposition>` with chip `Agrees` ok, `Differs` warn or `Not decided` mute; when `recommendation_changed_since_review` a warn chip `Recommendation changed since the review`. The BU label is shown for comparison only (text under the line: `Comparison only. The BU label is not used by the rules.`).
3. Outcome cards (`OutcomeCards`), four buttons in the fixed order, each: route label, `Recommended` chip on the recommended one, the money line, the `note`; money line = `formatEur(amount)` for currency `EUR`; for the price-list currency: `<amount to 2 decimals> (price-list currency not stated)`; when `price_hidden`: `Price hidden`; when `amount` is null and not possible: `Not possible`. Clicking a card selects the same-named analysis tab (`aria-pressed`). Rework money line adds the text `minus rework cost: supplier quote needed`.
4. Key facts grid (three columns, label and value): `Stock` (`formatQty`), `Excess value` (`formatEur`), `Standard price` (`<local> <currency>` and `formatEur(standard_price_eur)` shown as two values), `Procurement type` (`F` shows `F, bought in`; `E` shows `E, made in-house`), `Demand, this plant` and `Demand, all plants` (18 months), `Last consumption` (`formatMonth`, or `No consumption recorded`), `Cross-plant status`, `End-of-life` (`Yes`/`No`), `KPU`, `Supplier`, `Lead time` (`<n> days`). Under the grid the line `Data dates` with each `sources` entry (`name formatDate(date)`), one per line in a collapsed section.
5. Route analysis (`RouteAnalysis`): tab strip of the four routes (the selected one underlined); for the selected route: (a) the checks of that route from API-04 as a list, each with an icon and word `Passed`, `Failed` or `Not reached` plus `check_name` and `detail`; (b) the evidence loaded from API-05 when the tab is opened (cached per route and per option):
   - Rework: table `Direct components (BOM level 1)` columns `Component`, `Quantity`, `Price (<currency>)`, `Value`, `Share of part price` (percent, one decimal), with the significant row highlighted (`--asm-mist` background and chip `Significant`), 10 rows and button `Show all <components_total> components` (second request with `all_components=true`; label becomes `Show top 10`); note line when `share_above_100`: `Above 100%: the part price is lower than its components.`; below it table `Other parts that use <significant_component_id>` with a switch `With demand` (default) / `All` (`all_targets=true`), columns `Part`, `Description`, `Demand 18 months`, `Covers our stock` (`All <stock>` when `covers_stock_all`, `<covered_units> of <stock> units` when demand > 0, `No demand` otherwise), `Share of its price`, `Reviewed before` (chip); sentence `<targets_with_demand> of <targets_total> parts have demand`.
   - Sell back to CM: `on_list` false → `Not on the CM price list.`; true → table `Master pricing list rows` columns `CM`, `Lead time`, and `Unit price` and `Estimated recovery` when present; when `price_hidden`: `On the CM price list. Price hidden: contract prices are visible to Procurement and approved users.`; line `Amounts are in the price-list currency (not stated).`
   - Keep for future demand: `has_extract` false → `No goods-movement extract for this part.`; true → toggle `12 months` (default) / `24 months`; table with one row per month: `Month`, `This plant`, `Other plants`; totals row; below: `Last consumption`, `Demand this plant`, `Demand all plants`, and `Stock lasts <months_of_cover, one decimal> months at the recent rate` or `Stock cover is not available: no consumption in the last 12 months.`
   - Scrap: table `Earlier scrap requests` columns `Request`, `Plant`, `Date` (`created_date`), `Quantity`, `Status`, `Request value (EUR)`; empty → `No earlier scrap request for this part.`; line `Value written off if scrapped: <formatEur(writeoff_eur)>.`; the note of the API.
6. Decision panel (`DecisionPanel`, right column): heading `Your decision`; three radio options `Accept recommendation`, `Change route`, `Reject recommendation`; `Change route` shows a select `New route` with the four routes except the recommended one plus `Sell back to vendor`, and, when the new route is Rework, a select `Rework target` listing the targets with demand from API-05 (empty option `No target picked`); textarea `Comment` with counter `n / 1000`; helper text `Required for change and reject.`; primary button `Save decision` (disabled until a valid option and, for change and reject, a comment of 3 to 1,000 characters); after saving, toast `Decision saved` and the history reloads. Under the form `Decision history` lists API-07 items: `formatDate`/time in `Asia/Singapore` (`DD MMM YYYY HH:mm`), `decided_by`, status chip, `recommended_route` → `final_route` labels, the comment. Empty history: `No decision saved for this part yet.` For a user with `can_decide` false the form is replaced by `Only Manufacturing Engineers can save a decision.` and the history stays visible.
   - 409: error banner with the 409 detail and button `Reload part` that refetches API-04.
   - 422: error text under the textarea with the `detail`.

States: loading → `Skeleton`; 404 → page text `This part is not in the PoC scope.` with link `Back to worklist`; 503 → `The part could not be loaded. Try again.`; evidence error → inline `This analysis could not be loaded. Try again.` with button `Try again`.

Initial tab: the recommended route.

#### 6. Implementation steps

1. Add the types of §3 to `types.ts` with the field names of the API responses.
2. `PartReviewPage` reads `plant` and `material` from the URL, fetches API-04 and API-07 in parallel, and passes `me` (from the context of `App`) to `DecisionPanel`.
3. `RouteAnalysis` fetches `/api/parts/{plant}/{material}/evidence/{route}` (with the query options) on tab open and on option change; results are cached in a `Map` keyed by `route|options`.
4. `DecisionPanel` builds `DecisionIn` exactly: accept → `{me_decision: "ACCEPTED", final_route: null, selected_candidate_pn: <target or null when route is REWORK>, comment, seen_recommended_route}`; change → `{me_decision: "MODIFIED", final_route, selected_candidate_pn, comment, seen_recommended_route}`; reject → `{me_decision: "REJECTED", final_route: null, selected_candidate_pn: null, comment, seen_recommended_route}`.
5. After a 201 the page refetches API-04 and API-07.
6. Keyboard: `Ctrl+Enter` in the comment field saves when the form is valid.

Constants: `COMMENT_MIN = 3`, `COMMENT_MAX = 1000`, `COMPONENT_PREVIEW = 10` in `DecisionPanel.tsx` and `RouteAnalysis.tsx`.

#### 7. Edge cases and errors

| Case | Input | Expected behaviour |
|---|---|---|
| Part not in scope | 404 | text and link of §5 |
| IC user | `can_decide` false | form replaced by the text; history visible |
| Stale recommendation | 409 | banner and `Reload part` |
| Comment too short | `no` | button disabled; helper text stays |
| No goods-movement extract | `has_extract false` | text of §5 |
| Sell back price hidden | `price_hidden true` | text of §5; no price anywhere |
| Share above 100% | `share_above_100 true` | note under the component table |
| Rework target list empty | no target with demand | the select shows only `No target picked` |

#### 8. Acceptance criteria and tests

Test file: `EO-DISPOSITION-POC/frontend/src/pages/PartReviewPage.test.tsx` · fixtures: mocked `getJson` and `postJson`; API-04 body of `8200|1300-337-01` (v2/F-04 §5 and AC fixture) with outcomes REWORK `676411` EUR, SELL_BACK_CM not possible, KEEP `676411` EUR, SCRAP `676411` EUR; REWORK evidence with 10 components of 47 and 9 targets with demand.

| AC ID | Given / When / Then | Test name | Fixture data | Expected |
|---|---|---|---|---|
| AC-F08-1 | Given the fixture, when the page renders, then title, recommendation and the four outcome cards show | `PartReviewPage: header and outcomes` | API-04 | `1300-337-01`, `Recommendation: Rework`, `Rule R1`, `EUR 676,411`, `Not on the price list`, chip `Recommended` once |
| AC-F08-2 | Given the Rework tab, then the checks show `Passed` four times for Rework and the component table highlights `1213-418-01` with chip `Significant` and share `55.1%` | `PartReviewPage: rework analysis` | evidence | texts present |
| AC-F08-3 | Given `components_total 47`, when the user clicks `Show all 47 components`, then a request with `all_components=true` is made | `PartReviewPage: show all components` | click | request path contains `all_components=true` |
| AC-F08-4 | Given the Keep tab with `has_extract false`, then `No goods-movement extract for this part.` | `PartReviewPage: keep without extract` | evidence | text present |
| AC-F08-5 | Given the option `Accept recommendation` and comment empty, then `Save decision` is enabled; given `Reject recommendation` and comment empty, then it is disabled | `DecisionPanel: validation` | clicks | enabled; disabled |
| AC-F08-6 | Given `Change route` to `Scrap` with comment `Supplier quote too high`, when saved, then `postJson` is called with `{"me_decision":"MODIFIED","final_route":"SCRAP","selected_candidate_pn":null,"comment":"Supplier quote too high","seen_recommended_route":"REWORK"}` and the toast `Decision saved` shows | `DecisionPanel: change saved` | form | body as stated |
| AC-F08-7 | Given 409 from API-06, then the banner shows the 409 detail and `Reload part` | `DecisionPanel: stale` | 409 | text present |
| AC-F08-8 | Given `me.can_decide = false`, then the form is replaced by `Only Manufacturing Engineers can save a decision.` | `DecisionPanel: read only` | IC | text present; no `Save decision` button |
| AC-F08-9 | Given 404 from API-04, then `This part is not in the PoC scope.` and `Back to worklist` | `PartReviewPage: not found` | 404 | texts present |

Integration / evaluation checks (run by a human in dev): open `8200|1300-337-01`; facts and recommendation show within 5 seconds (stopwatch); open all four tabs; save an acceptance; the history shows the row; the worklist shows `Accepted` (EX-v2-4, EX-v2-5).

#### 9. Build-ready checklist (Planner self-check)

- [x] Every related feature (this set or earlier sets) is listed in §2 with the exact names this feature uses
- [x] Every path, table, column, API, agent and config key exists in the TSD, in §2, or earlier in this feature
- [x] Every join is written out in §4 (tables, type, condition, filters, expected result)
- [x] Every step is exact; SQL given for non-trivial logic; all constants have values
- [x] Every acceptance criterion has a test with literal fixture data and expected output
- [x] Edge cases cover empty, invalid, not-found and permission cases where relevant
- [x] No open words (e.g., such as, appropriate, as needed, TBD, etc., choose, decide)

**Out of scope for this feature:** Editing or deleting a decision; rework cost entry; GPM approval; print or export; tablet layout; a chart for movements.

**How a human tests it:** 1) `npm run test` passes the 9 tests of this file. 2) Open `/parts/8200/1300-337-01` in dev as an ME in `eo_poc_me`. 3) Accept the recommendation with the comment `Matches the rework list`; the history and the worklist update.

---

## 5. Change log

| Date | Change | Features | Source (PRD / CR) | Approved by |
|---|---|---|---|---|
| 2026-12-09 | Initial set | all | PRD-001 v3.1 | |
