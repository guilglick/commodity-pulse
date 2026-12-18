"""SDES DiDo: annual port goods (profiles) and monthly national oil imports (backtest).

- "Maritime : transport de marchandises": tonnes per port, year and goods family. One CSV
  (``;``-separated, ~300 KB) covering every French port since 2000, released once a year
  (e.g. 2025 data in August 2026).
- "Conjoncture mensuelle de l'énergie", file 3.3 Pétrole: national monthly imports of crude
  oil and refined products since 1980, in thousand tonnes, all transport modes. About two
  months behind.

Every refresh downloads both files in full: they are small.
"""

import io

import httpx
import polars as pl

from commodity_pulse import http
from commodity_pulse.schemas import DIDO_PORT_GOODS_SCHEMA, ENERGY_IMPORTS_SCHEMA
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

# Monthly oil file columns → goods family. QIMP_BRUT1 is crude oil and condensates. Left out:
# QIMP_APD (other refinery feedstocks), under 0.01% of oil imports since 2019.
OIL_IMPORT_COLUMNS: dict[str, Family] = {
    "QIMP_BRUT1": Family.CRUDE_OIL,
    "QIMP_RAFF": Family.REFINED_PRODUCTS,
}


def fetch_csv(client: httpx.Client, url: str) -> str:
    """Download the latest release of a DiDo datafile as CSV text, with column codes as header."""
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


def parse_oil_imports(text: str) -> pl.DataFrame:
    """Turn the monthly oil file into national imports per month and family, in tonnes.

    The newest month is listed before its imports are published: those empty cells are
    dropped (not yet known), not read as zero.

    Returns:
        One row per month and family (``ENERGY_IMPORTS_SCHEMA``).
    """
    wide = pl.read_csv(
        io.StringIO(text),
        separator=";",
        columns=["PERIODE", *OIL_IMPORT_COLUMNS],
        schema_overrides={"PERIODE": pl.String, **dict.fromkeys(OIL_IMPORT_COLUMNS, pl.Float64)},
    )
    return (
        wide.unpivot(index="PERIODE", variable_name="column")
        .drop_nulls("value")
        .select(
            month=(pl.col("PERIODE") + "-01").str.to_date("%Y-%m-%d"),
            family=pl.col("column").replace_strict(OIL_IMPORT_COLUMNS),
            tonnes=pl.col("value") * 1000,  # file is in thousand tonnes
        )
        .cast(ENERGY_IMPORTS_SCHEMA)
        .sort("family", "month")
    )
