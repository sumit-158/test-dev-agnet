"""v2/F-03: GET /api/worklist/summary, GET /api/worklist and the reload of a frontend address."""

import pytest
from fastapi.testclient import TestClient

from backend import main
from backend.models import WorklistItem
from backend.repositories import sql_client, worklist_repository
from backend.services import access_service, worklist_service
from backend.services.worklist_service import get_page, get_summary

READ_ERROR = "The data could not be read. Try again."
ME_HEADERS = {"X-Forwarded-Email": "me.test@example.com"}
WORKLIST = "sandbox_others.eo_disposition_gold.fact_worklist"
SCOPE_PART = "sandbox_others.eo_disposition_silver.scope_part"
SOURCE_DATE = "sandbox_others.eo_disposition_gold.dim_source_date"

# Texts that occur in exactly one of the five statements.
TOTALS_SQL = "AS parts_total"
ROUTES_SQL = "GROUP BY recommended_route"
SOURCES_SQL = "dim_source_date"
COUNT_SQL = "AS total "
PAGE_SQL = "AS has_data_gap"

INDEX_HTML = "<p>frontend</p>"


@pytest.fixture
def worklist_rows() -> list[dict]:
    """The three rows of TSD section 12, as the page statement returns them."""
    return [
        {
            "plant": "8200",
            "material": "1300-337-01",
            "material_desc": "INSTL-GP 2HCL/3ETCH/1DEP/2DOP",
            "stock_qty": 7.0,
            "excess_value_eur": 676411.45,
            "recommended_route": "REWORK",
            "rework_possible": True,
            "sell_back_possible": False,
            "keep_possible": True,
            "scrap_possible": True,
            "bu_disposition": "Rework",
            "bu_agrees": True,
            "review_status": "OPEN",
            "has_data_gap": False,
        },
        {
            "plant": "8200",
            "material": "1199-933-01",
            "material_desc": "ASSY-CHAMBER",
            "stock_qty": 6.0,
            "excess_value_eur": 638081.67,
            "recommended_route": "KEEP_FUTURE_DEMAND",
            "rework_possible": False,
            "sell_back_possible": False,
            "keep_possible": True,
            "scrap_possible": True,
            "bu_disposition": "Proposed to Scrap",
            "bu_agrees": False,
            "review_status": "OPEN",
            "has_data_gap": False,
        },
        {
            "plant": "2900",
            "material": "MC106S10200",
            "material_desc": "HEATER",
            "stock_qty": 52.0,
            "excess_value_eur": 1001951.08,
            "recommended_route": "SCRAP",
            "rework_possible": False,
            "sell_back_possible": False,
            "keep_possible": False,
            "scrap_possible": True,
            "bu_disposition": None,
            "bu_agrees": None,
            "review_status": "OPEN",
            "has_data_gap": True,
        },
    ]


@pytest.fixture
def sql(monkeypatch, fake_sql_client):
    monkeypatch.setattr(sql_client, "run_query", fake_sql_client.run_query)
    return fake_sql_client


@pytest.fixture
def summary_sql(sql):
    """Answers of AC-F03-1 and AC-F03-2."""
    sql.add(TOTALS_SQL, [{"parts_total": 963, "excess_eur_total": 43456747.0, "reviewed_parts": 0}])
    sql.add(
        ROUTES_SQL,
        [
            {"route": "SCRAP", "parts": 548, "excess_eur": 24375442.0},
            {"route": "REWORK", "parts": 16, "excess_eur": 1877786.0},
        ],
    )
    sql.add(
        SOURCES_SQL,
        [{"name": "BOM", "date": "2026-11-02"}, {"name": "LE report", "date": "2026-04-30"}],
    )
    return sql


@pytest.fixture
def page_sql(sql, worklist_rows):
    sql.add(COUNT_SQL, [{"total": 3}])
    sql.add(PAGE_SQL, worklist_rows)
    return sql


@pytest.fixture
def client(monkeypatch) -> TestClient:
    """A client whose user is an ME."""
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_me"})
    return TestClient(main.app, headers=ME_HEADERS)


@pytest.fixture
def static_dir(monkeypatch, tmp_path):
    """A built frontend, next to a file that must never be served."""
    static = tmp_path / "static"
    (static / "assets").mkdir(parents=True)
    (static / "index.html").write_text(INDEX_HTML)
    (static / "assets" / "index-abc.js").write_text("run()")
    (static / "logo.svg").write_text("<svg/>")
    (tmp_path / "secret.txt").write_text("secret")
    monkeypatch.setattr(main, "STATIC_DIR", static)
    return static


@pytest.fixture
def site(static_dir, client) -> TestClient:
    return TestClient(main.create_app(), headers=ME_HEADERS)


def read_page(**changes):
    arguments = {
        "plant": None,
        "route": None,
        "status": None,
        "q": None,
        "sort": "excess",
        "direction": "desc",
        "page": 1,
        "page_size": 50,
    }
    return get_page(**{**arguments, **changes})


# Acceptance criteria (FEATURES_V2 v2/F-03 section 8)


def test_f03_ac1_summary_has_four_routes(summary_sql):
    routes = get_summary().routes
    assert [r.route for r in routes] == ["REWORK", "SELL_BACK_CM", "KEEP_FUTURE_DEMAND", "SCRAP"]
    assert [r.parts for r in routes] == [16, 0, 0, 548]
    assert [r.excess_eur for r in routes] == [1877786.0, 0.0, 0.0, 24375442.0]


def test_f03_ac2_totals(summary_sql):
    summary = get_summary()
    assert summary.parts_total == 963
    assert summary.excess_eur_total == 43456747.0
    assert summary.reviewed_parts == 0


def test_f03_ac3_sort_whitelist(page_sql):
    read_page(sort="stock", direction="asc")
    assert "ORDER BY w.stock_qty ASC, w.material ASC" in page_sql.calls[-1][0]


def test_f03_ac4_sort_injection(sql, client):
    with pytest.raises(ValueError, match="^Invalid sort$"):
        read_page(sort="material; DROP TABLE x")
    response = client.get("/api/worklist", params={"sort": "material; DROP TABLE x"})
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid sort"}
    assert sql.calls == []


def test_f03_ac5_filters_to_sql(sql, client, worklist_rows):
    sql.add(COUNT_SQL, [{"total": 1}])
    sql.add(PAGE_SQL, worklist_rows[:1])
    response = client.get("/api/worklist?plant=8200&route=REWORK")
    assert response.status_code == 200
    assert len(sql.calls) == 2
    for _, params in sql.calls:
        assert params["plant"] == "8200"
        assert params["route"] == "REWORK"
    item = response.json()["items"][0]
    assert item["material"] == "1300-337-01"
    assert item["excess_value_eur"] == 676411.45


def test_f03_ac6_page_size_limit(sql, client):
    response = client.get("/api/worklist?page_size=500")
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid page_size"}
    assert sql.calls == []


# Summary


def test_f03_edge_summary_route(summary_sql, client):
    response = client.get("/api/worklist/summary")
    assert response.status_code == 200
    assert response.json() == {
        "parts_total": 963,
        "excess_eur_total": 43456747.0,
        "reviewed_parts": 0,
        "routes": [
            {"route": "REWORK", "parts": 16, "excess_eur": 1877786.0},
            {"route": "SELL_BACK_CM", "parts": 0, "excess_eur": 0.0},
            {"route": "KEEP_FUTURE_DEMAND", "parts": 0, "excess_eur": 0.0},
            {"route": "SCRAP", "parts": 548, "excess_eur": 24375442.0},
        ],
        "sources": [
            {"name": "BOM", "date": "2026-11-02"},
            {"name": "LE report", "date": "2026-04-30"},
        ],
    }


def test_f03_edge_summary_statements(summary_sql):
    get_summary()
    assert [" ".join(statement.split()) for statement, _ in summary_sql.calls] == [
        "SELECT COUNT(*) AS parts_total, SUM(excess_value_eur) AS excess_eur_total, "
        f"COUNT_IF(review_status <> 'OPEN') AS reviewed_parts FROM {WORKLIST}",
        "SELECT recommended_route AS route, COUNT(*) AS parts, SUM(excess_value_eur) AS excess_eur "
        f"FROM {WORKLIST} GROUP BY recommended_route",
        "SELECT source_name AS name, CAST(source_date AS STRING) AS date "
        f"FROM {SOURCE_DATE} ORDER BY source_name",
    ]


def test_f03_edge_summary_of_empty_worklist(sql):
    sql.add(TOTALS_SQL, [{"parts_total": 0, "excess_eur_total": None, "reviewed_parts": 0}])
    sql.add(ROUTES_SQL, [{"route": "SCRAP", "parts": 1, "excess_eur": None}])
    sql.add(SOURCES_SQL, [])
    summary = get_summary()
    assert summary.excess_eur_total == 0.0
    assert summary.routes[3].excess_eur == 0.0
    assert summary.sources == []


# Page: statements and parameters


def test_f03_edge_page_statements(page_sql):
    read_page(plant="2900", status="OPEN", page=3, page_size=20)
    source = (
        f"FROM {WORKLIST} w JOIN {SCOPE_PART} s ON s.plant = w.plant AND s.material = w.material "
        "WHERE (:plant IS NULL OR w.plant = :plant) "
        "AND (:route IS NULL OR w.recommended_route = :route) "
        "AND (:status IS NULL OR w.review_status = :status) "
        r"AND (:q IS NULL OR lower(w.material) LIKE concat('%', lower(:q), '%') ESCAPE '\\' "
        r"OR lower(w.material_desc) LIKE concat('%', lower(:q), '%') ESCAPE '\\')"
    )
    filters = {"plant": "2900", "route": None, "status": "OPEN", "q": None}
    (count_sql, count_params), (rows_sql, rows_params) = page_sql.calls
    assert " ".join(count_sql.split()) == f"SELECT COUNT(*) AS total {source}"
    assert count_params == filters
    assert " ".join(rows_sql.split()) == (
        "SELECT w.plant, w.material, w.material_desc, w.stock_qty, w.excess_value_eur, "
        "w.recommended_route, w.rework_possible, w.sell_back_possible, w.keep_possible, "
        "w.scrap_possible, w.bu_disposition, w.bu_agrees, w.review_status, "
        f"(NOT s.has_sd_row) AS has_data_gap {source} "
        "ORDER BY w.excess_value_eur DESC, w.material ASC, w.plant ASC LIMIT :limit OFFSET :offset"
    )
    assert rows_params == {**filters, "limit": 20, "offset": 40}


@pytest.mark.parametrize("sort", ["part", "stock", "excess"])
@pytest.mark.parametrize("direction", ["asc", "desc"])
def test_f03_edge_order_is_stable(page_sql, client, sort, direction):
    client.get("/api/worklist", params={"sort": sort, "dir": direction})
    column = {"part": "w.material", "stock": "w.stock_qty", "excess": "w.excess_value_eur"}[sort]
    order = f"ORDER BY {column} {direction.upper()}, w.material ASC, w.plant ASC"
    assert order in page_sql.calls[-1][0]


def test_f03_edge_repository_refuses_unknown_order(sql):
    for sort, direction in [("w.material", "asc"), ("part", "ASC; DROP TABLE x")]:
        with pytest.raises(KeyError):
            worklist_repository.fetch_page(None, None, None, None, sort, direction, 50, 0)
    assert sql.calls == []


@pytest.mark.parametrize(
    ("q", "escaped"),
    [
        ("100%", r"100\%"),
        ("a_b", r"a\_b"),
        ("a\\b", r"a\\b"),
        ("\\%", r"\\\%"),
        ("O'Ring", "O'Ring"),
        ("%" * 60, r"\%" * 60),
    ],
)
def test_f03_edge_search_is_literal(page_sql, client, q, escaped):
    assert client.get("/api/worklist", params={"q": q}).status_code == 200
    assert [params["q"] for _, params in page_sql.calls] == [escaped, escaped]
    assert all(q not in statement for statement, _ in page_sql.calls)


# Page: response


def test_f03_edge_page_response(page_sql, client, worklist_rows):
    response = client.get("/api/worklist")
    assert response.status_code == 200
    assert response.json() == {"total": 3, "page": 1, "page_size": 50, "items": worklist_rows}
    assert response.json()["items"][2]["bu_agrees"] is None


def test_f03_edge_page_beyond_the_end(sql, client):
    sql.add(COUNT_SQL, [{"total": 963}])
    sql.add(PAGE_SQL, [])
    response = client.get("/api/worklist?page=99")
    assert response.status_code == 200
    assert response.json() == {"total": 963, "page": 99, "page_size": 50, "items": []}
    assert sql.calls[-1][1]["offset"] == 4900


def test_f03_edge_huge_page_keeps_the_offset_an_int(sql, client):
    sql.add(COUNT_SQL, [{"total": 963}])
    sql.add(PAGE_SQL, [])
    response = client.get("/api/worklist?page=99999999999")
    assert response.status_code == 200
    assert response.json()["page"] == 99999999999
    assert sql.calls[-1][1]["offset"] == 1_000_000_000


def test_f03_edge_no_result(sql, client):
    sql.add(COUNT_SQL, [{"total": 0}])
    sql.add(PAGE_SQL, [])
    response = client.get("/api/worklist?q=zzz")
    assert response.status_code == 200
    assert response.json() == {"total": 0, "page": 1, "page_size": 50, "items": []}


def test_f03_edge_item_never_holds_a_price(page_sql, client, worklist_rows):
    page_sql._answers.insert(0, (PAGE_SQL, [{**worklist_rows[0], "unit_price": 12.5}]))
    assert set(client.get("/api/worklist").json()["items"][0]) == set(worklist_rows[0])
    assert not [name for name in WorklistItem.model_fields if "price" in name]


# Page: query values


def test_f03_edge_empty_values_count_as_not_given(page_sql, client):
    response = client.get("/api/worklist?plant=&route=&status=&q=&sort=&dir=&page=&page_size=")
    assert response.status_code == 200
    statement, params = page_sql.calls[-1]
    assert "ORDER BY w.excess_value_eur DESC," in statement
    assert params == {
        "plant": None,
        "route": None,
        "status": None,
        "q": None,
        "limit": worklist_service.DEFAULT_PAGE_SIZE,
        "offset": 0,
    }


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("plant", "8300"),
        ("route", "FOO"),
        ("route", "SELL_BACK_VENDOR"),
        ("status", "open"),
        ("q", "x" * 61),
        ("sort", "w.material"),
        ("dir", "ASC"),
        ("dir", "sideways"),
        ("page", "0"),
        ("page", "-1"),
        ("page", "1.5"),
        ("page", "abc"),
        ("page", "9" * 5000),
        ("page_size", "0"),
        ("page_size", "201"),
        ("page_size", "abc"),
    ],
)
def test_f03_edge_invalid_value_is_named(sql, client, name, value):
    response = client.get("/api/worklist", params={name: value})
    assert response.status_code == 422
    assert response.json() == {"detail": f"Invalid {name}"}
    assert sql.calls == []


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("plant", "8200"),
        ("plant", "2900"),
        ("route", "SELL_BACK_CM"),
        ("route", "KEEP_FUTURE_DEMAND"),
        ("status", "OPEN"),
        ("status", "ACCEPTED"),
        ("status", "CHANGED"),
        ("status", "REJECTED"),
        ("q", "x"),
        ("q", "x" * 60),
        ("page_size", "1"),
        ("page_size", "200"),
    ],
)
def test_f03_edge_allowed_value_reaches_the_sql(page_sql, client, name, value):
    assert client.get("/api/worklist", params={name: value}).status_code == 200
    parameter = "limit" if name == "page_size" else name
    assert str(page_sql.calls[-1][1][parameter]) == value


def test_f03_edge_service_refuses_empty_search(sql):
    with pytest.raises(ValueError, match="^Invalid q$"):
        read_page(q="")


# Access and errors


@pytest.mark.parametrize("path", ["/api/worklist/summary", "/api/worklist", "/api/worklist?page=x"])
def test_f03_edge_routes_need_a_user_with_a_role(sql, client, monkeypatch, path):
    assert TestClient(main.app).get(path).status_code == 401
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: set())
    assert client.get(path).status_code == 403
    assert sql.calls == []


@pytest.mark.parametrize("path", ["/api/worklist/summary", "/api/worklist"])
def test_f03_edge_warehouse_error_is_503(client, monkeypatch, path):
    def fail(sql, params=None):
        raise ConnectionError("details of the warehouse")

    monkeypatch.setattr(sql_client, "run_query", fail)
    response = client.get(path)
    assert response.status_code == 503
    assert response.json() == {"detail": READ_ERROR}


def test_f03_edge_unexpected_row_is_not_a_user_error(sql, client, worklist_rows):
    sql.add(COUNT_SQL, [{"total": 1}])
    sql.add(PAGE_SQL, [{**worklist_rows[0], "recommended_route": "UNKNOWN"}])
    response = TestClient(main.app, headers=ME_HEADERS, raise_server_exceptions=False).get(
        "/api/worklist"
    )
    assert response.status_code == 500
    assert "1300-337-01" not in response.text


# Direct open or reload of a frontend address


@pytest.mark.parametrize(
    "path", ["/progress", "/parts/8200/1300-337-01", "/parts/8200/1300.337.js", "/apiary"]
)
def test_f03_edge_reload_returns_the_frontend(site, path):
    response = site.get(path)
    assert response.status_code == 200
    assert response.text == INDEX_HTML
    assert response.headers["content-type"].startswith("text/html")
    head = site.head(path)
    assert head.status_code == 200
    assert head.text == ""


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_f03_edge_reload_only_for_get_and_head(site, method):
    assert site.request(method, "/progress").status_code == 405


@pytest.mark.parametrize(
    "path", ["/api", "/api/", "/api/unknown", "/api/other/8200/1300-337-01/x", "//api/unknown"]
)
def test_f03_edge_reload_never_for_unknown_api(site, path):
    # A full address, because a path that starts with // would be read as a host name.
    response = site.get(f"http://testserver{path}")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_f03_edge_reload_keeps_api_answers(site, page_sql, monkeypatch):
    assert site.get("/api/me").json()["roles"] == ["ME"]
    assert site.get("/api/worklist").json()["total"] == 3
    assert site.get("/api/worklist?route=FOO").status_code == 422
    assert site.post("/api/worklist").status_code == 405
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: set())
    assert site.get("/api/worklist").status_code == 403
    assert TestClient(site.app).get("/api/worklist").status_code == 401


@pytest.mark.parametrize("path", ["/assets", "/assets/", "/assets/index-old.js", "/assets/a/b"])
def test_f03_edge_reload_missing_asset_is_404(site, path):
    response = site.get(path)
    assert response.status_code == 404
    assert INDEX_HTML not in response.text


def test_f03_edge_reload_real_files_as_before(site):
    asset = site.get("/assets/index-abc.js")
    assert (asset.status_code, asset.text) == (200, "run()")
    assert "cache-control" not in asset.headers
    etag = {"If-None-Match": asset.headers["etag"]}
    assert site.get("/assets/index-abc.js", headers=etag).status_code == 304
    logo = site.get("/logo.svg")
    assert (logo.status_code, logo.text) == (200, "<svg/>")
    assert "cache-control" not in logo.headers


@pytest.mark.parametrize("path", ["/", "/index.html", "/progress"])
def test_f03_edge_reload_index_is_not_cached(site, path):
    first = site.get(path)
    assert first.text == INDEX_HTML
    assert first.headers["cache-control"] == "no-cache"
    # The file date and size can stay the same over a deployment, so there is never a 304.
    again = site.get(
        path,
        headers={
            "If-None-Match": first.headers["etag"],
            "If-Modified-Since": first.headers["last-modified"],
        },
    )
    assert (again.status_code, again.text) == (200, INDEX_HTML)


@pytest.mark.parametrize(
    "path",
    [
        "/%2e%2e/secret.txt",
        "/parts/%2e%2e/%2e%2e/secret.txt",
        "/..%2fsecret.txt",
        "/api/%2e%2e/progress",
        "/assets/%2e%2e/progress",
        "/progress/%2e%2e/api/unknown",
    ],
)
def test_f03_edge_reload_no_path_traversal(site, path):
    response = site.get(path)
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_f03_edge_reload_without_static_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "STATIC_DIR", tmp_path / "missing")
    client = TestClient(main.create_app())
    assert client.get("/progress").status_code == 404


def test_f03_edge_reload_without_index(site, static_dir):
    (static_dir / "index.html").unlink()
    assert site.get("/progress").status_code == 404
