"""v2/F-04, EX-v2-2: API-04 answers in under 3 s at p95 on the dev warehouse.

Run it with a Databricks login and the real warehouse:
WAREHOUSE_ID=<id> pytest -m integration tests/integration/test_f04_latency.py
"""

import os
import time

import pytest
from fastapi.testclient import TestClient

from backend import main
from backend.services import access_service

CALLS = 20
P95_LIMIT_SECONDS = 3.0

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ["WAREHOUSE_ID"] == "dummy-warehouse",
        reason="needs a Databricks login and the real warehouse: set WAREHOUSE_ID",
    ),
]


def test_f04_edge_latency_p95(monkeypatch, capsys):
    # The role groups do not exist in the workspace yet, so only the role lookup is replaced.
    monkeypatch.setattr(access_service, "list_user_groups", lambda email: {"eo_poc_me"})
    client = TestClient(main.app, headers={"X-Forwarded-Email": "me.test@example.com"})
    seconds = []
    for _ in range(CALLS):
        start = time.perf_counter()
        response = client.get("/api/parts/8200/1300-337-01")
        seconds.append(time.perf_counter() - start)
        assert response.status_code == 200
        assert response.json()["facts"]["material"] == "1300-337-01"
    p95 = sorted(seconds)[18]  # The 19th of 20 values, from fast to slow.
    with capsys.disabled():
        print(f"\nAPI-04, {CALLS} calls: p95 = {p95:.2f} s (limit: p95 < {P95_LIMIT_SECONDS})")
    assert p95 < P95_LIMIT_SECONDS
