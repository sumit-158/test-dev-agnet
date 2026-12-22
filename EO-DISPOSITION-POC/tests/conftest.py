"""Shared test fixtures (TSD section 12). No test in tests/unit talks to Databricks."""

import os

import pytest

# backend.main reads the settings when it is imported, so they are set before any backend import.
# setdefault: a run of the integration tests can pass the real warehouse id.
_DEV_SETTINGS = {
    "CATALOG": "sandbox_others",
    "SCHEMA_POC": "eo_disposition_poc",
    "SCHEMA_SILVER": "eo_disposition_silver",
    "SCHEMA_GOLD": "eo_disposition_gold",
    "WAREHOUSE_ID": "dummy-warehouse",
    "ME_GROUP": "eo_poc_me",
    "IC_GROUP": "eo_poc_ic",
    "PRICE_VIEWER_GROUP": "eo_poc_price_viewers",
    "DISPLAY_TIMEZONE": "Asia/Singapore",
    "MB51_WINDOW_END": "2026-05-01",
}
for _key, _value in _DEV_SETTINGS.items():
    os.environ.setdefault(_key, _value)


class FakeSqlClient:
    """Stands in for backend.repositories.sql_client and records every call."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict]] = []
        self._answers: list[tuple[str, list[dict]]] = []

    def add(self, match: str, rows: list[dict]) -> None:
        """Return these rows for every statement that contains the text `match`."""
        self._answers.append((match, rows))

    def run_query(self, sql: str, params: dict | None = None) -> list[dict]:
        self.calls.append((sql, dict(params or {})))
        for match, rows in self._answers:
            if match in sql:
                return [dict(row) for row in rows]
        raise AssertionError("unexpected SQL")


@pytest.fixture
def fake_sql_client() -> FakeSqlClient:
    return FakeSqlClient()


@pytest.fixture
def user_me() -> dict:
    return {
        "email": "me.test@example.com",
        "roles": ["ME"],
        "can_decide": True,
        "can_see_prices": False,
    }


@pytest.fixture
def user_ic(user_me: dict) -> dict:
    return {**user_me, "roles": ["IC"], "can_decide": False}


@pytest.fixture
def user_price(user_me: dict) -> dict:
    return {**user_me, "can_see_prices": True}
