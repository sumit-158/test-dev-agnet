"""v2/F-04: GET /api/parts/{plant}/{material}."""

import threading

import pytest
from fastapi.testclient import TestClient

from backend import main
from backend.repositories import part_repository, sql_client
from backend.services import access_service
from backend.services.part_service import OUTCOME_CURRENCY_PRICE, build_outcomes, get_part

NOT_IN_SCOPE = {"detail": "This part is not in the PoC scope."}
READ_ERROR = {"detail": "The data could not be read. Try again."}
ME_HEADERS = {"X-Forwarded-Email": "me.test@example.com"}
URL = "/api/parts/8200/1300-337-01"
SCOPE_PART = "sandbox_others.eo_disposition_silver.scope_part"
GOLD = "sandbox_others.eo_disposition_gold"

# Texts that occur in exactly one of the three statements.
PART_SQL = "AS has_data_gap"
CHECKS_SQL = "fact_route_check"
SOURCES_SQL = "dim_source_date"

SOURCES = [{"name": "BOM", "date": "2026-11-02"}, {"name": "LE report", "date": "2026-04-30"}]


def make_check(route: str, check_no: int, check_name: str, result: str, detail: str | None) -> dict:
    return {
        "route": route,
        "check_no": check_no,
        "check_name": check_name,
        "result": result,
        "detail": detail,
    }


@pytest.fixture
def part_1300_337_01() -> dict:
    """Golden example 2: the part row and its eight checks, as the statements return them."""
    row = {
        "plant": "8200",
        "material": "1300-337-01",
        "material_desc": "INSTL-GP 2HCL/3ETCH/1DEP/2DOP",
        "stock_qty": 7.0,
        "excess_value_eur": 676411.45,
        "standard_price_local": 144308.19,
        "currency": "SGD",
        "standard_price_eur": 96643.0,
        "procurement_type": "F",
        "demand_18m_plant": 0.0,
        "demand_18m_global": 0.0,
        "last_consumption_month": "2025-01-01",
        "x_plant_material_status": "Eval (design)",
        "is_eol": False,
        "kpu_description": "EPI",
        "vendor_desc": "ICHOR SYSTEMS SINGAPORE PTE LTD",
        "lead_time_days": 56.0,
        "is_assembly": True,
        "has_data_gap": False,
        "bu_disposition": "Rework",
        "bu_route": "REWORK",
        "recommended_route": "REWORK",
        "rule_id": "R1",
        "reason": "Rework: component 1213-418-01 is 55% of the part's standard price; used in 9 other "
        "parts that have demand (5 reviewed before by engineers).",
        "rework_possible": True,
        "sell_back_possible": False,
        "keep_possible": True,
        "rework_value_kept_eur": 676411.45,
        "sell_back_recovery": None,
        "keep_value_eur": 676411.45,
        "scrap_writeoff_eur": 676411.45,
        "bu_agrees": True,
        "review_status": "OPEN",
        "final_disposition": None,
        "decided_at": None,
        "recommendation_changed_since_review": False,
    }
    # In the order of the statement: by check number, the routes mixed.
    checks = [
        make_check(
            "KEEP_FUTURE_DEMAND",
            1,
            "Consumed in the 24 months before 2026-05-01 (May 2024 to April 2026) at this plant",
            "PASS",
            "Last consumption Jan 2025",
        ),
        make_check(
            "REWORK",
            1,
            "Description contains ASSY or INSTL",
            "PASS",
            "Description: INSTL-GP 2HCL/3ETCH/1DEP/2DOP",
        ),
        make_check("SCRAP", 1, "No other route applies", "FAIL", "Route Rework applies first"),
        make_check(
            "SELL_BACK_CM", 1, "The part is on the CM price list", "FAIL", "Not on the price list"
        ),
        make_check(
            "KEEP_FUTURE_DEMAND",
            2,
            "Not end-of-life in Teamcenter",
            "PASS",
            "Not on the Teamcenter end-of-life list",
        ),
        make_check(
            "REWORK",
            2,
            "Direct components and the part's standard price are known",
            "PASS",
            "47 direct components (BOM level 1)",
        ),
        make_check(
            "REWORK",
            3,
            "One component clearly dominates the part's price (at least 40% and 1.4 times the next)",
            "PASS",
            "Component 1213-418-01 is 55% of the part's standard price",
        ),
        make_check(
            "REWORK",
            4,
            "Another part uses that component and has demand",
            "PASS",
            "9 other parts use it and have demand",
        ),
    ]
    return {"row": row, "checks": checks}


@pytest.fixture
def part_on_list(part_1300_337_01) -> dict:
    """A part on the CM price list, for which sell back is the only route that applies."""
    row = {
        **part_1300_337_01["row"],
        "material": "1173-999-01",
        "is_assembly": False,
        "recommended_route": "SELL_BACK_CM",
        "rule_id": "R2",
        "reason": "Sell back to CM: the part is on the CM price list; the ME or buyer still "
        "confirms with the CM.",
        "rework_possible": False,
        "sell_back_possible": True,
        "keep_possible": False,
        "rework_value_kept_eur": None,
        "sell_back_recovery": 212325.0,
        "bu_agrees": False,
    }
    no_assembly = "Description has no ASSY or INSTL"
    old = "Last consumption Jan 2022, older than 24 months"
    checks = [
        make_check("KEEP_FUTURE_DEMAND", 1, "Consumed", "FAIL", old),
        make_check("REWORK", 1, "Description", "FAIL", no_assembly),
        make_check("SCRAP", 1, "No other route", "FAIL", "Route Sell back to CM applies first"),
        make_check("SELL_BACK_CM", 1, "On the list", "PASS", "On the CM price list"),
        make_check("KEEP_FUTURE_DEMAND", 2, "Not end-of-life", "NOT_REACHED", None),
        make_check("REWORK", 2, "Components", "NOT_REACHED", None),
        make_check("REWORK", 3, "Dominates", "NOT_REACHED", None),
        make_check("REWORK", 4, "Another part", "NOT_REACHED", None),
    ]
    return {"row": row, "checks": checks}


@pytest.fixture
def sql(monkeypatch, fake_sql_client):
    monkeypatch.setattr(sql_client, "run_query", fake_sql_client.run_query)
    return fake_sql_client


@pytest.fixture
def serve(sql):
    """Let the warehouse answer with one part; `changes` replaces columns of its row."""

    def add_answers(part: dict, **changes) -> None:
        sql.add(PART_SQL, [{**part["row"], **changes}])
        sql.add(CHECKS_SQL, part["checks"])
        sql.add(SOURCES_SQL, SOURCES)

    return add_answers


@pytest.fixture
def no_part(sql):
    for match in (PART_SQL, CHECKS_SQL):
        sql.add(match, [])
    sql.add(SOURCES_SQL, SOURCES)
    return sql


@pytest.fixture
def client(monkeypatch) -> TestClient:
    """A client whose user is an ME without price rights."""
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_me"})
    return TestClient(main.app, headers=ME_HEADERS)


@pytest.fixture
def price_client(client, monkeypatch) -> TestClient:
    groups = {"eo_poc_me", "eo_poc_price_viewers"}
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: groups)
    return client


def outcome_of(part: dict, route: str, can_see_prices: bool = False, **changes) -> dict:
    outcomes = build_outcomes({**part["row"], **changes}, part["checks"], can_see_prices)
    return {outcome["route"]: outcome for outcome in outcomes}[route]


# Acceptance criteria (FEATURES_V2 v2/F-04 section 8)


def test_f04_ac1_four_outcomes(serve, part_1300_337_01):
    serve(part_1300_337_01)
    outcomes = get_part("8200", "1300-337-01", False).outcomes
    assert [outcome.route for outcome in outcomes] == [
        "REWORK",
        "SELL_BACK_CM",
        "KEEP_FUTURE_DEMAND",
        "SCRAP",
    ]
    assert [outcome.recommended for outcome in outcomes] == [True, False, False, False]


def test_f04_ac2_outcome_money(serve, part_1300_337_01):
    serve(part_1300_337_01)
    rework, sell_back, keep, scrap = get_part("8200", "1300-337-01", False).outcomes
    assert (rework.amount, rework.currency) == (676411.0, "EUR")
    assert rework.note == "Minus rework cost: supplier quote needed"
    assert (sell_back.possible, sell_back.amount) == (False, None)
    assert sell_back.note == "Not on the price list"
    assert (keep.amount, keep.note) == (676411.0, "Excess value held")
    assert (scrap.amount, scrap.note) == (676411.0, "Excess value written off")


def test_f04_ac3_checks(serve, part_1300_337_01):
    serve(part_1300_337_01)
    checks = get_part("8200", "1300-337-01", False).checks
    assert [(check.route, check.check_no, check.result, check.detail) for check in checks] == [
        ("REWORK", 1, "PASS", "Description: INSTL-GP 2HCL/3ETCH/1DEP/2DOP"),
        ("REWORK", 2, "PASS", "47 direct components (BOM level 1)"),
        ("REWORK", 3, "PASS", "Component 1213-418-01 is 55% of the part's standard price"),
        ("REWORK", 4, "PASS", "9 other parts use it and have demand"),
        ("SELL_BACK_CM", 1, "FAIL", "Not on the price list"),
        ("KEEP_FUTURE_DEMAND", 1, "PASS", "Last consumption Jan 2025"),
        ("KEEP_FUTURE_DEMAND", 2, "PASS", "Not on the Teamcenter end-of-life list"),
        ("SCRAP", 1, "FAIL", "Route Rework applies first"),
    ]


def test_f04_ac4_price_gating(serve, part_on_list, user_me, user_price):
    serve(part_on_list)
    part = get_part("8200", "1173-999-01", user_me["can_see_prices"])
    sell_back = part.outcomes[1]
    assert (sell_back.amount, sell_back.price_hidden) == (None, True)
    assert "sell_back_recovery" not in part.model_dump_json()
    sell_back = get_part("8200", "1173-999-01", user_price["can_see_prices"]).outcomes[1]
    assert (sell_back.amount, sell_back.price_hidden) == (212325.0, False)


def test_f04_ac5_not_found(no_part, client):
    with pytest.raises(LookupError):
        get_part("8200", "DOES-NOT-EXIST", False)
    response = client.get("/api/parts/8200/DOES-NOT-EXIST")
    assert response.status_code == 404
    assert response.json() == NOT_IN_SCOPE


def test_f04_ac6_data_gap(serve, part_1300_337_01):
    # The statement turns has_sd_row = false into has_data_gap = true.
    serve(part_1300_337_01, has_data_gap=True)
    assert get_part("8200", "1300-337-01", False).facts.has_data_gap is True


# Statements


def test_f04_edge_statements(sql, serve, part_1300_337_01):
    serve(part_1300_337_01)
    get_part("8200", "1300-337-01", False)
    part = {"plant": "8200", "material": "1300-337-01"}
    # The three run at the same time, so their order is not fixed.
    calls = {" ".join(statement.split()): params for statement, params in sql.calls}
    assert len(sql.calls) == 3
    assert calls == {
        "SELECT s.plant, s.material, s.material_desc, s.stock_qty, s.excess_value_eur, "
        "s.standard_price_local, s.currency, s.standard_price_eur, s.procurement_type, "
        "s.demand_18m_plant, s.demand_18m_global, "
        "CAST(s.last_consumption_month AS STRING) AS last_consumption_month, "
        "s.x_plant_material_status, s.is_eol, s.kpu_description, s.vendor_desc, s.lead_time_days, "
        "s.is_assembly, (NOT s.has_sd_row) AS has_data_gap, s.bu_disposition, s.bu_route, "
        "r.recommended_route, r.rule_id, r.reason, r.rework_possible, r.sell_back_possible, "
        "r.keep_possible, r.rework_value_kept_eur, r.sell_back_recovery, r.keep_value_eur, "
        "r.scrap_writeoff_eur, r.bu_agrees, w.review_status, w.final_disposition, "
        "CAST(w.decided_at AS STRING) AS decided_at, w.recommendation_changed_since_review "
        f"FROM {SCOPE_PART} s "
        f"JOIN {GOLD}.fact_recommendation r ON r.plant = s.plant AND r.material = s.material "
        f"JOIN {GOLD}.fact_worklist w ON w.plant = s.plant AND w.material = s.material "
        "WHERE s.plant = :plant AND s.material = :material": part,
        "SELECT route, check_no, check_name, result, detail "
        f"FROM {GOLD}.fact_route_check WHERE plant = :plant AND material = :material "
        "ORDER BY check_no": part,
        "SELECT source_name AS name, CAST(source_date AS STRING) AS date "
        f"FROM {GOLD}.dim_source_date ORDER BY source_name": {},
    }


def test_f04_edge_statements_run_at_the_same_time(monkeypatch):
    # Each statement waits for the other two; one after the other would break the barrier.
    barrier = threading.Barrier(3, timeout=5)

    def run_query(sql, params=None):
        barrier.wait()
        return []

    monkeypatch.setattr(sql_client, "run_query", run_query)
    assert part_repository.fetch_part("8200", "1300-337-01") == (None, [], [])


# Response


def test_f04_edge_response(serve, client, part_1300_337_01):
    serve(part_1300_337_01)
    response = client.get(URL)
    assert response.status_code == 200
    body = response.json()
    row = part_1300_337_01["row"]
    assert list(body) == ["facts", "recommendation", "outcomes", "checks", "sources"]
    # The first 19 columns of the row are the facts.
    assert body["facts"] == dict(list(row.items())[:19])
    assert body["recommendation"] == {
        "route": "REWORK",
        "rule_id": "R1",
        "reason": row["reason"],
        "bu_disposition": "Rework",
        "bu_route": "REWORK",
        "bu_agrees": True,
        "review_status": "OPEN",
        "final_route": None,
        "decided_at": None,
        "recommendation_changed_since_review": False,
    }
    assert body["outcomes"][0] == {
        "route": "REWORK",
        "label": "Rework",
        "possible": True,
        "recommended": True,
        "amount": 676411.0,
        "currency": "EUR",
        "price_hidden": False,
        "note": "Minus rework cost: supplier quote needed",
    }
    assert [outcome["label"] for outcome in body["outcomes"]] == [
        "Rework",
        "Sell back to CM",
        "Keep for future demand",
        "Scrap",
    ]
    assert len(body["checks"]) == 8
    assert body["checks"][0] == part_1300_337_01["checks"][1]
    assert body["sources"] == SOURCES


def test_f04_edge_null_facts(serve, client, part_1300_337_01):
    nullable = {
        "material_desc",
        "standard_price_local",
        "currency",
        "standard_price_eur",
        "procurement_type",
        "last_consumption_month",
        "x_plant_material_status",
        "kpu_description",
        "vendor_desc",
        "lead_time_days",
    }
    changes = dict.fromkeys(nullable | {"bu_disposition", "bu_route", "bu_agrees"})
    serve(part_1300_337_01, **changes)
    response = client.get(URL)
    assert response.status_code == 200
    body = response.json()
    assert {name for name, value in body["facts"].items() if value is None} == nullable
    recommendation = body["recommendation"]
    assert recommendation["bu_disposition"] is None
    assert recommendation["bu_route"] is None
    assert recommendation["bu_agrees"] is None


@pytest.mark.parametrize("final_route", ["SELL_BACK_VENDOR", "KEEP_FUTURE_DEMAND"])
def test_f04_edge_part_decided_earlier(serve, client, part_1300_337_01, final_route):
    serve(
        part_1300_337_01,
        review_status="CHANGED",
        final_disposition=final_route,
        decided_at="2026-12-01 08:15:30.123",
        recommendation_changed_since_review=True,
    )
    recommendation = client.get(URL).json()["recommendation"]
    assert recommendation["route"] == "REWORK"
    assert recommendation["review_status"] == "CHANGED"
    assert recommendation["final_route"] == final_route
    assert recommendation["decided_at"] == "2026-12-01 08:15:30.123"
    assert recommendation["recommendation_changed_since_review"] is True


# Outcomes: every row of the table in section 5


@pytest.mark.parametrize("route", ["REWORK", "SELL_BACK_CM", "KEEP_FUTURE_DEMAND", "SCRAP"])
def test_f04_edge_only_the_recommended_route_is_marked(part_1300_337_01, route):
    row = {**part_1300_337_01["row"], "recommended_route": route}
    outcomes = build_outcomes(row, part_1300_337_01["checks"], False)
    assert [outcome["route"] for outcome in outcomes if outcome["recommended"]] == [route]


def test_f04_edge_outcome_rework_not_possible(part_on_list):
    outcome = outcome_of(part_on_list, "REWORK")
    assert (outcome["possible"], outcome["amount"], outcome["currency"]) == (False, None, "EUR")
    assert outcome["note"] == "Description has no ASSY or INSTL"


def test_f04_edge_outcome_rework_value_only_when_possible(part_on_list):
    outcome = outcome_of(part_on_list, "REWORK", rework_value_kept_eur=676411.45)
    assert (outcome["possible"], outcome["amount"]) == (False, None)
    assert outcome["note"] == "Description has no ASSY or INSTL"


def test_f04_edge_outcome_note_is_the_first_failed_check(part_1300_337_01):
    # Two checks pass, the third fails; the failed checks of other routes come before it.
    checks = part_1300_337_01["checks"]
    checks[6] = {**checks[6], "result": "FAIL", "detail": "No component stands out"}
    checks[7] = {**checks[7], "result": "NOT_REACHED", "detail": None}
    outcome = outcome_of(part_1300_337_01, "REWORK", rework_possible=False)
    assert outcome["note"] == "No component stands out"


def test_f04_edge_outcome_rework_without_value(part_1300_337_01):
    # The value is NULL when the stock is 0.
    outcome = outcome_of(part_1300_337_01, "REWORK", rework_value_kept_eur=None)
    assert (outcome["possible"], outcome["amount"]) == (True, None)
    assert outcome["note"] == "Minus rework cost: supplier quote needed"


@pytest.mark.parametrize(
    ("possible", "recovery", "can_see_prices", "amount", "price_hidden", "note"),
    [
        (True, 212325.5, True, 212325.5, False, "Lowest price on the CM price list times stock"),
        (True, 212325.5, False, None, True, "On the CM price list. Price hidden."),
        (True, None, True, None, False, "On the CM price list. No usable price in the list."),
        # The same answer as with a price: this user must not learn that there is none.
        (True, None, False, None, True, "On the CM price list. Price hidden."),
        (False, None, True, None, False, "Not on the price list"),
        (False, None, False, None, False, "Not on the price list"),
        (False, 212325.5, True, None, False, "Not on the price list"),
    ],
)
def test_f04_edge_outcome_sell_back(
    part_on_list, possible, recovery, can_see_prices, amount, price_hidden, note
):
    outcome = outcome_of(
        part_on_list,
        "SELL_BACK_CM",
        can_see_prices,
        sell_back_possible=possible,
        sell_back_recovery=recovery,
    )
    assert outcome == {
        "route": "SELL_BACK_CM",
        "label": "Sell back to CM",
        "possible": possible,
        "recommended": True,
        "amount": amount,
        "currency": "price-list currency (not stated)",
        "price_hidden": price_hidden,
        "note": note,
    }
    assert OUTCOME_CURRENCY_PRICE == "price-list currency (not stated)"


def test_f04_edge_outcome_keep_not_possible(part_on_list):
    # The row holds a value, but it is shown only when the route is possible.
    assert part_on_list["row"]["keep_value_eur"] == 676411.45
    outcome = outcome_of(part_on_list, "KEEP_FUTURE_DEMAND")
    assert (outcome["possible"], outcome["amount"], outcome["currency"]) == (False, None, "EUR")
    assert outcome["note"] == "Last consumption Jan 2022, older than 24 months"


def test_f04_edge_outcome_scrap_is_always_possible(part_1300_337_01):
    # Its own check fails here, because Rework applies first.
    outcome = outcome_of(part_1300_337_01, "SCRAP")
    assert (outcome["possible"], outcome["currency"]) == (True, "EUR")
    assert outcome["price_hidden"] is False


@pytest.mark.parametrize(
    ("value", "amount"),
    [
        (0.0, "0.0"),
        (0.5, "1.0"),
        (2.5, "3.0"),
        (999.5, "1000.0"),
        (0.49999999999999994, "0.0"),
        (-0.4, "0.0"),
        (-2.5, "-3.0"),
        (43456747.5, "43456748.0"),
    ],
)
def test_f04_edge_rounding_half_away_from_zero(part_1300_337_01, value, amount):
    # Compared as text, because 0.0 == -0.0.
    for route, column in [
        ("REWORK", "rework_value_kept_eur"),
        ("KEEP_FUTURE_DEMAND", "keep_value_eur"),
        ("SCRAP", "scrap_writeoff_eur"),
    ]:
        assert repr(outcome_of(part_1300_337_01, route, **{column: value})["amount"]) == amount


# Price visibility (BR-09)


def test_f04_edge_no_price_without_price_rights(serve, client, part_on_list):
    serve(part_on_list, sell_back_unit_price=70775.0)
    text = client.get("/api/parts/8200/1173-999-01").text
    for secret in ("sell_back_recovery", "sell_back_unit_price", "212325", "70775"):
        assert secret not in text


def test_f04_edge_no_price_and_hidden_price_look_the_same(sql, serve, client, part_on_list):
    serve(part_on_list)
    with_price = client.get("/api/parts/8200/1173-999-01").text
    sql._answers.clear()
    serve(part_on_list, sell_back_recovery=None)
    assert client.get("/api/parts/8200/1173-999-01").text == with_price


def test_f04_edge_price_with_price_rights(serve, price_client, part_on_list):
    serve(part_on_list, sell_back_unit_price=70775.0)
    response = price_client.get("/api/parts/8200/1173-999-01")
    assert response.json()["outcomes"][1]["amount"] == 212325.0
    for name in ("sell_back_recovery", "sell_back_unit_price", "70775"):
        assert name not in response.text


# Address


@pytest.mark.parametrize("material", ["5TM0415/60", "3TS0697WQ/DL", "TS1503WQ/T"])
@pytest.mark.parametrize("slash", ["/", "%2F", "%2f"])
def test_f04_edge_part_number_with_a_slash(sql, serve, client, part_1300_337_01, material, slash):
    serve(part_1300_337_01, plant="2900", material=material)
    response = client.get(f"/api/parts/2900/{material.replace('/', slash)}")
    assert response.status_code == 200
    assert response.json()["facts"]["material"] == material
    asked = [params for _, params in sql.calls if params]
    assert asked == [{"plant": "2900", "material": material}] * 2


@pytest.mark.parametrize(
    "path",
    [
        "1000/1300-337-01",
        "82000/1300-337-01",
        "8200%0A/1300-337-01",
        "8200/",
        "8200/" + "x" * 41,
    ],
)
def test_f04_edge_address_outside_the_scope(sql, client, path):
    response = client.get(f"/api/parts/{path}")
    assert response.status_code == 404
    assert response.json() == NOT_IN_SCOPE
    assert sql.calls == []


@pytest.mark.parametrize("material", ["x", "x" * 40])
def test_f04_edge_allowed_length_reaches_the_sql(no_part, client, material):
    assert client.get(f"/api/parts/8200/{material}").status_code == 404
    assert {"plant": "8200", "material": material} in [params for _, params in no_part.calls]


def test_f04_edge_material_is_a_parameter(no_part, client):
    response = client.get("/api/parts/8200/x' OR '1'='1")
    assert response.status_code == 404
    assert all("OR '1'" not in statement for statement, _ in no_part.calls)


# Access and errors


@pytest.mark.parametrize("path", [URL, "/api/parts/1000/x"])
def test_f04_edge_route_needs_a_user_with_a_role(sql, client, monkeypatch, path):
    assert TestClient(main.app).get(path).status_code == 401
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_price_viewers"})
    assert client.get(path).status_code == 403
    assert sql.calls == []


def test_f04_edge_ic_can_read(serve, client, monkeypatch, part_1300_337_01):
    serve(part_1300_337_01)
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_ic"})
    assert client.get(URL).status_code == 200


@pytest.mark.parametrize("failing", [PART_SQL, CHECKS_SQL, SOURCES_SQL])
def test_f04_edge_warehouse_error_is_503(
    sql, serve, client, monkeypatch, part_1300_337_01, failing
):
    serve(part_1300_337_01)

    def run_query(statement, params=None):
        if failing in statement:
            raise ConnectionError("details of the warehouse")
        return sql.run_query(statement, params)

    monkeypatch.setattr(sql_client, "run_query", run_query)
    response = client.get(URL)
    assert response.status_code == 503
    assert response.json() == READ_ERROR


@pytest.mark.parametrize("defect", ["missing column", "unknown route"])
def test_f04_edge_unexpected_row_is_not_a_missing_part(sql, client, part_1300_337_01, defect):
    # A KeyError is a LookupError too, but it must not read as "not in scope".
    row = part_1300_337_01["row"]
    if defect == "missing column":
        del row["reason"]
    else:
        row["recommended_route"] = "UNKNOWN"
    sql.add(PART_SQL, [row])
    sql.add(CHECKS_SQL, part_1300_337_01["checks"])
    sql.add(SOURCES_SQL, SOURCES)
    response = TestClient(main.app, headers=ME_HEADERS, raise_server_exceptions=False).get(URL)
    assert response.status_code == 500
    assert "1300-337-01" not in response.text
