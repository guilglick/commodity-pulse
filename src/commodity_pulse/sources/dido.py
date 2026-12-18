"""SDES DiDo "Maritime : transport de marchandises": annual tonnes per port, by goods family.

One CSV (``;``-separated, ~300 KB) covering every French port since 2000, so each refresh
downloads all of it. Released once a year (e.g. 2025 data in August 2026).
"""

import io

import httpx
import polars as pl

from commodity_pulse import http
from commodity_pulse.schemas import DIDO_PORT_GOODS_SCHEMA
from commodity_pulse.scope import Family

# DiDo goods columns → goods family. Together they add up exactly to the liquid and dry bulk
# totals (checked in tests/test_scope.py), so no bulk tonnage is lost.
GOODS_COLUMNS: dict[str, Family] = {
    "BRUT": Family.CRUDE_OIL,
    "RAFFINE": Family.REFINED_PRODUCTS,
    "GAZ_LIQUEFIE": Family.LNG,
    "AUTRES_VRACS_L": Family.OTHER_LIQUID_BULK,
    "CHARBON": Family.COAL,
    "MINERAIS": Family.OTHER_DRY_BULK,
    "CEREALES": Family.OTHER_DRY_BULK,
    "NOUR_ANIMALES": Family.OTHER_DRY_BULK,
    "ENGRAIS": Family.OTHER_DRY_BULK,
    "AUTRES_VRACS_S": Family.OTHER_DRY_BULK,
}
DIRECTIONS = {"Entree": "in", "Sortie": "out"}


def fetch_csv(client: httpx.Client, url: str) -> str:
    """Download the latest release of the port goods file as CSV text."""
    params: dict[str, str | int] = {"withColumnName": "true", "withColumnDescription": "false"}
    return http.get(client, url, params).text


def parse_csv(text: str) -> pl.DataFrame:
    """Turn DiDo's wide CSV (one column per goods type) into a long silver table.

    Returns:
        One row per port, year, direction and goods family, in tonnes (``DIDO_PORT_GOODS_SCHEMA``).
    """
    wide = pl.read_csv(
        io.StringIO(text),
        separator=";",
        columns=["LOCODE_PORT", "MOUV", "ANNEE", *GOODS_COLUMNS],
        schema_overrides={"ANNEE": pl.Int32, **dict.fromkeys(GOODS_COLUMNS, pl.Float64)},
    )
    return (
        wide.unpivot(index=["LOCODE_PORT", "MOUV", "ANNEE"], variable_name="column")
        .select(
            year=pl.col("ANNEE"),
            locode=pl.col("LOCODE_PORT"),
            direction=pl.col("MOUV").replace_strict(DIRECTIONS),
            family=pl.col("column").replace_strict(GOODS_COLUMNS),
            tonnes=pl.col("value"),
        )
        .group_by("year", "locode", "direction", "family")
        .agg(pl.col("tonnes").sum())
        .cast(DIDO_PORT_GOODS_SCHEMA)
        .select(DIDO_PORT_GOODS_SCHEMA.names())
        .sort("locode", "year", "direction", "family")
    )
