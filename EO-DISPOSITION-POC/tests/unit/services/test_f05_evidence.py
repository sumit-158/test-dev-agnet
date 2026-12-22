"""v2/F-05: GET /api/parts/{plant}/{material}/evidence/{route}."""

import threading

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend import main
from backend.repositories import sql_client
from backend.services import access_service
from backend.services.evidence_service import (
    COMPONENT_LIMIT,
    SCRAP_LIMIT,
    get_evidence,
    month_window,
)

NOT_IN_SCOPE = {"detail": "This part is not in the PoC scope."}
READ_ERROR = {"detail": "The data could not be read. Try again."}
ME_HEADERS = {"X-Forwarded-Email": "me.test@example.com"}
PART = ("8200", "1300-337-01")
URL = "/api/parts/8200/1300-337-01/evidence"
SILVER = "sandbox_others.eo_disposition_silver"
GOLD = "sandbox_others.eo_disposition_gold"
ROUTES = ["REWORK", "SELL_BACK_CM", "KEEP_FUTURE_DEMAND", "SCRAP"]

# Texts that occur in exactly one of the statements.
PART_SQL = "r.significant_share"
COMPONENTS_SQL = "SELECT component_id"
COMPONENT_COUNT_SQL = f"COUNT(*) AS n FROM {SILVER}.bom_component"
TARGETS_SQL = "SELECT target_id"
TARGET_COUNTS_SQL = "COUNT_IF(has_demand)"
PRICES_SQL = "cm_price_match"
MOVEMENTS_SQL = "fact_keep_movement_month"
REQUESTS_SQL = "fact_scrap_request"

PART_ROW = {
    "stock_qty": 7.0,
    "standard_price_local": 144308.19,
    "currency": "SGD",
    "demand_18m_plant": 0.0,
    "demand_18m_global": 2.0,
    "last_consumption_month": "2025-01-01",
    "consumption_12m": 3.0,
    "significant_component_id": "1213-418-01",
    "significant_share": 0.551,
    "scrap_writeoff_eur": 676411.45,
    "months_of_cover": 28.0,
}


def make_component(component_id: str, rank: int | None, share: float | None, qty=1.0) -> dict:
    price = None if share is None else 1000.0
    return {
        "component_id": component_id,
        "component_qty": qty,
        "component_price_local": price,
        "component_value_local": None if price is None else price * qty,
        "price_share": share,
        "has_price": price is not None,
        "share_rank": rank,
        "is_significant": rank == 1,
    }


def make_target(
    target_id: str, desc: str | None, demand: float, share: float, rank: int | None, reviewed=False
) -> dict:
    return {
        "target_id": target_id,
        "target_desc": desc,
        "target_demand_18m": demand,
        "has_demand": demand > 0,
        "covered_units": min(demand, 7.0),
        "covers_stock_all": demand >= 7.0,
        "target_share": share,
        "reviewed_before": reviewed,
        "target_rank": rank,
    }


# Golden example 2, in the order of the statements: 47 components, of which the last has no price.
COMPONENTS = [
    make_component("1213-418-01", 1, 0.551),
    make_component("1183-709-01", 2, 0.209, qty=5.0),
    *(make_component(f"1190-{number:03}-01", number, 0.05 / number) for number in range(3, 47)),
    make_component("1200-047-01", None, None),
]
TARGETS = [
    make_target("1210-288-01", "INSTL-INTREPID ES GM 3DEP/1ETCH SI CH", 9.0, 0.673, 1, True),
    make_target("1265-550-01", "INSTL-GP 3HCL/2ETCH/3DEP ES", 11.0, 0.588, 2, True),
    make_target("1223-482-01", "INSTL-GM INTPD ES 3DEP/2ETCH 4.3", 5.0, 0.583, 3, True),
    make_target("1281-196-01", "INSTL-GP 3HCL/2ETCH/5DEP ES", 6.0, 0.542, 4, True),
    make_target("1316-789-01", "INSTL-GP 3HCL/3ETCH/5DEP/2DOP ES", 3.0, 0.475, 5, True),
    make_target("1210-801-01", "INSTL-INTREPID ES GM 2DEP/2ETCH SIGE", 15.0, 0.674, 6),
    make_target("1310-898-01", "INSTL-GP 2HCL/2ETCH/2DEP", 50.0, 0.648, 7),
    make_target("1276-172-01", "INSTL-GP 2HCL/3ETCH/3DEP ES", 4.0, 0.56, 8),
    make_target("1292-992-01", "INSTL-GP 2HCL/2ETCH/2DEP/2DOP", 1.0, 0.544, 9),
    make_target("1272-083-01", None, 0.0, 0.618, None),
]


def make_price(row_no: int, unit_price: float | None, is_lowest: bool = False, **changes) -> dict:
    return {
        "cm_row_no": row_no,
        "cm_name": None,
        "unit_price": unit_price,
        "lead_time_days": 28.0,
        "is_lowest_price": is_lowest,
        **changes,
    }


PRICES = [make_price(1, 10.0, True), make_price(2, 12.0)]


def make_movement(month: str | None, plant_scope: str, qty: float) -> dict:
    return {"month": month, "plant_scope": plant_scope, "issued_qty": qty}


MOVEMENTS = [
    make_movement("2026-05-01", "THIS_PLANT", 3.0),
    make_movement("2026-05-01", "OTHER_PLANTS", 1.0),
    make_movement("2025-07-01", "THIS_PLANT", 2.0),
]


def make_request(number: int, **changes) -> dict:
    return {
        "request_id": f"R-{number:04}",
        "request_plant": "8200",
        "created_date": "2025-03-14",
        "posting_date": "2025-04-02",
        "quantity": 2.0,
        "status": "Completed",
        "request_total_eur": 1234.56,
        **changes,
    }


@pytest.fixture
def sql(monkeypatch, fake_sql_client):
    """The shared fake, which also applies :all_targets and :limit as the warehouse does."""

    def run_query(statement: str, params: dict | None = None) -> list[dict]:
        rows = fake_sql_client.run_query(statement, params)
        if ":all_targets" in statement and not params["all_targets"]:
            rows = [row for row in rows if row["has_demand"]]
        if ":limit" in statement:
            rows = rows[: params["limit"]]
        return rows

    monkeypatch.setattr(sql_client, "run_query", run_query)
    return fake_sql_client


@pytest.fixture
def serve(sql):
    """Let the warehouse answer for one part; `changes` replaces columns of its row."""

    def add_answers(
        components=COMPONENTS, targets=TARGETS, prices=PRICES, movements=MOVEMENTS, requests=(),
        **changes,
    ) -> None:  # fmt: skip
        sql._answers.clear()
        with_demand = sum(target["has_demand"] for target in targets)
        sql.add(PART_SQL, [{**PART_ROW, **changes}])
        sql.add(COMPONENT_COUNT_SQL, [{"n": len(components)}])
        sql.add(COMPONENTS_SQL, components)
        sql.add(TARGET_COUNTS_SQL, [{"n": len(targets), "n_with_demand": with_demand}])
        sql.add(TARGETS_SQL, targets)
        sql.add(PRICES_SQL, prices)
        sql.add(MOVEMENTS_SQL, movements)
        sql.add(REQUESTS_SQL, list(requests))

    return add_answers


@pytest.fixture
def no_part(sql):
    sql.add("COUNT(*) AS n", [{"n": 0, "n_with_demand": 0}])
    sql.add("SELECT", [])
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


# Acceptance criteria (FEATURES_V2 v2/F-05 section 8)


def test_f05_ac1_components_top_10(serve):
    serve()
    evidence = get_evidence(*PART, "REWORK", False)
    assert COMPONENT_LIMIT == 10
    assert len(evidence["components"]) == 10
    assert evidence["components"][0]["component_id"] == "1213-418-01"
    assert evidence["components_total"] == 47


def test_f05_ac2_targets_filter(serve):
    serve()
    evidence = get_evidence(*PART, "REWORK", False)
    assert (evidence["targets_with_demand"], len(evidence["targets"])) == (9, 9)
    first = evidence["targets"][0]
    assert (first["target_id"], first["target_rank"]) == ("1210-288-01", 1)
    assert first["reviewed_before"] is True
    evidence = get_evidence(*PART, "REWORK", False, all_targets=True)
    assert (evidence["targets_with_demand"], len(evidence["targets"])) == (9, 10)
    assert evidence["targets"][9]["target_id"] == "1272-083-01"


def test_f05_ac3_keep_window(serve):
    serve()
    evidence = get_evidence(*PART, "KEEP_FUTURE_DEMAND", False, window_months=12)
    assert len(evidence["months"]) == 12
    assert evidence["totals"] == {"this_plant": 5.0, "other_plants": 1.0}


def test_f05_ac4_keep_no_extract(serve):
    serve(movements=[])
    evidence = get_evidence(*PART, "KEEP_FUTURE_DEMAND", False)
    assert evidence["has_extract"] is False
    assert evidence["months"] == []
    assert evidence["totals"] == {"this_plant": 0.0, "other_plants": 0.0}


def test_f05_ac5_price_gating(serve, user_me, user_price):
    serve(stock_qty=11.0)
    evidence = get_evidence("8200", "1173-999-01", "SELL_BACK_CM", user_me["can_see_prices"])
    assert len(evidence["rows"]) == 2
    assert all("unit_price" not in row for row in evidence["rows"])
    assert evidence["price_hidden"] is True
    assert "estimated_recovery" not in evidence
    evidence = get_evidence("8200", "1173-999-01", "SELL_BACK_CM", user_price["can_see_prices"])
    assert evidence["estimated_recovery"] == 110.0
    assert evidence["price_hidden"] is False


def test_f05_ac6_window_validation(sql):
    with pytest.raises(ValueError, match="^Invalid window_months$"):
        get_evidence(*PART, "KEEP_FUTURE_DEMAND", False, window_months=18)
    assert sql.calls == []
    assert month_window("2026-05-01", 12)[0] == "2025-06-01"


def test_f05_ac7_share_above_100(serve):
    serve(significant_share=1.19)
    assert get_evidence(*PART, "REWORK", False)["share_above_100"] is True


# Statements


def test_f05_edge_statements(sql, serve):
    serve()
    for route in ROUTES:
        get_evidence(*PART, route, False)
    part = {"plant": "8200", "material": "1300-337-01"}
    where = "WHERE plant = :plant AND material = :material"
    part_statement = (
        "SELECT s.stock_qty, s.standard_price_local, s.currency, s.demand_18m_plant, "
        "s.demand_18m_global, CAST(s.last_consumption_month AS STRING) AS last_consumption_month, "
        "s.consumption_12m, r.significant_component_id, r.significant_share, "
        f"r.scrap_writeoff_eur, r.months_of_cover FROM {SILVER}.scope_part s "
        f"JOIN {GOLD}.fact_recommendation r ON r.plant = s.plant AND r.material = s.material "
        "WHERE s.plant = :plant AND s.material = :material"
    )
    # The statements of one route run at the same time, so their order is not fixed.
    calls = [(" ".join(statement.split()), params) for statement, params in sql.calls]
    assert calls.count((part_statement, part)) == 4
    assert len(calls) == 11
    assert dict(calls) == {
        part_statement: part,
        "SELECT component_id, component_qty, component_price_local, component_value_local, "
        "price_share, has_price, share_rank, is_significant "
        f"FROM {SILVER}.bom_component {where} "
        "ORDER BY share_rank ASC NULLS LAST, component_id LIMIT :limit": {**part, "limit": 10},
        f"SELECT COUNT(*) AS n FROM {SILVER}.bom_component {where}": part,
        "SELECT target_id, target_desc, target_demand_18m, has_demand, covered_units, "
        "covers_stock_all, target_share, reviewed_before, target_rank "
        f"FROM {SILVER}.where_used_target {where} AND (:all_targets OR has_demand) "
        "ORDER BY target_rank ASC NULLS LAST, target_share DESC NULLS LAST, target_id": {
            **part,
            "all_targets": False,
        },
        "SELECT COUNT(*) AS n, COUNT_IF(has_demand) AS n_with_demand "
        f"FROM {SILVER}.where_used_target {where}": part,
        "SELECT cm_row_no, cm_name, unit_price, lead_time_days, is_lowest_price "
        f"FROM {SILVER}.cm_price_match WHERE material = :material ORDER BY cm_row_no": {
            "material": "1300-337-01"
        },
        "SELECT CAST(movement_month AS STRING) AS month, plant_scope, issued_qty "
        f"FROM {GOLD}.fact_keep_movement_month {where}": part,
        "SELECT request_id, request_plant, CAST(created_date AS STRING) AS created_date, "
        "CAST(posting_date AS STRING) AS posting_date, quantity, status, request_total_eur "
        f"FROM {GOLD}.fact_scrap_request WHERE part_plant = :plant AND material = :material "
        "ORDER BY created_date DESC LIMIT :limit": {**part, "limit": 50},
    }


@pytest.mark.parametrize(
    ("route", "options", "together"),
    [
        ("REWORK", {}, 5),
        # The limit of the components is their count, so they come after it.
        ("REWORK", {"all_components": True}, 4),
        ("SELL_BACK_CM", {}, 2),
        ("KEEP_FUTURE_DEMAND", {}, 2),
        ("SCRAP", {}, 2),
    ],
)
def test_f05_edge_statements_run_at_the_same_time(monkeypatch, serve, route, options, together):
    # Each statement waits for the others; one after the other would break the barrier.
    serve()
    answer = sql_client.run_query
    barrier = threading.Barrier(together, timeout=5)

    def run_query(statement, params=None):
        if not (options and COMPONENTS_SQL in statement):
            barrier.wait()
        return answer(statement, params)

    monkeypatch.setattr(sql_client, "run_query", run_query)
    assert get_evidence(*PART, route, False, **options)


# Rework


def test_f05_edge_rework_response(serve, client):
    serve()
    response = client.get(f"{URL}/REWORK")
    assert response.status_code == 200
    body = response.json()
    assert list(body) == [
        "significant_component_id",
        "significant_share",
        "part_price_local",
        "currency",
        "stock_qty",
        "components_total",
        "components",
        "targets_total",
        "targets_with_demand",
        "targets",
        "share_above_100",
    ]
    assert body == {
        "significant_component_id": "1213-418-01",
        "significant_share": 0.551,
        "part_price_local": 144308.19,
        "currency": "SGD",
        "stock_qty": 7.0,
        "components_total": 47,
        "components": COMPONENTS[:10],
        "targets_total": 10,
        "targets_with_demand": 9,
        "targets": TARGETS[:9],
        "share_above_100": False,
    }


def test_f05_edge_rework_all_rows(sql, serve, client):
    components = [make_component(f"C-{number:04}", number, 0.001) for number in range(1, 110)]
    targets = [make_target(f"T-{number:04}", None, 0.0, 0.5, None) for number in range(1, 1619)]
    serve(components=components, targets=targets)
    body = client.get(f"{URL}/REWORK?all_components=true&all_targets=true").json()
    assert body["components"] == components
    assert body["targets"] == targets
    assert (body["components_total"], body["targets_total"]) == (109, 1618)
    assert body["targets_with_demand"] == 0
    limits = [params["limit"] for _, params in sql.calls if "limit" in params]
    assert limits == [109]


@pytest.mark.parametrize("query", ["", "?all_components=true&all_targets=true"])
def test_f05_edge_rework_non_assembly(serve, client, query):
    serve(components=[], targets=[], significant_component_id=None, significant_share=None)
    body = client.get(f"{URL}/REWORK{query}").json()
    assert (body["components"], body["components_total"]) == ([], 0)
    assert (body["targets"], body["targets_total"], body["targets_with_demand"]) == ([], 0, 0)
    assert body["significant_component_id"] is None
    assert body["significant_share"] is None
    assert body["share_above_100"] is False


@pytest.mark.parametrize(
    ("share", "above"), [(None, False), (0.999, False), (1.0, False), (1.0001, True), (1.19, True)]
)
def test_f05_edge_share_above_100_limit(serve, share, above):
    serve(significant_share=share)
    assert get_evidence(*PART, "REWORK", False)["share_above_100"] is above


def test_f05_edge_rework_null_fields(serve, client):
    component = make_component("1200-047-01", None, None)
    target = {**make_target("1272-083-01", None, 0.0, 0.5, None), "target_share": None}
    serve([component], [target], standard_price_local=None, currency=None)
    body = client.get(f"{URL}/REWORK?all_targets=true").json()
    assert (body["part_price_local"], body["currency"]) == (None, None)
    # Null keys are kept: only the keys of the prices can be absent.
    assert body["components"] == [component]
    assert body["targets"] == [target]


@pytest.mark.parametrize(
    ("text", "value"),
    [("true", True), ("TRUE", True), ("1", True), ("false", False), ("False", False), ("0", False)],
)
def test_f05_edge_boolean_texts(serve, client, text, value):
    serve()
    body = client.get(f"{URL}/REWORK?all_components={text}").json()
    assert (len(body["components"]), len(body["targets"])) == (47 if value else 10, 9)
    body = client.get(f"{URL}/REWORK?all_targets={text}").json()
    assert (len(body["components"]), len(body["targets"])) == (10, 10 if value else 9)


# Sell back to CM


def test_f05_edge_sell_back_response_with_price_rights(serve, price_client):
    serve(stock_qty=11.0)
    response = price_client.get(f"{URL}/SELL_BACK_CM")
    assert response.status_code == 200
    body = response.json()
    assert body == {
        "on_list": True,
        "price_hidden": False,
        "currency_note": "price-list currency (not stated)",
        "stock_qty": 11.0,
        "rows": PRICES,
        "estimated_recovery": 110.0,
    }


def test_f05_edge_sell_back_response_without_price_rights(serve, client):
    serve(stock_qty=11.0)
    # is_lowest_price is false for every row without a usable price, so it is not sent either.
    row = {"cm_name": None, "lead_time_days": 28.0}
    assert client.get(f"{URL}/SELL_BACK_CM").json() == {
        "on_list": True,
        "price_hidden": True,
        "currency_note": "price-list currency (not stated)",
        "stock_qty": 11.0,
        "rows": [{"cm_row_no": 1, **row}, {"cm_row_no": 2, **row}],
    }


def test_f05_edge_no_price_without_price_rights(serve, client):
    serve(prices=[make_price(1, 70775.0, True, unit_price_raw="70,775.00")], stock_qty=3.0)
    text = client.get(f"{URL}/SELL_BACK_CM").text
    for secret in ("unit_price", "estimated_recovery", "is_lowest_price", "70775", "70,775"):
        assert secret not in text
    assert "212325" not in text


def test_f05_edge_no_price_and_hidden_price_look_the_same(serve, client):
    serve(prices=[make_price(1, 70775.0, True)])
    with_price = client.get(f"{URL}/SELL_BACK_CM").text
    serve(prices=[make_price(1, None)])
    assert client.get(f"{URL}/SELL_BACK_CM").text == with_price


@pytest.mark.parametrize("route", ["REWORK", "KEEP_FUTURE_DEMAND", "SCRAP"])
def test_f05_edge_other_routes_read_no_contract_price(sql, serve, route):
    serve()
    get_evidence(*PART, route, True)
    assert all("cm_price" not in s and "sell_back" not in s for s, _ in sql.calls)


def test_f05_edge_sell_back_without_a_usable_price(serve, price_client):
    row = make_price(1, None, lead_time_days=None)
    serve(prices=[row])
    body = price_client.get(f"{URL}/SELL_BACK_CM").json()
    assert body["on_list"] is True
    assert body["rows"] == [row]
    assert "estimated_recovery" not in body


@pytest.mark.parametrize("can_see_prices", [True, False])
def test_f05_edge_sell_back_not_on_the_list(serve, can_see_prices):
    serve(prices=[])
    assert get_evidence(*PART, "SELL_BACK_CM", can_see_prices) == {
        "on_list": False,
        "price_hidden": False,
        "currency_note": "price-list currency (not stated)",
        "stock_qty": 7.0,
        "rows": [],
    }


@pytest.mark.parametrize(
    ("prices", "stock_qty", "recovery"),
    [
        ([36.67], 3.0, "110.01"),  # 110.01000000000001 as a float product
        ([0.335], 3.0, "1.01"),  # exactly 1.005, so half up
        ([None, 12.0, 10.0], 11.0, "110.0"),
        ([0.0, 5.0], 11.0, "0.0"),
        ([10.0], 0.0, "0.0"),
    ],
)
def test_f05_edge_estimated_recovery(serve, prices, stock_qty, recovery):
    serve(prices=[make_price(n, price) for n, price in enumerate(prices, 1)], stock_qty=stock_qty)
    evidence = get_evidence(*PART, "SELL_BACK_CM", True)
    assert repr(evidence["estimated_recovery"]) == recovery


def test_f05_edge_price_is_not_in_an_error_or_log(serve, price_client, caplog):
    row = make_price(1, 70775.0, True)
    del row["cm_row_no"]
    serve(prices=[row])
    with pytest.raises(ValidationError) as caught:
        get_evidence(*PART, "SELL_BACK_CM", True)
    assert "70775" not in str(caught.value)
    # The data is wrong, not the request, so the answer is not 422.
    client = TestClient(main.app, headers=ME_HEADERS, raise_server_exceptions=False)
    response = client.get(f"{URL}/SELL_BACK_CM")
    assert response.status_code == 500
    assert "70775" not in response.text + caplog.text


# Keep for future demand


def test_f05_edge_keep_response(serve, client):
    serve()
    response = client.get(f"{URL}/KEEP_FUTURE_DEMAND")
    assert response.status_code == 200
    issued = {"2025-07-01": (2.0, 0.0), "2026-05-01": (3.0, 1.0)}
    months = [f"2025-{month:02}-01" for month in range(6, 13)]
    months += [f"2026-{month:02}-01" for month in range(1, 6)]
    assert response.json() == {
        "has_extract": True,
        "window_months": 12,
        "months": [
            {
                "month": month,
                "this_plant_qty": issued.get(month, (0.0, 0.0))[0],
                "other_plants_qty": issued.get(month, (0.0, 0.0))[1],
            }
            for month in months
        ],
        "totals": {"this_plant": 5.0, "other_plants": 1.0},
        "last_consumption_month": "2025-01-01",
        "demand_18m_plant": 0.0,
        "demand_18m_global": 2.0,
        "months_of_cover": 28.0,
        "consumption_12m": 3.0,
    }


def test_f05_edge_keep_24_months(serve, client):
    serve(movements=[*MOVEMENTS, make_movement("2024-06-01", "OTHER_PLANTS", 4.0)])
    body = client.get(f"{URL}/KEEP_FUTURE_DEMAND?window_months=24").json()
    assert (body["window_months"], len(body["months"])) == (24, 24)
    assert body["months"][0] == {
        "month": "2024-06-01",
        "this_plant_qty": 0.0,
        "other_plants_qty": 4.0,
    }
    assert body["months"][-1]["month"] == "2026-05-01"
    assert body["totals"] == {"this_plant": 5.0, "other_plants": 5.0}


@pytest.mark.parametrize("month", ["2025-05-01", "2026-06-01", None])
def test_f05_edge_keep_rows_outside_the_window(serve, month):
    # None: the posting date of the source is not a date.
    serve(movements=[make_movement(month, "THIS_PLANT", 9.0)])
    evidence = get_evidence(*PART, "KEEP_FUTURE_DEMAND", False)
    assert evidence["has_extract"] is True
    assert len(evidence["months"]) == 12
    assert all(entry["this_plant_qty"] == 0.0 for entry in evidence["months"])
    assert evidence["totals"] == {"this_plant": 0.0, "other_plants": 0.0}


def test_f05_edge_keep_sums_have_no_float_noise(serve):
    movements = [
        make_movement("2026-05-01", "THIS_PLANT", 0.1),
        make_movement("2026-04-01", "THIS_PLANT", 0.2),
        make_movement("2026-04-01", "OTHER_PLANTS", 0.1),
        make_movement("2026-04-01", "OTHER_PLANTS", 0.2),
    ]
    serve(movements=movements)
    evidence = get_evidence(*PART, "KEEP_FUTURE_DEMAND", False)
    assert evidence["totals"] == {"this_plant": 0.3, "other_plants": 0.3}
    assert evidence["months"][-2]["other_plants_qty"] == 0.3


def test_f05_edge_keep_window_follows_the_setting(serve, monkeypatch):
    monkeypatch.setenv("MB51_WINDOW_END", "2025-07-01")
    serve()
    evidence = get_evidence(*PART, "KEEP_FUTURE_DEMAND", False)
    assert evidence["months"][-1] == {
        "month": "2025-07-01",
        "this_plant_qty": 2.0,
        "other_plants_qty": 0.0,
    }
    assert evidence["totals"] == {"this_plant": 2.0, "other_plants": 0.0}


@pytest.mark.parametrize("movements", [[], MOVEMENTS])
def test_f05_edge_keep_null_fields(serve, client, movements):
    names = ["last_consumption_month", "months_of_cover", "consumption_12m"]
    serve(movements=movements, **dict.fromkeys(names))
    body = client.get(f"{URL}/KEEP_FUTURE_DEMAND").json()
    assert [name for name, value in body.items() if value is None] == names


def test_f05_edge_month_window():
    assert month_window("2026-05-01", 12) == [
        "2025-06-01",
        "2025-07-01",
        "2025-08-01",
        "2025-09-01",
        "2025-10-01",
        "2025-11-01",
        "2025-12-01",
        "2026-01-01",
        "2026-02-01",
        "2026-03-01",
        "2026-04-01",
        "2026-05-01",
    ]
    assert month_window("2026-05-01", 24)[0] == "2024-06-01"
    assert len(month_window("2026-05-01", 24)) == 24
    assert month_window("2026-01-01", 2) == ["2025-12-01", "2026-01-01"]
    assert month_window("2025-12-01", 12)[0] == "2025-01-01"


# Scrap


def test_f05_edge_scrap_response(serve, client):
    requests = [
        make_request(2, created_date="2025-03-14", posting_date=None),
        make_request(1, created_date="2023-01-05"),
    ]
    serve(requests=requests)
    response = client.get(f"{URL}/SCRAP")
    assert response.status_code == 200
    assert response.json() == {
        "requests": requests,
        "writeoff_eur": 676411.45,
        "note": "Request value is the total of the whole request.",
    }


def test_f05_edge_scrap_without_requests(serve):
    serve()
    assert get_evidence(*PART, "SCRAP", False) == {
        "requests": [],
        "writeoff_eur": 676411.45,
        "note": "Request value is the total of the whole request.",
    }


def test_f05_edge_scrap_at_most_50_requests(serve):
    requests = [make_request(number) for number in range(60)]
    serve(requests=requests)
    assert SCRAP_LIMIT == 50
    assert get_evidence(*PART, "SCRAP", False)["requests"] == requests[:50]


def test_f05_edge_scrap_numeric_ids_are_texts(serve):
    serve(requests=[make_request(1, request_id=4711, request_plant=8200)])
    request = get_evidence(*PART, "SCRAP", False)["requests"][0]
    assert (request["request_id"], request["request_plant"]) == ("4711", "8200")


# Address


@pytest.mark.parametrize("route", ROUTES)
@pytest.mark.parametrize("material", ["5TM0415/60", "5TM0415%2F60", "5TM0415%2f60"])
def test_f05_edge_part_number_with_a_slash(sql, serve, client, material, route):
    serve()
    assert client.get(f"/api/parts/2900/{material}/evidence/{route}").status_code == 200
    assert {params["material"] for _, params in sql.calls} == {"5TM0415/60"}
    assert {"plant": "2900", "material": "5TM0415/60"} in [params for _, params in sql.calls]


@pytest.mark.parametrize("route", ROUTES)
def test_f05_edge_not_found(no_part, client, route):
    with pytest.raises(LookupError):
        get_evidence("8200", "DOES-NOT-EXIST", route, False)
    response = client.get(f"/api/parts/8200/DOES-NOT-EXIST/evidence/{route}?all_components=1")
    assert response.status_code == 404
    assert response.json() == NOT_IN_SCOPE


@pytest.mark.parametrize(
    "part", ["1000/1300-337-01", "82000/1300-337-01", "8200%0A/1300-337-01", "8200/", "8200/" + "x" * 41]
)  # fmt: skip
def test_f05_edge_address_outside_the_scope(sql, client, part):
    response = client.get(f"/api/parts/{part}/evidence/SCRAP")
    assert response.status_code == 404
    assert response.json() == NOT_IN_SCOPE
    assert sql.calls == []


@pytest.mark.parametrize("material", ["x", "x" * 40])
def test_f05_edge_allowed_length_reaches_the_sql(serve, client, material):
    serve()
    assert client.get(f"/api/parts/8200/{material}/evidence/SCRAP").status_code == 200


# Query values. The part 1000/x is not in scope: a bad route or value is reported before that.


@pytest.mark.parametrize("part", ["8200/1300-337-01", "1000/x"])
@pytest.mark.parametrize(
    ("address", "name"),
    [
        ("FOO", "route"),
        ("rework", "route"),
        ("SELL_BACK_VENDOR", "route"),
        ("FOO?window_months=13&all_components=maybe", "route"),
        ("KEEP_FUTURE_DEMAND?window_months=18", "window_months"),
        ("KEEP_FUTURE_DEMAND?window_months=0", "window_months"),
        ("KEEP_FUTURE_DEMAND?window_months=-12", "window_months"),
        ("KEEP_FUTURE_DEMAND?window_months=12.0", "window_months"),
        ("KEEP_FUTURE_DEMAND?window_months=abc", "window_months"),
        ("REWORK?all_components=maybe", "all_components"),
        ("REWORK?all_components=2", "all_components"),
        ("REWORK?all_targets=yes", "all_targets"),
    ],
)
def test_f05_edge_invalid_value_is_named(sql, client, part, address, name):
    response = client.get(f"/api/parts/{part}/evidence/{address}")
    assert response.status_code == 422
    assert response.json() == {"detail": f"Invalid {name}"}
    assert sql.calls == []


def test_f05_edge_invalid_route_in_the_service(sql):
    with pytest.raises(ValueError, match="^Invalid route$"):
        get_evidence("1000", "x", "FOO", False, window_months=18)
    assert sql.calls == []


@pytest.mark.parametrize(
    ("with_query", "without"),
    [
        ("REWORK?all_components=&all_targets=", "REWORK"),
        ("KEEP_FUTURE_DEMAND?window_months=", "KEEP_FUTURE_DEMAND"),
        ("KEEP_FUTURE_DEMAND?window_months=12", "KEEP_FUTURE_DEMAND"),
        # Values that do not belong to the route.
        ("REWORK?window_months=abc", "REWORK"),
        ("REWORK?window_months=18", "REWORK"),
        ("KEEP_FUTURE_DEMAND?all_components=maybe&all_targets=maybe", "KEEP_FUTURE_DEMAND"),
        ("SELL_BACK_CM?window_months=18&all_components=maybe", "SELL_BACK_CM"),
        ("SCRAP?window_months=abc&all_targets=maybe", "SCRAP"),
    ],
)
def test_f05_edge_ignored_values(serve, client, with_query, without):
    serve()
    response = client.get(f"{URL}/{with_query}")
    assert response.status_code == 200
    assert response.text == client.get(f"{URL}/{without}").text


# Access and errors


@pytest.mark.parametrize("address", [f"{URL}/SCRAP", f"{URL}/FOO", "/api/parts/1/x/evidence/SCRAP"])
def test_f05_edge_route_needs_a_user_with_a_role(sql, client, monkeypatch, address):
    assert TestClient(main.app).get(address).status_code == 401
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_price_viewers"})
    assert client.get(address).status_code == 403
    assert sql.calls == []


@pytest.mark.parametrize("route", ROUTES)
def test_f05_edge_ic_can_read(serve, client, monkeypatch, route):
    serve()
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_ic"})
    assert client.get(f"{URL}/{route}").status_code == 200


@pytest.mark.parametrize(
    ("address", "failing"),
    [
        ("REWORK", PART_SQL),
        ("REWORK", COMPONENTS_SQL),
        ("REWORK", COMPONENT_COUNT_SQL),
        ("REWORK?all_components=true", COMPONENT_COUNT_SQL),
        ("REWORK", TARGETS_SQL),
        ("REWORK", TARGET_COUNTS_SQL),
        ("SELL_BACK_CM", PART_SQL),
        ("SELL_BACK_CM", PRICES_SQL),
        ("KEEP_FUTURE_DEMAND", MOVEMENTS_SQL),
        ("SCRAP", REQUESTS_SQL),
    ],
)
def test_f05_edge_warehouse_error_is_503(serve, client, monkeypatch, address, failing):
    serve()
    answer = sql_client.run_query

    def run_query(statement, params=None):
        if failing in statement:
            raise ConnectionError("details of the warehouse")
        return answer(statement, params)

    monkeypatch.setattr(sql_client, "run_query", run_query)
    response = client.get(f"{URL}/{address}")
    assert response.status_code == 503
    assert response.json() == READ_ERROR


@pytest.mark.parametrize(
    ("route", "match"),
    [
        ("REWORK", PART_SQL),
        ("REWORK", COMPONENTS_SQL),
        ("SELL_BACK_CM", PRICES_SQL),
        ("KEEP_FUTURE_DEMAND", MOVEMENTS_SQL),
        ("SCRAP", REQUESTS_SQL),
    ],
)
def test_f05_edge_missing_column_is_not_a_missing_part(sql, serve, client, route, match):
    # A KeyError is a LookupError too, but it must not read as "not in scope".
    serve()
    sql._answers.insert(0, (match, [{"other_column": 1}]))
    server = TestClient(main.app, headers=ME_HEADERS, raise_server_exceptions=False)
    response = server.get(f"{URL}/{route}")
    assert response.status_code == 500
    assert "other_column" not in response.text
