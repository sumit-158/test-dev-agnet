"""Settings of the app, read from the environment (TSD section 10)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    catalog: str
    schema_poc: str
    schema_silver: str
    schema_gold: str
    warehouse_id: str
    me_group: str
    ic_group: str
    price_viewer_group: str
    display_timezone: str
    mb51_window_end: str

    def table(self, schema_key: str, name: str) -> str:
        """Return '<catalog>.<schema>.<name>'. schema_key is 'poc', 'silver' or 'gold'."""
        schemas = {"poc": self.schema_poc, "silver": self.schema_silver, "gold": self.schema_gold}
        if schema_key not in schemas:
            raise ValueError(f"Unknown schema key: {schema_key}")
        return f"{self.catalog}.{schemas[schema_key]}.{name}"


def get_settings() -> Settings:
    """Read the ten settings. There are no defaults: the first missing or empty key raises."""
    return Settings(
        catalog=_read_setting("CATALOG"),
        schema_poc=_read_setting("SCHEMA_POC"),
        schema_silver=_read_setting("SCHEMA_SILVER"),
        schema_gold=_read_setting("SCHEMA_GOLD"),
        warehouse_id=_read_setting("WAREHOUSE_ID"),
        me_group=_read_setting("ME_GROUP"),
        ic_group=_read_setting("IC_GROUP"),
        price_viewer_group=_read_setting("PRICE_VIEWER_GROUP"),
        display_timezone=_read_setting("DISPLAY_TIMEZONE"),
        mb51_window_end=_read_setting("MB51_WINDOW_END"),
    )


def _read_setting(key: str) -> str:
    value = os.environ.get(key)
    if not value:
        raise RuntimeError(f"Missing setting: {key}")
    return value
