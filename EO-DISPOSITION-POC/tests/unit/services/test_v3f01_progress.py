"""v3/F-01: GET /api/progress."""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from backend import main
from backend.repositories import sql_client
from backend.services import access_service
from backend.services.progress_service import get_progress

READ_ERROR = "The data could not be read. Try again."
WORKLIST = "sandbox_others.eo_disposition_gold.fact_worklist"
BU_AGREEMENT = "sandbox_others.eo_disposition_gold.agg_bu_agreement"

# Texts that occur in exactly one of the four statements.
COUNTS_SQL = "AS parts_total"
AGREEMENT_SQL = "agg_bu_agreement"
ROUTES_SQL = "GROUP BY recommended_route"
DIFFERENCES_SQL = "AS differences_total"

DIFFERS = "RECOMMENDATION_DIFFERS_FROM_BU"
CHANGED_OR_REJECTED = "ME_CHANGED_OR_REJECTED"
ME_DIFFERS = "ME_DIFFERS_FROM_BU"

COUNTS = {"parts_total": 963, "open": 963, "accepted": 0, "changed": 0, "rejected": 0}
AGREEMENT = {"parts_with_bu_label": 610, "parts_agree": 283}
REWORK = {"route": "REWORK", "parts": 16, "excess_eur": 1877786.0, "reviewed_parts": 0}
DIFFERENCE = {
    "plant": "8200",
    "material": "1089-829-06",
    "material_desc": "ASSY-EMERALD G0 V6.0",
    "excess_value_eur": 1004814.28,
    "recommended_route": "SCRAP",
    "bu_disposition": "Opportunity for Future Demand",
    "review_status": "OPEN",
    "final_route": None,
    "k1": True,
    "k2": False,
    "k3": False,
    "differences_total": 327,
}


@pytest.fixture
def serve(monkeypatch, fake_sql_client):
    """Return a function that sets the four answers; without a change those of the contract."""

    def set_answers(counts=COUNTS, agreement=AGREEMENT, routes=(REWORK,), differences=()):
        fake_sql_client.add(COUNTS_SQL, [counts])
        fake_sql_client.add(AGREEMENT_SQL, [agreement])
        fake_sql_client.add(ROUTES_SQL, list(routes))
        fake_sql_client.add(DIFFERENCES_SQL, list(differences))
        return fake_sql_client

    monkeypatch.setattr(sql_client, "run_query", fake_sql_client.run_query)
    return set_answers


@pytest.fixture
def ic_headers(monkeypatch, user_ic) -> dict:
    """The request headers of a user who is an IC."""
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_ic"})
    return {"X-Forwarded-Email": user_ic["email"]}


@pytest.fixture
def client(ic_headers) -> TestClient:
    return TestClient(main.app, headers=ic_headers)


# Acceptance criteria (FEATURES_V3 v3/F-01 section 8)


def test_v3f01_ac1_counts(serve):
    serve()
    progress = get_progress(50)
    assert progress.reviewed == 0
    assert progress.open == 963


def test_v3f01_ac2_agreement_share(serve):
    serve(agreement={"parts_with_bu_label": 610, "parts_agree": 283})
    assert get_progress(50).agreement.share == 0.464


def test_v3f01_ac3_no_bu_label(serve):
    serve(agreement={"parts_with_bu_label": 0, "parts_agree": 0})
    assert get_progress(50).agreement.share is None


def test_v3f01_ac4_routes_order(serve):
    serve(routes=[REWORK])
    routes = get_progress(50).excess_by_route
    assert [r.route for r in routes] == ["REWORK", "SELL_BACK_CM", "KEEP_FUTURE_DEMAND", "SCRAP"]
    assert [r.parts for r in routes] == [16, 0, 0, 0]
    assert [r.excess_eur for r in routes] == [1877786.0, 0.0, 0.0, 0.0]
    assert [r.reviewed_parts for r in routes] == [0, 0, 0, 0]


def test_v3f01_ac5_kinds(serve):
    serve(differences=[{**DIFFERENCE, "k1": True, "k2": False, "k3": True}])
    assert get_progress(50).differences[0].kinds == [DIFFERS, ME_DIFFERS]


def test_v3f01_ac6_limit(serve):
    sql = serve()
    with pytest.raises(ValueError, match="^Invalid limit$"):
        get_progress(0)
    assert sql.calls == []


# Response


@pytest.mark.parametrize(("group", "role"), [("eo_poc_me", "ME"), ("eo_poc_ic", "IC")])
def test_v3f01_edge_response(serve, client, monkeypatch, group, role):
    serve(differences=[DIFFERENCE])
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {group})
    assert client.get("/api/me").json()["roles"] == [role]
    response = client.get("/api/progress")
    assert response.status_code == 200
    # Equal to the example of the contract, so there is no other key and no flag.
    assert response.json() == {
        "parts_total": 963,
        "reviewed": 0,
        "open": 963,
        "accepted": 0,
        "changed": 0,
        "rejected": 0,
        "agreement": {"parts_with_bu_label": 610, "parts_agree": 283, "share": 0.464},
        "excess_by_route": [
            {"route": "REWORK", "parts": 16, "excess_eur": 1877786.0, "reviewed_parts": 0},
            {"route": "SELL_BACK_CM", "parts": 0, "excess_eur": 0.0, "reviewed_parts": 0},
            {"route": "KEEP_FUTURE_DEMAND", "parts": 0, "excess_eur": 0.0, "reviewed_parts": 0},
            {"route": "SCRAP", "parts": 0, "excess_eur": 0.0, "reviewed_parts": 0},
        ],
        "differences_total": 327,
        "differences": [
            {
                "plant": "8200",
                "material": "1089-829-06",
                "material_desc": "ASSY-EMERALD G0 V6.0",
                "excess_value_eur": 1004814.28,
                "recommended_route": "SCRAP",
                "bu_disposition": "Opportunity for Future Demand",
                "review_status": "OPEN",
                "final_route": None,
                "kinds": [DIFFERS],
            }
        ],
    }


def test_v3f01_edge_reviewed_is_the_sum(serve):
    serve(counts={"parts_total": 963, "open": 950, "accepted": 8, "changed": 4, "rejected": 1})
    progress = get_progress(50)
    assert (progress.accepted, progress.changed, progress.rejected) == (8, 4, 1)
    assert (progress.reviewed, progress.open, progress.parts_total) == (13, 950, 963)


def test_v3f01_edge_empty_views(serve):
    serve(
        counts={"parts_total": 0, "open": 0, "accepted": 0, "changed": 0, "rejected": 0},
        agreement={"parts_with_bu_label": None, "parts_agree": None},
        routes=[],
    )
    progress = get_progress(50)
    assert (progress.parts_total, progress.reviewed) == (0, 0)
    assert progress.agreement.model_dump() == {
        "parts_with_bu_label": 0,
        "parts_agree": 0,
        "share": None,
    }
    assert [(r.parts, r.excess_eur) for r in progress.excess_by_route] == [(0, 0.0)] * 4
    assert (progress.differences_total, progress.differences) == (0, [])


def test_v3f01_edge_route_without_excess(serve):
    serve(routes=[{"route": "SCRAP", "parts": 2, "excess_eur": None, "reviewed_parts": 1}])
    scrap = get_progress(50).excess_by_route[3]
    assert scrap.model_dump() == {
        "route": "SCRAP",
        "parts": 2,
        "excess_eur": 0.0,
        "reviewed_parts": 1,
    }


def test_v3f01_edge_money_is_not_rounded(serve):
    serve(
        routes=[{**REWORK, "excess_eur": 1877786.456}],
        differences=[{**DIFFERENCE, "excess_value_eur": 0.125}],
    )
    progress = get_progress(50)
    assert progress.excess_by_route[0].excess_eur == 1877786.456
    assert progress.differences[0].excess_value_eur == 0.125


@pytest.mark.parametrize(
    ("flags", "kinds"),
    [
        ((True, True, True), [DIFFERS, CHANGED_OR_REJECTED, ME_DIFFERS]),
        ((False, True, False), [CHANGED_OR_REJECTED]),
        ((None, True, None), [CHANGED_OR_REJECTED]),
        ((True, None, None), [DIFFERS]),
    ],
)
def test_v3f01_edge_null_flag_is_false(serve, flags, kinds):
    serve(differences=[{**DIFFERENCE, **dict(zip(("k1", "k2", "k3"), flags, strict=True))}])
    assert get_progress(50).differences[0].kinds == kinds


@pytest.mark.parametrize(
    ("status", "final_route"),
    [("OPEN", None), ("REJECTED", None), ("ACCEPTED", "SCRAP"), ("CHANGED", "SELL_BACK_VENDOR")],
)
def test_v3f01_edge_final_route(serve, client, status, final_route):
    row = {**DIFFERENCE, "review_status": status, "final_route": final_route}
    serve(differences=[{**row, "material_desc": None, "bu_disposition": None}])
    item = client.get("/api/progress").json()["differences"][0]
    assert (item["review_status"], item["final_route"]) == (status, final_route)
    assert (item["material_desc"], item["bu_disposition"]) == (None, None)


def test_v3f01_edge_differences_keep_the_sql_order(serve):
    serve(differences=[{**DIFFERENCE, "plant": plant} for plant in ("2900", "8200")])
    progress = get_progress(2)
    assert [d.plant for d in progress.differences] == ["2900", "8200"]
    assert progress.differences_total == 327


# Statements


def test_v3f01_edge_statements(serve):
    sql = serve()
    get_progress(5)
    assert [" ".join(statement.split()) for statement, _ in sql.calls] == [
        "SELECT COUNT(*) AS parts_total, COUNT_IF(review_status = 'OPEN') AS `open`, "
        "COUNT_IF(review_status = 'ACCEPTED') AS accepted, "
        "COUNT_IF(review_status = 'CHANGED') AS changed, "
        f"COUNT_IF(review_status = 'REJECTED') AS rejected FROM {WORKLIST}",
        "SELECT SUM(parts_with_bu_label) AS parts_with_bu_label, SUM(parts_agree) AS parts_agree "
        f"FROM {BU_AGREEMENT}",
        "SELECT recommended_route AS route, COUNT(*) AS parts, SUM(excess_value_eur) AS excess_eur, "
        "COUNT_IF(review_status <> 'OPEN') AS reviewed_parts "
        f"FROM {WORKLIST} GROUP BY recommended_route",
        "WITH d AS ( SELECT plant, material, material_desc, excess_value_eur, recommended_route, "
        "bu_disposition, review_status, final_disposition AS final_route, "
        "COALESCE(bu_agrees = false, false) AS k1, "
        "review_status IN ('CHANGED', 'REJECTED') AS k2, "
        "(review_status IN ('ACCEPTED', 'CHANGED') AND bu_route IS NOT NULL AND "
        "CASE WHEN final_disposition IN ('SELL_BACK_CM', 'SELL_BACK_VENDOR') THEN 'SELL_BACK' "
        f"ELSE final_disposition END <> bu_route) AS k3 FROM {WORKLIST}) "
        "SELECT plant, material, material_desc, excess_value_eur, recommended_route, "
        "bu_disposition, review_status, final_route, k1, k2, k3, "
        "COUNT(*) OVER () AS differences_total FROM d WHERE k1 OR k2 OR k3 "
        "ORDER BY excess_value_eur DESC, material, plant LIMIT :limit",
    ]
    assert [params for _, params in sql.calls] == [{}, {}, {}, {"limit": 5}]


def test_v3f01_edge_statements_read_no_price(serve):
    sql = serve()
    get_progress(50)
    for statement, _ in sql.calls:
        assert "SELECT *" not in statement
        assert "price" not in statement.lower()
        assert "sell_back_recovery" not in statement


def test_v3f01_edge_table_names_from_settings(serve, monkeypatch):
    sql = serve()
    monkeypatch.setenv("CATALOG", "other")
    monkeypatch.setenv("SCHEMA_GOLD", "gold_x")
    get_progress(50)
    tables = ["fact_worklist", "agg_bu_agreement", "fact_worklist", "fact_worklist"]
    for (statement, _), table in zip(sql.calls, tables, strict=True):
        assert f"FROM other.gold_x.{table}" in statement
        assert "sandbox_others" not in statement


def test_v3f01_edge_difference_statement_on_data(serve):
    """Run the statement on SQLite, which reads this one the same way as the warehouse."""
    sql = serve()
    get_progress(50)
    statement = sql.calls[-1][0].replace(WORKLIST, "fact_worklist")
    keep, sell_back = "KEEP_FUTURE_DEMAND", "SELL_BACK"
    # material, plant, excess, bu_route, bu_agrees, status, final route
    parts = [
        ("accepted-differs", "8200", 90, keep, False, "ACCEPTED", "SCRAP"),
        ("accepted-agrees", "8200", 99, "SCRAP", True, "ACCEPTED", "SCRAP"),
        ("accepted-no-label", "8200", 99, None, None, "ACCEPTED", "SCRAP"),
        ("cm-is-sell-back", "8200", 99, sell_back, True, "ACCEPTED", "SELL_BACK_CM"),
        ("changed-to-vendor", "8200", 80, sell_back, False, "CHANGED", "SELL_BACK_VENDOR"),
        ("changed-from-label", "8200", 70, "SCRAP", True, "CHANGED", keep),
        ("changed-no-label", "8200", 60, None, None, "CHANGED", keep),
        ("rejected", "8200", 50, "SCRAP", True, "REJECTED", None),
        ("open-differs", "8200", 40, keep, False, "OPEN", None),
        ("open-differs", "2900", 40, keep, False, "OPEN", None),
        ("a-open-differs", "8200", 40, keep, False, "OPEN", None),
        ("open-agrees", "8200", 99, "SCRAP", True, "OPEN", None),
        ("open-no-label", "8200", 99, None, None, "OPEN", None),
    ]
    with sqlite3.connect(":memory:") as database:
        database.execute(
            "CREATE TABLE fact_worklist (material, plant, excess_value_eur, bu_route, bu_agrees, "
            "review_status, final_disposition, material_desc, recommended_route, bu_disposition)"
        )
        database.executemany(
            "INSERT INTO fact_worklist VALUES (?, ?, ?, ?, ?, ?, ?, NULL, 'SCRAP', NULL)", parts
        )
        database.row_factory = sqlite3.Row
        rows = [dict(row) for row in database.execute(statement, {"limit": 200})]
        first = [dict(row) for row in database.execute(statement, {"limit": 1})]
    sql._answers.insert(0, (DIFFERENCES_SQL, rows))
    progress = get_progress(200)
    assert [(d.material, d.plant, d.kinds) for d in progress.differences] == [
        ("accepted-differs", "8200", [DIFFERS, ME_DIFFERS]),
        ("changed-to-vendor", "8200", [DIFFERS, CHANGED_OR_REJECTED]),
        ("changed-from-label", "8200", [CHANGED_OR_REJECTED, ME_DIFFERS]),
        ("changed-no-label", "8200", [CHANGED_OR_REJECTED]),
        ("rejected", "8200", [CHANGED_OR_REJECTED]),
        ("a-open-differs", "8200", [DIFFERS]),
        ("open-differs", "2900", [DIFFERS]),
        ("open-differs", "8200", [DIFFERS]),
    ]
    assert progress.differences_total == 8
    # The total counts all differences, also those behind the limit.
    assert [(row["material"], row["differences_total"]) for row in first] == [
        ("accepted-differs", 8)
    ]


# Limit


@pytest.mark.parametrize(
    ("query", "limit"),
    [("", 50), ("?limit=", 50), ("?limit=1", 1), ("?limit=5", 5), ("?limit=200", 200)],
)
def test_v3f01_edge_limit_reaches_the_sql(serve, client, query, limit):
    sql = serve()
    assert client.get(f"/api/progress{query}").status_code == 200
    assert sql.calls[-1][1] == {"limit": limit}


@pytest.mark.parametrize("limit", ["0", "-1", "201", "abc", "1.5", "9" * 5000])
def test_v3f01_edge_invalid_limit(serve, client, limit):
    sql = serve()
    response = client.get("/api/progress", params={"limit": limit})
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid limit"}
    assert sql.calls == []


# Access and errors


@pytest.mark.parametrize("path", ["/api/progress", "/api/progress?limit=0"])
def test_v3f01_edge_needs_a_user_with_a_role(serve, client, monkeypatch, path):
    sql = serve()
    assert TestClient(main.app).get(path).status_code == 401
    # The price group alone gives no access.
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_price_viewers"})
    assert client.get(path).status_code == 403
    assert sql.calls == []


def test_v3f01_edge_warehouse_error_is_503(client, monkeypatch):
    def fail(sql, params=None):
        raise ConnectionError("details of the warehouse")

    monkeypatch.setattr(sql_client, "run_query", fail)
    response = client.get("/api/progress")
    assert response.status_code == 503
    assert response.json() == {"detail": READ_ERROR}


def test_v3f01_edge_unexpected_row_is_not_a_user_error(serve, ic_headers):
    serve(differences=[{**DIFFERENCE, "recommended_route": "UNKNOWN"}])
    client = TestClient(main.app, headers=ic_headers, raise_server_exceptions=False)
    response = client.get("/api/progress")
    assert response.status_code == 500
    assert "1089-829-06" not in response.text


def test_v3f01_edge_api_and_screen_do_not_conflict(serve, ic_headers, monkeypatch, tmp_path):
    serve()
    (tmp_path / "index.html").write_text("<p>frontend</p>")
    monkeypatch.setattr(main, "STATIC_DIR", tmp_path)
    site = TestClient(main.create_app(), headers=ic_headers)
    assert site.get("/progress").text == "<p>frontend</p>"
    assert site.get("/api/progress").json()["open"] == 963
