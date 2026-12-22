"""v2/F-06: POST and GET /api/parts/{plant}/{material}/decisions."""

import logging
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backend import main
from backend.models import DecisionIn
from backend.repositories import decision_repository, sql_client
from backend.services import access_service, decision_service
from backend.services.access_service import UserContext
from backend.services.decision_service import (
    STATUS_OF,
    StaleRecommendation,
    list_decisions,
    save_decision,
)

NOT_ME = "Only Manufacturing Engineers can save a decision."
NOT_IN_SCOPE = "This part is not in the PoC scope."
STALE = (
    "The recommendation changed since you opened this part. Reload the part and review it again."
)
ACCEPT_ROUTE = "Accepting keeps the recommended route."
CHANGE_ROUTE = "Pick a route that differs from the recommendation."
COMMENT = "Add a comment of 3 to 1,000 characters."
REJECT_ROUTE = "A rejection has no replacement route."
TARGET_ROUTE = "A rework target needs the route Rework."
TARGET_DEMAND = "Pick a rework target that has demand."
READ_ERROR = {"detail": "The data could not be read. Try again."}

EMAIL = "me.test@example.com"
ME_HEADERS = {"X-Forwarded-Email": EMAIL}
PART = ("8200", "1300-337-01")
URL = "/api/parts/8200/1300-337-01/decisions"
T03 = "sandbox_others.eo_disposition_silver.where_used_target"
T05 = "sandbox_others.eo_disposition_gold.fact_recommendation"
T12 = "sandbox_others.eo_disposition_poc.disposition_decision"
REASON = "Rework applies: 9 of 10 parts have demand"

# Texts that occur in exactly one of the five statements.
RECOMMENDATION_SQL = "fact_recommendation"
TARGET_SQL = "where_used_target"
INSERT_SQL = "INSERT INTO"
DECIDED_AT_SQL = "WHERE decision_id = :decision_id"
HISTORY_SQL = "LIMIT 50"

# The bodies of AC-F06-1 and AC-F06-2.
ACCEPT = {
    "me_decision": "ACCEPTED",
    "final_route": None,
    "selected_candidate_pn": "1210-288-01",
    "comment": "Matches the rework list",
    "seen_recommended_route": "REWORK",
}
CHANGE = {
    "me_decision": "MODIFIED",
    "final_route": "SCRAP",
    "selected_candidate_pn": None,
    "comment": "Supplier quote too high",
    "seen_recommended_route": "REWORK",
}
REJECT = {**CHANGE, "me_decision": "REJECTED", "final_route": None}


def make_row(decided_at: str, **changes) -> dict:
    """One row of T-12, with the columns of the history statement."""
    return {
        "decision_id": f"id-{decided_at}",
        "decided_at": decided_at,
        "decided_by": EMAIL,
        "me_decision": "MODIFIED",
        "recommended_disposition": "REWORK",
        "final_disposition": "SCRAP",
        "selected_candidate_pn": None,
        "decision_comments": "Supplier quote too high",
        **changes,
    }


@pytest.fixture(autouse=True)
def sql(monkeypatch, fake_sql_client):
    """The fake for every test of this file: nobody may clean up T-12, so nothing may reach it.
    The two logins to Databricks are blocked too, for a test that forgets a fixture."""

    def block_login():
        raise AssertionError("a unit test tried to reach Databricks")

    monkeypatch.setattr(sql_client, "_get_sdk_config", block_login)
    monkeypatch.setattr(access_service, "WorkspaceClient", block_login)
    monkeypatch.setattr(sql_client, "run_query", fake_sql_client.run_query)
    return fake_sql_client


@pytest.fixture
def serve(sql):
    """Let the warehouse answer. An insert always works, so a test that finds none in the calls
    proves that the code did not try."""

    def add_answers(route="REWORK", targets=1, decided_at="2026-12-22 07:42:58.061725", history=()):
        sql._answers.clear()
        sql.add(INSERT_SQL, [{"num_affected_rows": 1, "num_inserted_rows": 1}])
        sql.add(
            RECOMMENDATION_SQL, [{"recommended_route": route, "reason": REASON}] if route else []
        )
        sql.add(TARGET_SQL, [{"n": targets}])
        sql.add(DECIDED_AT_SQL, [{"decided_at": decided_at}])
        sql.add(HISTORY_SQL, list(history))

    add_answers()
    return add_answers


@pytest.fixture
def fail(sql, serve, monkeypatch):
    """Let the statement that contains the given text fail."""

    def add_failure(failing: str) -> None:
        def run_query(statement, params=None):
            rows = sql.run_query(statement, params)
            if failing in statement:
                raise ConnectionError(f"details of the warehouse, {EMAIL}")
            return rows

        monkeypatch.setattr(sql_client, "run_query", run_query)

    return add_failure


@pytest.fixture
def me(user_me) -> UserContext:
    return UserContext(**{**user_me, "roles": tuple(user_me["roles"])})


@pytest.fixture
def ic(user_ic) -> UserContext:
    return UserContext(**{**user_ic, "roles": tuple(user_ic["roles"])})


@pytest.fixture
def client(monkeypatch) -> TestClient:
    """A client whose user is an ME."""
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_me"})
    return TestClient(main.app, headers=ME_HEADERS)


def find_inserts(sql) -> list[dict]:
    """The parameters of every statement that is not a read."""
    return [params for text, params in sql.calls if not text.split()[0] == "SELECT"]


def save(user: UserContext, body: dict, part=PART, **changes):
    return save_decision(*part, DecisionIn(**{**body, **changes}), user)


# Acceptance criteria (FEATURES_V2 v2/F-06 section 8)


def test_f06_ac1_accept(sql, serve, me):
    saved = save(me, ACCEPT)
    assert saved.review_status == "ACCEPTED"
    (params,) = find_inserts(sql)
    assert params["me_decision"] == "ACCEPTED"
    assert params["final_disposition"] == "REWORK"
    assert params["decided_by"] == "me.test@example.com"


def test_f06_ac2_change(sql, serve, me):
    assert save(me, CHANGE).review_status == "CHANGED"
    (params,) = find_inserts(sql)
    assert params["final_disposition"] == "SCRAP"


def test_f06_ac3_reject_needs_comment(sql, serve, me, client):
    with pytest.raises(ValueError) as caught:
        save(me, REJECT, comment="no")
    assert str(caught.value) == "Add a comment of 3 to 1,000 characters."
    response = client.post(URL, json={**REJECT, "comment": "no"})
    assert response.status_code == 422
    assert response.json() == {"detail": "Add a comment of 3 to 1,000 characters."}
    assert find_inserts(sql) == []


def test_f06_ac4_stale(sql, serve, me, client):
    with pytest.raises(StaleRecommendation):
        save(me, ACCEPT, seen_recommended_route="SCRAP")
    response = client.post(URL, json={**ACCEPT, "seen_recommended_route": "SCRAP"})
    assert response.status_code == 409
    assert response.json() == {"detail": STALE}
    assert find_inserts(sql) == []


def test_f06_ac5_ic_denied(sql, serve, ic, client, monkeypatch):
    with pytest.raises(PermissionError) as caught:
        save(ic, ACCEPT)
    assert str(caught.value) == "Only Manufacturing Engineers can save a decision."
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_ic"})
    response = client.post(URL, json=ACCEPT)
    assert response.status_code == 403
    assert response.json() == {"detail": "Only Manufacturing Engineers can save a decision."}
    assert sql.calls == []


def test_f06_ac6_history_order(serve):
    # In the order of the statement, which test_f06_edge_statements checks.
    hours = ["2026-12-10T10:00:00", "2026-12-10T09:00:00", "2026-12-10T08:00:00"]
    serve(history=[make_row(hour) for hour in hours])
    items = list_decisions(*PART).items
    assert items[0].decided_at == "2026-12-10T10:00:00"
    assert [item.decided_at for item in items] == hours
    assert [item.final_route for item in items] == ["SCRAP"] * 3


def test_f06_ac7_append_only():
    source = Path(decision_repository.__file__).read_text(encoding="utf-8")
    assert "INSERT INTO " in source
    for word in ("UPDATE ", "DELETE ", "MERGE "):
        assert word not in source.upper()


def test_f06_ac8_candidate_needs_demand(sql, serve, me):
    serve(targets=0)
    with pytest.raises(ValueError) as caught:
        save(me, ACCEPT, ("8200", "1240-730-01"), selected_candidate_pn="1272-083-01")
    assert str(caught.value) == "Pick a rework target that has demand."
    params = {"plant": "8200", "material": "1240-730-01", "target_id": "1272-083-01"}
    assert params in [asked for _, asked in sql.calls]
    assert find_inserts(sql) == []


# Statements


def test_f06_edge_statements(sql, serve, me):
    decision_id = save(me, ACCEPT).decision_id
    list_decisions(*PART)
    part = {"plant": "8200", "material": "1300-337-01"}
    assert [(" ".join(text.split()), params) for text, params in sql.calls] == [
        (
            f"SELECT recommended_route, reason FROM {T05} "
            "WHERE plant = :plant AND material = :material",
            part,
        ),
        (
            f"SELECT COUNT(*) AS n FROM {T03} WHERE plant = :plant AND material = :material "
            "AND target_id = :target_id AND has_demand",
            {**part, "target_id": "1210-288-01"},
        ),
        (
            f"INSERT INTO {T12} (decision_id, plant, material, recommended_disposition, "
            "recommendation_reason, me_decision, final_disposition, selected_candidate_pn, "
            "decision_comments, decided_by, decided_at) "
            "VALUES (:decision_id, :plant, :material, :recommended_disposition, "
            ":recommendation_reason, :me_decision, :final_disposition, :selected_candidate_pn, "
            ":decision_comments, :decided_by, current_timestamp())",
            {
                "decision_id": decision_id,
                **part,
                "recommended_disposition": "REWORK",
                "recommendation_reason": REASON,
                "me_decision": "ACCEPTED",
                "final_disposition": "REWORK",
                "selected_candidate_pn": "1210-288-01",
                "decision_comments": "Matches the rework list",
                "decided_by": EMAIL,
            },
        ),
        (
            f"SELECT CAST(decided_at AS STRING) AS decided_at FROM {T12} "
            "WHERE decision_id = :decision_id",
            {"decision_id": decision_id},
        ),
        (
            "SELECT decision_id, CAST(decided_at AS STRING) AS decided_at, decided_by, "
            "me_decision, recommended_disposition, final_disposition, selected_candidate_pn, "
            f"decision_comments FROM {T12} WHERE plant = :plant AND material = :material "
            "ORDER BY decided_at DESC, decision_id DESC LIMIT 50",
            part,
        ),
    ]


def test_f06_edge_values_are_parameters(sql, serve, client):
    text = "x'); DROP TABLE t; --"
    body = {**ACCEPT, "comment": text, "selected_candidate_pn": text}
    assert client.post(f"/api/parts/8200/{text}/decisions", json=body).status_code == 201
    assert all("DROP" not in statement for statement, _ in sql.calls)
    (params,) = find_inserts(sql)
    assert params["material"] == params["decision_comments"] == text


# API-06: the answer and the stored row


@pytest.mark.parametrize(
    ("body", "status", "final_route"),
    [(ACCEPT, "ACCEPTED", "REWORK"), (CHANGE, "CHANGED", "SCRAP"), (REJECT, "REJECTED", None)],
)
def test_f06_edge_saved_response(sql, serve, client, body, status, final_route):
    response = client.post(URL, json=body)
    assert response.status_code == 201
    (params,) = find_inserts(sql)
    assert response.json() == {
        "decision_id": params["decision_id"],
        "review_status": status,
        "decided_at": "2026-12-22T07:42:58.061725",
    }
    assert str(uuid.UUID(params["decision_id"], version=4)) == params["decision_id"]
    assert params["me_decision"] == body["me_decision"]
    assert params["final_disposition"] == final_route
    assert params["selected_candidate_pn"] == body["selected_candidate_pn"]
    assert STATUS_OF[body["me_decision"]] == status


def test_f06_edge_change_to_vendor_sell_back(sql, serve, client):
    response = client.post(URL, json={**CHANGE, "final_route": "SELL_BACK_VENDOR"})
    assert response.status_code == 201
    assert response.json()["review_status"] == "CHANGED"
    assert find_inserts(sql)[0]["final_disposition"] == "SELL_BACK_VENDOR"


@pytest.mark.parametrize("route", ["REWORK", "SELL_BACK_CM", "KEEP_FUTURE_DEMAND", "SCRAP"])
@pytest.mark.parametrize("named", [True, False])
def test_f06_edge_accept_each_route(sql, serve, client, route, named):
    # Accepting may name the recommended route again.
    serve(route=route)
    body = {
        "me_decision": "ACCEPTED",
        "final_route": route if named else None,
        "seen_recommended_route": route,
    }
    assert client.post(URL, json=body).status_code == 201
    (params,) = find_inserts(sql)
    assert params["recommended_disposition"] == params["final_disposition"] == route


def test_f06_edge_change_to_rework_with_a_target(sql, serve, client):
    serve(route="SCRAP")
    body = {
        **CHANGE,
        "final_route": "REWORK",
        "selected_candidate_pn": " 1210-288-01 ",
        "seen_recommended_route": "SCRAP",
    }
    assert client.post(URL, json=body).status_code == 201
    (params,) = find_inserts(sql)
    assert params["recommended_disposition"] == "SCRAP"
    assert params["final_disposition"] == "REWORK"
    assert params["selected_candidate_pn"] == "1210-288-01"


@pytest.mark.parametrize("body", [ACCEPT, CHANGE, REJECT])
@pytest.mark.parametrize("target", [None, "", "  "])
def test_f06_edge_empty_target_is_null(sql, serve, client, body, target):
    assert client.post(URL, json={**body, "selected_candidate_pn": target}).status_code == 201
    assert find_inserts(sql)[0]["selected_candidate_pn"] is None
    assert all(TARGET_SQL not in statement for statement, _ in sql.calls)


@pytest.mark.parametrize(
    ("comment", "stored"),
    [(None, None), ("", None), (" \n ", None), ("a", "a"), (" ok ", "ok"), ("x" * 1000,) * 2],
)
def test_f06_edge_accept_comment(sql, serve, client, comment, stored):
    assert client.post(URL, json={**ACCEPT, "comment": comment}).status_code == 201
    assert find_inserts(sql)[0]["decision_comments"] == stored


@pytest.mark.parametrize("body", [CHANGE, REJECT])
@pytest.mark.parametrize("length", [3, 1000])
def test_f06_edge_comment_length_allowed(sql, serve, client, body, length):
    response = client.post(URL, json={**body, "comment": f"  {'x' * length}\n"})
    assert response.status_code == 201
    assert find_inserts(sql)[0]["decision_comments"] == "x" * length


def test_f06_edge_optional_keys_may_be_missing(sql, serve, client):
    body = {"me_decision": "ACCEPTED", "seen_recommended_route": "REWORK"}
    assert client.post(URL, json=body).status_code == 201
    (params,) = find_inserts(sql)
    assert params["selected_candidate_pn"] is params["decision_comments"] is None


def test_f06_edge_stored_facts_never_come_from_the_request(sql, serve, client):
    extra = {
        "decision_id": "mine",
        "decided_by": "other@example.com",
        "recommended_disposition": "SCRAP",
        "recommendation_reason": "mine",
    }
    assert client.post(URL, json={**ACCEPT, **extra}).status_code == 201
    (params,) = find_inserts(sql)
    assert not set(extra.values()) & set(params.values())
    assert params["recommendation_reason"] == REASON


def test_f06_edge_second_decision_is_appended(sql, serve, client):
    first = client.post(URL, json=ACCEPT)
    second = client.post(URL, json=CHANGE)
    assert first.status_code == second.status_code == 201
    inserts = find_inserts(sql)
    assert [params["me_decision"] for params in inserts] == ["ACCEPTED", "MODIFIED"]
    assert first.json()["decision_id"] != second.json()["decision_id"]


# API-06: every row of the validation table in section 5

TOO_LONG = "x" * 1001


@pytest.mark.parametrize(
    ("body", "changes", "message"),
    [
        (ACCEPT, {"final_route": "SCRAP"}, ACCEPT_ROUTE),
        (ACCEPT, {"final_route": "SELL_BACK_VENDOR"}, ACCEPT_ROUTE),
        (CHANGE, {"final_route": None}, CHANGE_ROUTE),
        (CHANGE, {"final_route": "REWORK"}, CHANGE_ROUTE),
        *(
            (body, {"comment": comment}, COMMENT)
            for body in (CHANGE, REJECT)
            for comment in (None, "", "  ", "no", "  no  ", TOO_LONG)
        ),
        (ACCEPT, {"comment": TOO_LONG}, COMMENT),
        (REJECT, {"final_route": "SCRAP"}, REJECT_ROUTE),
        (REJECT, {"final_route": "REWORK"}, REJECT_ROUTE),
        (CHANGE, {"selected_candidate_pn": "1210-288-01"}, TARGET_ROUTE),
        (REJECT, {"selected_candidate_pn": "1210-288-01"}, TARGET_ROUTE),
    ],
)
def test_f06_edge_validation(sql, serve, client, body, changes, message):
    response = client.post(URL, json={**body, **changes})
    assert response.status_code == 422
    assert response.json() == {"detail": message}
    assert find_inserts(sql) == []


def test_f06_edge_accepted_route_decides_about_the_target(sql, serve, client):
    serve(route="SCRAP")
    response = client.post(URL, json={**ACCEPT, "seen_recommended_route": "SCRAP"})
    assert (response.status_code, response.json()) == (422, {"detail": TARGET_ROUTE})
    assert find_inserts(sql) == []


def test_f06_edge_changed_route_needs_a_target_with_demand(sql, serve, client):
    serve(route="SCRAP", targets=0)
    body = {
        **ACCEPT,
        "me_decision": "MODIFIED",
        "final_route": "REWORK",
        "seen_recommended_route": "SCRAP",
    }
    response = client.post(URL, json=body)
    assert (response.status_code, response.json()) == (422, {"detail": TARGET_DEMAND})
    assert find_inserts(sql) == []


# Two violations at once: the earlier row of the table answers.
@pytest.mark.parametrize(
    ("group", "route", "body", "status", "message"),
    [
        ("eo_poc_ic", None, ACCEPT, 403, NOT_ME),
        ("eo_poc_ic", "SCRAP", ACCEPT, 403, NOT_ME),
        ("eo_poc_ic", "REWORK", {**CHANGE, "comment": None}, 403, NOT_ME),
        ("eo_poc_me", None, {**CHANGE, "final_route": None}, 404, NOT_IN_SCOPE),
        ("eo_poc_me", "SCRAP", {**CHANGE, "final_route": None}, 409, STALE),
        ("eo_poc_me", "SCRAP", {**REJECT, "comment": None}, 409, STALE),
        (
            "eo_poc_me",
            "REWORK",
            {**ACCEPT, "final_route": "SCRAP", "comment": TOO_LONG},
            422,
            ACCEPT_ROUTE,
        ),
        (
            "eo_poc_me",
            "REWORK",
            {**CHANGE, "final_route": None, "comment": None},
            422,
            CHANGE_ROUTE,
        ),
        ("eo_poc_me", "REWORK", {**REJECT, "final_route": "SCRAP", "comment": "no"}, 422, COMMENT),
        ("eo_poc_me", "REWORK", {**ACCEPT, "comment": TOO_LONG}, 422, COMMENT),
        (
            "eo_poc_me",
            "REWORK",
            {**REJECT, "final_route": "SCRAP", "selected_candidate_pn": "x"},
            422,
            REJECT_ROUTE,
        ),
        ("eo_poc_me", "REWORK", {**CHANGE, "selected_candidate_pn": "x"}, 422, TARGET_ROUTE),
    ],
)
def test_f06_edge_validation_order(
    sql, serve, client, monkeypatch, group, route, body, status, message
):
    serve(route=route, targets=0)
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {group})
    response = client.post(URL, json=body)
    assert (response.status_code, response.json()) == (status, {"detail": message})
    assert find_inserts(sql) == []


@pytest.mark.parametrize(
    "changes",
    [
        {"me_decision": "CHANGED"},
        {"me_decision": None},
        {"final_route": "KEEP"},
        {"seen_recommended_route": "SELL_BACK_VENDOR"},
        {"seen_recommended_route": None},
        {"comment": 5},
    ],
)
def test_f06_edge_body_outside_the_model(sql, serve, client, changes):
    response = client.post(URL, json={**ACCEPT, **changes})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"][:2] == ["body", *changes]
    assert sql.calls == []


@pytest.mark.parametrize("content", ["", "{", "[]", '{"me_decision": "ACCEPTED"}'])
def test_f06_edge_body_that_is_no_decision(sql, serve, client, content):
    response = client.post(URL, content=content, headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert sql.calls == []


# API-06: errors of the warehouse


@pytest.mark.parametrize("failing", [RECOMMENDATION_SQL, TARGET_SQL])
def test_f06_edge_read_error_is_503_and_nothing_is_written(sql, fail, client, failing):
    fail(failing)
    response = client.post(URL, json=ACCEPT)
    assert (response.status_code, response.json()) == (503, READ_ERROR)
    assert find_inserts(sql) == []


def test_f06_edge_insert_error_is_503(sql, fail, client):
    fail(INSERT_SQL)
    response = client.post(URL, json=ACCEPT)
    assert (response.status_code, response.json()) == (503, READ_ERROR)
    # One try only: a second one could store the decision twice.
    assert len(find_inserts(sql)) == 1
    assert all(DECIDED_AT_SQL not in statement for statement, _ in sql.calls)


@pytest.mark.parametrize("defect", ["error", "no row", "no value"])
def test_f06_edge_saved_although_decided_at_cannot_be_read(
    sql, serve, fail, client, caplog, defect
):
    if defect == "error":
        fail(DECIDED_AT_SQL)
    elif defect == "no value":
        serve(decided_at=None)
    else:
        sql._answers.insert(0, (DECIDED_AT_SQL, []))
    before = datetime.now(UTC).replace(tzinfo=None)
    response = client.post(URL, json=ACCEPT)
    after = datetime.now(UTC).replace(tzinfo=None)
    assert response.status_code == 201
    (params,) = find_inserts(sql)
    assert response.json()["decision_id"] == params["decision_id"]
    decided_at = datetime.fromisoformat(response.json()["decided_at"])
    assert decided_at.tzinfo is None
    assert before <= decided_at <= after
    (record,) = [r for r in caplog.records if r.name == decision_service.__name__]
    error_type = {"error": "ConnectionError", "no row": "IndexError", "no value": "AttributeError"}
    assert error_type[defect] in record.getMessage()
    assert record.exc_info is None
    assert "details of the warehouse" not in caplog.text


# API-07


def test_f06_edge_history_response(serve, client):
    rows = [
        make_row(
            "2026-12-22 07:42:58.061725",
            decision_id="d-3",
            me_decision="ACCEPTED",
            final_disposition="REWORK",
            selected_candidate_pn="1210-288-01",
            decision_comments=None,
        ),
        make_row("2026-12-22 07:42:58", decision_id="d-2", final_disposition="SELL_BACK_VENDOR"),
        make_row("2026-12-21 23:00:00.5", me_decision="REJECTED", final_disposition=None),
    ]
    serve(history=rows)
    response = client.get(URL)
    assert response.status_code == 200
    assert list(response.json()) == ["items"]
    items = response.json()["items"]
    assert items[0] == {
        "decision_id": "d-3",
        "decided_at": "2026-12-22T07:42:58.061725",
        "decided_by": EMAIL,
        "me_decision": "ACCEPTED",
        "recommended_route": "REWORK",
        "final_route": "REWORK",
        "selected_candidate_pn": "1210-288-01",
        "comment": None,
    }
    assert items[1]["decided_at"] == "2026-12-22T07:42:58"
    assert items[1]["final_route"] == "SELL_BACK_VENDOR"
    assert items[1]["comment"] == "Supplier quote too high"
    assert items[2]["decided_at"] == "2026-12-21T23:00:00.5"
    assert (items[2]["me_decision"], items[2]["final_route"]) == ("REJECTED", None)


def test_f06_edge_history_is_empty(serve, client):
    response = client.get(URL)
    assert (response.status_code, response.json()) == (200, {"items": []})


def test_f06_edge_history_at_most_50(serve, client):
    serve(history=[make_row("2026-12-10 08:00:00", decision_id=str(no)) for no in range(51)])
    items = client.get(URL).json()["items"]
    assert [item["decision_id"] for item in items] == [str(no) for no in range(50)]


def test_f06_edge_history_error_is_503(fail, client):
    fail(HISTORY_SQL)
    response = client.get(URL)
    assert (response.status_code, response.json()) == (503, READ_ERROR)


def test_f06_edge_ic_can_read_the_history(serve, client, monkeypatch):
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_ic"})
    serve(history=[make_row("2026-12-10 08:00:00")])
    response = client.get(URL)
    assert response.status_code == 200
    assert response.json()["items"][0]["decided_by"] == EMAIL


# Address and access


@pytest.mark.parametrize("material", ["5TM0415/60", "3TS0697WQ/DL", "x/decisions"])
@pytest.mark.parametrize("slash", ["/", "%2F", "%2f"])
def test_f06_edge_part_number_with_a_slash(sql, serve, client, material, slash):
    address = f"/api/parts/2900/{material.replace('/', slash)}/decisions"
    assert client.post(address, json=ACCEPT).status_code == 201
    (params,) = find_inserts(sql)
    assert (params["plant"], params["material"]) == ("2900", material)
    assert client.get(address).status_code == 200
    assert sql.calls[-1][1] == {"plant": "2900", "material": material}


@pytest.mark.parametrize(
    "part", ["1000/1300-337-01", "82000/1300-337-01", "8200%0A/x", "8200/", "8200/" + "x" * 41]
)
def test_f06_edge_address_outside_the_scope(sql, serve, client, part):
    response = client.post(f"/api/parts/{part}/decisions", json=ACCEPT)
    assert (response.status_code, response.json()) == (404, {"detail": NOT_IN_SCOPE})
    response = client.get(f"/api/parts/{part}/decisions")
    assert (response.status_code, response.json()) == (200, {"items": []})
    assert sql.calls == []


@pytest.mark.parametrize("material", ["x", "x" * 40])
def test_f06_edge_allowed_length_reaches_the_sql(sql, serve, client, material):
    assert client.post(f"/api/parts/8200/{material}/decisions", json=ACCEPT).status_code == 201
    assert client.get(f"/api/parts/8200/{material}/decisions").status_code == 200
    assert find_inserts(sql)[0]["material"] == material
    assert sql.calls[-1][1] == {"plant": "8200", "material": material}


@pytest.mark.parametrize("address", [URL, "/api/parts/1000/x/decisions"])
def test_f06_edge_routes_need_a_user_with_a_role(sql, serve, client, monkeypatch, address):
    stranger = TestClient(main.app)
    assert stranger.get(address).status_code == 401
    assert stranger.post(address, json=ACCEPT).status_code == 401
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_price_viewers"})
    assert client.get(address).status_code == 403
    assert client.post(address, json=ACCEPT).status_code == 403
    assert sql.calls == []


@pytest.mark.parametrize("material", ["1300-337-01", "5TM0415/60", "decisions"])
def test_f06_edge_part_routes_still_work(sql, client, material):
    # The part and evidence statements read scope_part; no row means "not in scope".
    sql.add("COUNT(*)", [{"n": 0, "n_with_demand": 0}])
    sql.add("SELECT", [])
    for address in (material, f"{material}/evidence/SCRAP"):
        sql.calls.clear()
        response = client.get(f"/api/parts/8200/{address}")
        assert (response.status_code, response.json()) == (404, {"detail": NOT_IN_SCOPE})
        asked = [params for text, params in sql.calls if "scope_part s" in text]
        assert asked == [{"plant": "8200", "material": material}]


# Personal data and wrong data


def test_f06_edge_no_email_or_comment_in_the_log(serve, fail, client, caplog):
    caplog.set_level(logging.DEBUG)
    comment = "Matches the rework list"
    serve(history=[make_row("2026-12-10 08:00:00", decision_comments=comment)])
    assert client.get(URL).status_code == 200
    assert client.post(URL, json=ACCEPT).status_code == 201
    assert client.post(URL, json={**ACCEPT, "final_route": "SCRAP"}).status_code == 422
    for failing in (DECIDED_AT_SQL, INSERT_SQL, RECOMMENDATION_SQL):
        fail(failing)
        response = client.post(URL, json=ACCEPT)
        assert EMAIL not in response.text
        assert comment not in response.text
    assert EMAIL not in caplog.text
    assert comment not in caplog.text


def test_f06_edge_wrong_history_row_is_an_app_error(serve, client):
    serve(history=[make_row("2026-12-10 08:00:00", decided_by=[EMAIL], decision_comments=["mine"])])
    # The text of the error reaches the log of the server.
    with pytest.raises(ValidationError) as caught:
        list_decisions(*PART)
    assert EMAIL not in str(caught.value)
    assert "mine" not in str(caught.value)
    client = TestClient(main.app, headers=ME_HEADERS, raise_server_exceptions=False)
    response = client.get(URL)
    assert response.status_code == 500
    assert EMAIL not in response.text


def test_f06_edge_missing_column_is_not_a_missing_part(sql, serve, client):
    # A KeyError is a LookupError too, but it must not read as "not in scope".
    sql._answers.insert(0, (RECOMMENDATION_SQL, [{"recommended_route": "REWORK"}]))
    client = TestClient(main.app, headers=ME_HEADERS, raise_server_exceptions=False)
    assert client.post(URL, json=ACCEPT).status_code == 500
    assert find_inserts(sql) == []
