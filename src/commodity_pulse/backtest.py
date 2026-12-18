"""Backtest: estimated sea arrivals (gold ``supply_daily``) against published figures.

Pure polars. Each comparison has one row per period and goods family with ``tonnes_est``,
``tonnes_official`` and ``ratio`` = estimate / official:

- ``monthly_national``: the scope ports' estimate per calendar month against SDES national
  monthly imports (crude oil, refined products). The official figure also counts other ports
  and other transport modes, so a ratio below 1 is expected, mostly for refined products.
- ``annual_ports``: the estimate per port and year against DiDo inbound tonnes of that port.
  Profiles only use years before the estimated one, so this is an out-of-sample test.

Only periods that ``supply_daily`` covers day by day are compared: a partial month would look
like a shortfall.
"""

from datetime import date

import polars as pl

from commodity_pulse.schemas import (
    BACKTEST_ANNUAL_SCHEMA,
    BACKTEST_MONTHLY_SCHEMA,
    BACKTEST_SUMMARY_SCHEMA,
)
from commodity_pulse.scope import Family

# First month the bands are measured on, per family (default: every month). Refined products:
# the estimate/official ratio jumped from ~0.45 to ~0.73 in 2022 (docs/JOURNAL.md, phase 6), and
# bands spanning the break would describe neither period.
BAND_START: dict[Family, date] = {Family.REFINED_PRODUCTS: date(2022, 1, 1)}

RATIO = pl.when(pl.col("tonnes_official") > 0).then(
    pl.col("tonnes_est") / pl.col("tonnes_official")
)


def monthly_national(supply: pl.DataFrame, imports: pl.DataFrame) -> pl.DataFrame:
    """Compare each complete month's estimate, all scope ports together, with official imports.

    Args:
        supply: Gold ``supply_daily``.
        imports: Silver ``energy_imports`` (``ENERGY_IMPORTS_SCHEMA``).

    Returns:
        ``BACKTEST_MONTHLY_SCHEMA`` rows for months and families present on both sides.
    """
    estimate = (
        supply.with_columns(month=pl.col("date").dt.month_start())
        .group_by("month", "family")
        .agg(pl.col("tonnes_est").sum(), days=pl.col("date").n_unique())
        .filter(pl.col("days") == pl.col("month").dt.month_end().dt.day())
    )
    return (
        estimate.join(imports.rename({"tonnes": "tonnes_official"}), on=["month", "family"])
        .with_columns(ratio=RATIO)
        .select(BACKTEST_MONTHLY_SCHEMA.names())
        .cast(BACKTEST_MONTHLY_SCHEMA)
        .sort("family", "month")
    )


def annual_ports(supply: pl.DataFrame, port_goods: pl.DataFrame) -> pl.DataFrame:
    """Compare each complete year's estimate per port and family with DiDo inbound tonnes.

    Args:
        supply: Gold ``supply_daily``.
        port_goods: Silver ``dido_port_goods``.

    Returns:
        ``BACKTEST_ANNUAL_SCHEMA`` rows for port-years and families present on both sides.
    """
    year = pl.col("date").dt.year().cast(pl.Int32)
    estimate = (
        supply.group_by(year.alias("year"), "locode", "family")
        .agg(pl.col("tonnes_est").sum(), days=pl.col("date").n_unique())
        .filter(pl.col("days") == pl.date(pl.col("year"), 12, 31).dt.ordinal_day())
    )
    official = port_goods.filter(pl.col("direction") == "in").select(
        "year", "locode", "family", tonnes_official="tonnes"
    )
    return (
        estimate.join(official, on=["year", "locode", "family"])
        .with_columns(ratio=RATIO)
        .select(BACKTEST_ANNUAL_SCHEMA.names())
        .cast(BACKTEST_ANNUAL_SCHEMA)
        .sort("locode", "family", "year")
    )


def summary(monthly: pl.DataFrame) -> pl.DataFrame:
    """Spread of the monthly ratio per family: the error bands of the estimate.

    The bands are not used to correct the estimate. They say how far the official figure has
    been from it: between ``E / ratio_p90`` and ``E / ratio_p10`` in 80% of past months.

    Args:
        monthly: Output of ``monthly_national``.

    Returns:
        One ``BACKTEST_SUMMARY_SCHEMA`` row per family, over its months from ``BAND_START``.
    """
    ratio = pl.col("ratio")
    start = pl.col("family").replace_strict(BAND_START, default=None, return_dtype=pl.Date)
    return (
        monthly.drop_nulls("ratio")
        .filter(start.is_null() | (pl.col("month") >= start))
        .group_by("family")
        .agg(
            months=pl.len(),
            first_month=pl.col("month").min(),
            last_month=pl.col("month").max(),
            ratio_p10=ratio.quantile(0.1, interpolation="linear"),
            ratio_median=ratio.median(),
            ratio_p90=ratio.quantile(0.9, interpolation="linear"),
            mape=(ratio - 1).abs().mean(),
            corr=pl.corr("tonnes_est", "tonnes_official"),
        )
        .cast(BACKTEST_SUMMARY_SCHEMA)
        .sort("family")
    )
