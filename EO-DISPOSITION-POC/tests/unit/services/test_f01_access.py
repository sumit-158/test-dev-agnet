"""v2/F-01: settings, SQL client, roles and GET /api/me."""

import logging
from dataclasses import replace
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from databricks.sql.exc import ServerOperationError
from fastapi.testclient import TestClient

from backend import main
from backend.config import Settings, get_settings
from backend.models import Me
from backend.repositories import sql_client
from backend.services import access_service
from backend.services.access_service import build_user_context, list_user_groups

READ_ERROR = "The data could not be read. Try again."
NO_ACCESS = "You do not have access to this app. Ask the app owner to add you to a role group."
SETTING_KEYS = [
    "CATALOG",
    "SCHEMA_POC",
    "SCHEMA_SILVER",
    "SCHEMA_GOLD",
    "WAREHOUSE_ID",
    "ME_GROUP",
    "IC_GROUP",
    "PRICE_VIEWER_GROUP",
    "DISPLAY_TIMEZONE",
    "MB51_WINDOW_END",
]


@pytest.fixture
def settings() -> Settings:
    return Settings(
        catalog="sandbox_others",
        schema_poc="eo_disposition_poc",
        schema_silver="eo_disposition_silver",
        schema_gold="eo_disposition_gold",
        warehouse_id="dummy-warehouse",
        me_group="eo_poc_me",
        ic_group="eo_poc_ic",
        price_viewer_group="eo_poc_price_viewers",
        display_timezone="Asia/Singapore",
        mb51_window_end="2026-05-01",
    )


@pytest.fixture
def client() -> TestClient:
    return TestClient(main.app)


@pytest.fixture(autouse=True)
def empty_caches():
    access_service._group_cache.clear()
    sql_client._get_sdk_config.cache_clear()
    yield
    access_service._group_cache.clear()
    sql_client._get_sdk_config.cache_clear()


@pytest.fixture
def workspace_client(monkeypatch) -> MagicMock:
    """Replace the SDK class. The user found is a member of eo_poc_me and of a group with no name."""
    sdk_class = MagicMock(name="WorkspaceClient")
    sdk_class.return_value.users.list.side_effect = lambda **_: iter(
        [
            SimpleNamespace(
                groups=[SimpleNamespace(display="eo_poc_me"), SimpleNamespace(display=None)]
            )
        ]
    )
    monkeypatch.setattr(access_service, "WorkspaceClient", sdk_class)
    return sdk_class


@pytest.fixture
def warehouse(monkeypatch) -> SimpleNamespace:
    """Replace the SDK config and the connector's connect call; no login, no network."""
    config = MagicMock(name="cfg", host="https://workspace.example.com")
    cursor = MagicMock(name="cursor", description=[("n",)])
    cursor.fetchall.return_value = []
    connection = MagicMock(name="connection")
    connection.__enter__.return_value = connection
    connection.cursor.return_value.__enter__.return_value = cursor
    config_class = MagicMock(name="Config", return_value=config)
    connect = MagicMock(name="connect", return_value=connection)
    monkeypatch.setattr(sql_client, "Config", config_class)
    monkeypatch.setattr(sql_client.databricks_sql, "connect", connect)
    monkeypatch.setenv("WAREHOUSE_ID", "dummy-warehouse")
    return SimpleNamespace(
        config=config,
        config_class=config_class,
        connect=connect,
        connection=connection,
        cursor=cursor,
    )


# Acceptance criteria (FEATURES_V2 v2/F-01 section 8)


def test_f01_ac1_me_with_prices(settings):
    groups = {"eo_poc_me", "eo_poc_price_viewers"}
    user = build_user_context("me.test@example.com", groups, settings)
    assert user.roles == ("ME",)
    assert user.can_decide is True
    assert user.can_see_prices is True


def test_f01_ac2_ic_read_only(settings):
    user = build_user_context("ic.test@example.com", {"eo_poc_ic"}, settings)
    assert user.can_decide is False
    assert user.can_see_prices is False


def test_f01_ac3_price_group_alone_denied(settings):
    with pytest.raises(PermissionError):
        build_user_context("me.test@example.com", {"eo_poc_price_viewers"}, settings)


def test_f01_ac4_missing_identity(client):
    response = client.get("/api/me")
    assert response.status_code == 401
    assert response.json() == {"detail": "Sign in to open this app."}


def test_f01_ac5_me_route(client, monkeypatch):
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_ic"})
    response = client.get("/api/me", headers={"X-Forwarded-Email": "ic.test@example.com"})
    assert response.status_code == 200
    assert response.json() == {
        "email": "ic.test@example.com",
        "roles": ["IC"],
        "can_decide": False,
        "can_see_prices": False,
    }


def test_f01_ac6_group_cache(workspace_client):
    first = list_user_groups("me.test@example.com")
    second = list_user_groups("me.test@example.com")
    assert first == second == {"eo_poc_me"}
    assert workspace_client.return_value.users.list.call_count == 1


# Settings


@pytest.mark.parametrize("key", SETTING_KEYS)
@pytest.mark.parametrize("empty", [False, True])
def test_f01_edge_missing_setting_is_named(monkeypatch, key, empty):
    if empty:
        monkeypatch.setenv(key, "")
    else:
        monkeypatch.delenv(key)
    with pytest.raises(RuntimeError) as caught:
        get_settings()
    assert str(caught.value) == f"Missing setting: {key}"


def test_f01_edge_first_missing_setting_wins(monkeypatch):
    monkeypatch.delenv("IC_GROUP")
    monkeypatch.delenv("SCHEMA_GOLD")
    with pytest.raises(RuntimeError, match="^Missing setting: SCHEMA_GOLD$"):
        get_settings()


def test_f01_edge_app_start_fails_without_me_group(monkeypatch):
    monkeypatch.delenv("ME_GROUP")
    with pytest.raises(RuntimeError, match="^Missing setting: ME_GROUP$"):
        main.create_app()


def test_f01_edge_settings_read_from_env(monkeypatch):
    for key in SETTING_KEYS:
        monkeypatch.setenv(key, f"value of {key}")
    result = get_settings()
    assert {key: getattr(result, key.lower()) for key in SETTING_KEYS} == {
        key: f"value of {key}" for key in SETTING_KEYS
    }


@pytest.mark.parametrize(
    ("schema_key", "expected"),
    [
        ("poc", "sandbox_others.eo_disposition_poc.some_table"),
        ("silver", "sandbox_others.eo_disposition_silver.some_table"),
        ("gold", "sandbox_others.eo_disposition_gold.some_table"),
    ],
)
def test_f01_edge_table_name(settings, schema_key, expected):
    assert settings.table(schema_key, "some_table") == expected


def test_f01_edge_table_unknown_schema(settings):
    with pytest.raises(ValueError):
        settings.table("bronze", "some_table")


# Roles and groups


def test_f01_edge_both_roles_in_fixed_order(settings):
    user = build_user_context("me.test@example.com", {"eo_poc_ic", "eo_poc_me"}, settings)
    assert user.roles == ("ME", "IC")
    assert user.can_decide is True


def test_f01_edge_shared_users_match_the_role_rules(settings, user_me, user_ic, user_price):
    cases = [
        ({"eo_poc_me"}, user_me),
        ({"eo_poc_ic"}, user_ic),
        ({"eo_poc_me", "eo_poc_price_viewers"}, user_price),
    ]
    for groups, expected in cases:
        user = build_user_context("me.test@example.com", groups, settings)
        assert Me(**vars(user)).model_dump() == expected


def test_f01_edge_group_lookup_call(workspace_client):
    list_user_groups("me.test@example.com")
    workspace_client.return_value.users.list.assert_called_once_with(
        filter='userName eq "me.test@example.com"', attributes="userName,groups"
    )


def test_f01_edge_group_cache_expires(workspace_client, monkeypatch):
    users_list = workspace_client.return_value.users.list
    clock = MagicMock(return_value=1000.0)
    monkeypatch.setattr(access_service.time, "time", clock)
    list_user_groups("me.test@example.com")
    clock.return_value = 1299.0
    list_user_groups("me.test@example.com")
    assert users_list.call_count == 1
    clock.return_value = 1300.0
    list_user_groups("me.test@example.com")
    assert users_list.call_count == 2


def test_f01_edge_group_cache_is_per_email(workspace_client):
    list_user_groups("me.test@example.com")
    list_user_groups("ic.test@example.com")
    assert workspace_client.return_value.users.list.call_count == 2


def test_f01_edge_group_cache_cannot_be_changed_by_a_caller(workspace_client):
    list_user_groups("me.test@example.com").add("eo_poc_price_viewers")
    assert list_user_groups("me.test@example.com") == {"eo_poc_me"}


@pytest.mark.parametrize("users", [[], [SimpleNamespace(groups=None)]])
def test_f01_edge_unknown_user_has_no_groups(workspace_client, client, users):
    workspace_client.return_value.users.list.side_effect = lambda **_: iter(users)
    assert list_user_groups("new.test@example.com") == set()
    response = client.get("/api/me", headers={"X-Forwarded-Email": "new.test@example.com"})
    assert response.status_code == 403


def test_f01_edge_group_failure_is_not_cached(workspace_client):
    users_list = workspace_client.return_value.users.list
    works = users_list.side_effect
    cause = OSError("no network")
    users_list.side_effect = cause
    with pytest.raises(ConnectionError) as caught:
        list_user_groups("me.test@example.com")
    assert str(caught.value) == READ_ERROR
    assert caught.value.__cause__ is cause
    users_list.side_effect = works
    assert list_user_groups("me.test@example.com") == {"eo_poc_me"}


def test_f01_edge_no_databricks_login_is_503(workspace_client, client):
    # The SDK raises ValueError when it finds no login. That is not bad user input (422).
    workspace_client.side_effect = ValueError("cannot configure default credentials")
    response = client.get("/api/me", headers={"X-Forwarded-Email": "me.test@example.com"})
    assert response.status_code == 503
    assert response.json() == {"detail": READ_ERROR}


@pytest.mark.parametrize(
    "email", ['a"b@x.com', "a\\b@x.com", "a b@x.com", "no-at-sign", "@x.com", "a@", "a@x.com\n", ""]
)
def test_f01_edge_invalid_email_never_reaches_the_sdk(workspace_client, email):
    with pytest.raises(ValueError, match="^Invalid email$"):
        list_user_groups(email)
    workspace_client.assert_not_called()


# GET /api/me


def test_f01_edge_quote_in_email_is_422(client, workspace_client):
    response = client.get("/api/me", headers={"X-Forwarded-Email": 'a"b@x.com'})
    assert response.status_code == 422
    assert response.json() == {"detail": "Invalid email"}
    workspace_client.assert_not_called()


def test_f01_edge_empty_identity_header_is_401(client):
    response = client.get("/api/me", headers={"X-Forwarded-Email": ""})
    assert response.status_code == 401


@pytest.mark.parametrize("groups", [set(), {"eo_poc_price_viewers"}])
def test_f01_edge_no_role_group_is_403(client, monkeypatch, groups):
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: groups)
    response = client.get("/api/me", headers={"X-Forwarded-Email": "me.test@example.com"})
    assert response.status_code == 403
    assert response.json() == {"detail": NO_ACCESS}


def test_f01_edge_failures_do_not_log_the_email(client, workspace_client, caplog):
    caplog.set_level(logging.DEBUG, logger="backend")
    workspace_client.side_effect = RuntimeError("lookup of me.test@example.com failed")
    client.get("/api/me", headers={"X-Forwarded-Email": "me.test@example.com"})
    backend_log = [r.getMessage() for r in caplog.records if r.name.startswith("backend")]
    assert backend_log == ["Group lookup failed: RuntimeError"]


# v3/F-03: the app is open to every signed-in user (ME_GROUP and IC_GROUP are "users")


@pytest.fixture
def open_settings(settings) -> Settings:
    return replace(settings, me_group="users", ic_group="users")


def test_v3f03_open_app_gives_both_roles_but_no_prices(open_settings):
    # The group lookup never lists the built-in group "users".
    user = build_user_context("new.test@example.com", set(), open_settings)
    assert user.roles == ("ME", "IC")
    assert user.can_decide is True
    assert user.can_see_prices is False


def test_v3f03_open_app_shows_prices_to_the_price_group(open_settings):
    user = build_user_context("new.test@example.com", {"eo_poc_price_viewers"}, open_settings)
    assert user.can_see_prices is True


def test_v3f03_only_me_group_open(settings):
    user = build_user_context("new.test@example.com", set(), replace(settings, me_group="users"))
    assert user.roles == ("ME",)


@pytest.mark.parametrize("groups", [set(), {"users"}, {"users", "eo_poc_price_viewers"}])
def test_v3f03_price_group_users_never_shows_prices(open_settings, groups):
    wrong = replace(open_settings, price_viewer_group="users")
    assert build_user_context("new.test@example.com", groups, wrong).can_see_prices is False


def test_v3f03_open_app_me_route(client, workspace_client, monkeypatch):
    monkeypatch.setenv("ME_GROUP", "users")
    monkeypatch.setenv("IC_GROUP", "users")
    users_list = workspace_client.return_value.users.list
    users_list.side_effect = lambda **_: iter([SimpleNamespace(groups=None)])
    headers = {"X-Forwarded-Email": "new.test@example.com"}
    response = client.get("/api/me", headers=headers)
    assert response.status_code == 200
    assert response.json() == {
        "email": "new.test@example.com",
        "roles": ["ME", "IC"],
        "can_decide": True,
        "can_see_prices": False,
    }
    # The open app still needs an identity and a lookup that works.
    assert client.get("/api/me").status_code == 401
    access_service._group_cache.clear()
    users_list.side_effect = OSError("no network")
    assert client.get("/api/me", headers=headers).status_code == 503


# Static frontend


def test_f01_edge_static_frontend_is_served_after_the_api(monkeypatch, tmp_path):
    (tmp_path / "index.html").write_text("<p>frontend</p>")
    monkeypatch.setattr(main, "STATIC_DIR", tmp_path)
    client = TestClient(main.create_app())
    assert client.get("/").text == "<p>frontend</p>"
    assert client.get("/api/me").status_code == 401


def test_f01_edge_app_starts_without_static_frontend(monkeypatch, tmp_path):
    monkeypatch.setattr(main, "STATIC_DIR", tmp_path / "missing")
    client = TestClient(main.create_app())
    assert client.get("/").status_code == 404
    assert client.get("/api/me").status_code == 401


# run_query


def test_f01_edge_query_rows_are_converted(warehouse):
    warehouse.cursor.description = [("price",), ("day",), ("at",), ("nothing",), ("n",), ("s",)]
    at = datetime(2026, 5, 1, 8, 30, tzinfo=timezone.utc)
    warehouse.cursor.fetchall.return_value = [
        (Decimal("676411.45"), date(2026, 5, 1), at, None, 7, "1300-337-01")
    ]
    rows = sql_client.run_query("SELECT 1")
    assert rows == [
        {
            "price": 676411.45,
            "day": "2026-05-01",
            "at": "2026-05-01T08:30:00+00:00",
            "nothing": None,
            "n": 7,
            "s": "1300-337-01",
        }
    ]
    assert type(rows[0]["price"]) is float
    assert type(rows[0]["n"]) is int


def test_f01_edge_query_without_rows(warehouse):
    assert sql_client.run_query("SELECT 1") == []


def test_f01_edge_query_uses_named_parameters(warehouse):
    statement = "SELECT n FROM t WHERE plant = :plant"
    sql_client.run_query(statement, {"plant": "8200"})
    warehouse.cursor.execute.assert_called_once_with(statement, {"plant": "8200"})


def test_f01_edge_query_connection(warehouse):
    sql_client.run_query("SELECT 1")
    arguments = warehouse.connect.call_args.kwargs
    assert set(arguments) == {"server_hostname", "http_path", "credentials_provider"}
    assert arguments["server_hostname"] == "workspace.example.com"
    assert arguments["http_path"] == "/sql/1.0/warehouses/dummy-warehouse"
    assert arguments["credentials_provider"]() is warehouse.config.authenticate


def test_f01_edge_query_opens_and_closes_one_connection_per_call(warehouse):
    sql_client.run_query("SELECT 1")
    sql_client.run_query("SELECT 1")
    assert warehouse.connect.call_count == 2
    assert warehouse.connection.__exit__.call_count == 2
    assert warehouse.connection.cursor.return_value.__exit__.call_count == 2
    assert warehouse.config_class.call_count == 1


@pytest.mark.parametrize("failing_step", ["login", "connect", "execute", "fetchall"])
def test_f01_edge_query_error_is_a_connection_error(warehouse, failing_step):
    cause = ServerOperationError("[TABLE_OR_VIEW_NOT_FOUND] details")
    step = {
        "login": warehouse.config_class,
        "connect": warehouse.connect,
        "execute": warehouse.cursor.execute,
        "fetchall": warehouse.cursor.fetchall,
    }[failing_step]
    step.side_effect = cause
    with pytest.raises(ConnectionError) as caught:
        sql_client.run_query("SELECT 1")
    assert str(caught.value) == READ_ERROR
    assert caught.value.__cause__ is cause
    opened = failing_step in ("execute", "fetchall")
    assert warehouse.connection.__exit__.call_count == (1 if opened else 0)


@pytest.mark.parametrize(
    ("message", "logged"),
    [
        ("[TABLE_OR_VIEW_NOT_FOUND] near 'secret 12.50'", "[TABLE_OR_VIEW_NOT_FOUND]"),
        ("PERMISSION_DENIED: me.test@example.com cannot SELECT", "PERMISSION_DENIED"),
        ("secret 12.50", "no error class"),
        (None, "no error class"),
    ],
)
def test_f01_edge_query_error_log_holds_no_data(warehouse, caplog, message, logged):
    warehouse.connect.side_effect = ServerOperationError(message)
    with pytest.raises(ConnectionError):
        sql_client.run_query("SELECT :price", {"price": 12.5})
    assert [r.getMessage() for r in caplog.records if r.name.startswith("backend")] == [
        f"Warehouse query failed: ServerOperationError, {logged}"
    ]


# Shared fake


def test_f01_edge_fake_sql_client(fake_sql_client):
    fake_sql_client.add("fact_worklist", [{"n": 1}])
    assert fake_sql_client.run_query("SELECT n FROM fact_worklist", {"a": 1}) == [{"n": 1}]
    assert fake_sql_client.calls == [("SELECT n FROM fact_worklist", {"a": 1})]
    with pytest.raises(AssertionError, match="^unexpected SQL$"):
        fake_sql_client.run_query("SELECT 2", {})
