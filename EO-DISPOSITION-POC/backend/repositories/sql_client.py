"""The only place that opens a connection to the SQL warehouse (EXT-01)."""

import logging
import re
from datetime import date
from decimal import Decimal
from functools import lru_cache
from typing import Any

from databricks import sql as databricks_sql
from databricks.sdk.core import Config

from backend.config import get_settings

logger = logging.getLogger(__name__)

# The part of a warehouse error that is safe to log. The full text can hold SQL or data.
_ERROR_CLASS = re.compile(r"\[[A-Z][A-Z0-9_.]*\]|PERMISSION_DENIED")


def run_query(sql: str, params: dict | None = None) -> list[dict]:
    """Run one statement with named parameters (`:name`) and return the rows as dicts.

    Decimal becomes float; date and datetime become ISO strings.
    Raises ConnectionError when the warehouse cannot answer.
    """
    settings = get_settings()
    try:
        cfg = _get_sdk_config()
        with (
            databricks_sql.connect(
                server_hostname=cfg.host.replace("https://", ""),
                http_path=f"/sql/1.0/warehouses/{settings.warehouse_id}",
                credentials_provider=lambda: cfg.authenticate,
            ) as connection,
            connection.cursor() as cursor,
        ):
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            columns = [column[0] for column in cursor.description]
    except Exception as error:
        # error.args, not str(error): the connector's str() fails for an error without a message.
        error_class = _ERROR_CLASS.search(str(error.args))
        logger.error(
            "Warehouse query failed: %s, %s",
            type(error).__name__,
            error_class.group() if error_class else "no error class",
        )
        raise ConnectionError("The data could not be read. Try again.") from error
    return [
        {column: _to_json_value(value) for column, value in zip(columns, row, strict=True)}
        for row in rows
    ]


@lru_cache(maxsize=1)
def _get_sdk_config() -> Config:
    """Create the login on first use and keep it, so its token is reused and refreshed."""
    return Config()


def _to_json_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, date):  # datetime is a subclass of date
        return value.isoformat()
    return value
