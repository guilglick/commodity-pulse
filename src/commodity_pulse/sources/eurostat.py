"""Eurostat ``mar_go_qmc``: quarterly gross weight of goods handled in main ports, by cargo type."""

import io

import httpx
import polars as pl

from commodity_pulse import http
from commodity_pulse.schemas import EUROSTAT_CARGO_SCHEMA

# SDMX key = freq.unit.cargo.direct.rep_mar
# → quarterly, thousand tonnes, every cargo type, inwards, every port
SERIES_KEY = "Q.THS_T..IN."

# rep_mar is "FR" (national total) or "FR_<coastline digit><UN/LOCODE>", e.g. "FR_1FRDKK".
# Coastline aggregates ("FR_1") carry no LOCODE and are dropped.
_REP_MAR = r"^(?:(FR)|FR_\d([A-Z]{2}[A-Z0-9]{3}))$"


def fetch_tsv(client: httpx.Client, url: str, start_period: str) -> str:
    """Download the inward series for every EU port as SDMX TSV text."""
    params: dict[str, str | int] = {
        "format": "TSV",
        "compressed": "false",
        "startPeriod": start_period,
    }
    return http.get(client, f"{url}/{SERIES_KEY}", params).text


def parse_tsv(text: str, country: str = "FR") -> pl.DataFrame:
    """Turn Eurostat's wide TSV into a long silver table for one country's ports.

    Cells look like ``"8274 "``, ``"123 p"`` (value + flag) or ``": "`` (missing).
    The national total is kept with ``locode == country``.
    """
    wide = pl.read_csv(io.StringIO(text), separator="\t", infer_schema=False)
    dims_col = wide.columns[0]  # "freq,unit,cargo,direct,rep_mar\TIME_PERIOD"
    dim_names = dims_col.split("\\")[0].split(",")

    return (
        wide.rename({c: c.strip() for c in wide.columns[1:]})
        .with_columns(pl.col(dims_col).str.split_exact(",", len(dim_names) - 1).alias("dims"))
        .unnest("dims")
        .rename({f"field_{i}": name for i, name in enumerate(dim_names)})
        .filter(pl.col("rep_mar").str.starts_with(country))
        .unpivot(index=dim_names, on=[c.strip() for c in wide.columns[1:]], variable_name="period")
        .with_columns(
            locode=pl.coalesce(
                pl.col("rep_mar").str.extract(_REP_MAR, 1),
                pl.col("rep_mar").str.extract(_REP_MAR, 2),
            ),
            tonnes=pl.col("value").str.extract(r"^([\d.]+)").cast(pl.Float64) * 1_000,
            flag=pl.col("value").str.extract(r"^[\d.:]+\s*([a-z]+)\s*$"),
            quarter_start=pl.date(
                pl.col("period").str.slice(0, 4).cast(pl.Int32),
                (pl.col("period").str.slice(-1).cast(pl.Int8) - 1) * 3 + 1,
                1,
            ),
        )
        .filter(pl.col("locode").is_not_null() & pl.col("tonnes").is_not_null())
        .rename({"direct": "direction"})
        .select(EUROSTAT_CARGO_SCHEMA.names())
        .cast(EUROSTAT_CARGO_SCHEMA)
    )
