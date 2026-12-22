"""v3/F-05: docs/RUNBOOK.md, and the groups in app.yaml."""

import re
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
HEADINGS = [
    "Purpose",
    "Groups and access",
    "Deploy",
    "Daily preparation",
    "Known data limits",
    "Review-time measurement",
    "Acceptance report",
]
KEY_TERMS = ["eo_poc_prepare_daily", "eo_disposition_app", "review_minutes", "1300-337-01"]


def read_runbook() -> str:
    return (PROJECT / "docs" / "RUNBOOK.md").read_text(encoding="utf-8")


def test_v3f05_ac1_headings():
    lines = read_runbook().splitlines()
    assert [line for line in lines if line.startswith("## ")] == [f"## {name}" for name in HEADINGS]


def test_v3f05_ac2_key_terms():
    text = read_runbook()
    assert [term for term in KEY_TERMS if term not in text] == []


def test_v3f05_edge_names_exist():
    """A renamed notebook, file, bundle key or variable must not stay in the runbook."""
    text = read_runbook()
    bundle = (PROJECT / "databricks.yml").read_text(encoding="utf-8")
    resources = "".join(
        path.read_text(encoding="utf-8") for path in (PROJECT / "resources").glob("*.yml")
    )
    notebooks = set(re.findall(r"nb_\d\d_\w+", text))
    files = set(re.findall(r"\bdocs/[\w.]+", text))
    keys = set(re.findall(r"databricks bundle run (\w+)", text))
    variables = set(re.findall(r"(?:BUNDLE_VAR_|--var )(\w+)=", text))

    # Without these the checks below could pass on an empty set.
    assert notebooks and files and keys and variables
    assert [n for n in notebooks if not (PROJECT / f"pipelines/notebooks/{n}.py").is_file()] == []
    assert [name for name in files if not (PROJECT / name).is_file()] == []
    assert [key for key in keys if f"\n    {key}:\n" not in resources] == []
    assert [name for name in variables if f"\n  {name}:\n" not in bundle] == []


def test_v3f05_edge_no_real_address():
    """Mail addresses, web addresses and IDs are placeholders such as <host>."""
    pattern = r"\S*@\S*|https?://[^<\s]\S*|\S*databricks\.(?:com|net)\S*|\b[0-9a-f]{8}-[0-9a-f]{4}-"
    assert re.findall(pattern, read_runbook()) == []


def test_v3f03_edge_open_app_keeps_prices_hidden():
    """Everybody may use the app, so the price group must never be one of the open groups."""
    text = (PROJECT / "app.yaml").read_text(encoding="utf-8")
    groups = dict(re.findall(r"- name: (\w+_GROUP)\n    value: (\S+)\n", text))
    assert set(groups) == {"ME_GROUP", "IC_GROUP", "PRICE_VIEWER_GROUP"}
    assert groups["PRICE_VIEWER_GROUP"].strip("\"'") != "users"
    assert groups["PRICE_VIEWER_GROUP"] not in (groups["ME_GROUP"], groups["IC_GROUP"])
