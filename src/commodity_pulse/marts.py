"""Gold marts: pure polars functions from silver frames to dashboard-ready tables.

All tonnages are PortWatch estimates of cargo unloaded, in metric tonnes.
"""

from datetime import date, timedelta
from typing import Any

import polars as pl

from commodity_pulse.schemas import VESSEL_TYPES, max_date

EUROPE = "EUR"  # pseudo ISO3 code of the all-countries total
YOY_LAG_DAYS = 364  # 52 weeks keeps weekdays aligned

# Silver column → vessel type name used in every gold table
IMPORT_COLS = {"import": "total", **{f"import_{v}": v for v in VESSEL_TYPES}}


def country_daily(daily: pl.DataFrame, ports: pl.DataFrame) -> pl.DataFrame:
    """Daily imports per country and vessel type, plus the all-countries total (``EUROPE``).

    Returns:
        One row per day, country and vessel type: date, iso3, vessel_type, tonnes, avg7, avg28
        (trailing means; null until 5 and 20 days of data are in the window).
    """
    tonnes = daily.join(ports.select("portid", "iso3"), on="portid").rename(IMPORT_COLS)
    types = list(IMPORT_COLS.values())
    group = ["iso3", "vessel_type"]
    return (
        pl.concat([tonnes, tonnes.with_columns(iso3=pl.lit(EUROPE))])
        .group_by("date", "iso3")
        .agg(pl.col(types).sum())
        .unpivot(index=["date", "iso3"], variable_name="vessel_type", value_name="tonnes")
        .sort(*group, "date")
        .with_columns(
            avg7=pl.col("tonnes").rolling_mean_by("date", "7d", min_samples=5).over(group),
            avg28=pl.col("tonnes").rolling_mean_by("date", "28d", min_samples=20).over(group),
        )
    )


def port_weekly(daily: pl.DataFrame, end: date) -> pl.DataFrame:
    """Imports per port over consecutive 7-day windows, the last one ending on ``end``.

    Returns:
        One row per port and complete window: week_end, portid, portcalls (count), total and one
        column per vessel type (tonnes over the 7 days).
    """
    weeks_back = (pl.lit(end) - pl.col("date")).dt.total_days() // 7
    return (
        daily.filter(pl.col("date") <= end)
        .rename(IMPORT_COLS)
        .with_columns(week_end=pl.lit(end) - pl.duration(days=7 * weeks_back))
        .group_by("week_end", "portid")
        .agg(pl.col("portcalls", *IMPORT_COLS.values()).sum(), days=pl.len())
        .filter(pl.col("days") == 7)
        .drop("days")
        .sort("week_end", "portid")
    )


def kpis(countries: pl.DataFrame, end: date, today: date) -> dict[str, Any]:
    """Headline numbers per country: the 7 days to ``end`` vs the week before and a year ago.

    Args:
        countries: ``country_daily`` mart.
        end: Last settled day; newer days are still being filled in by PortWatch.
        today: Run date, for ``generated_on`` and the data lag.

    Returns:
        JSON-ready dict; ``last7[iso3][vessel_type]`` holds tonnes, wow_pct and yoy_pct (null
        when the reference week is missing or zero).
    """
    latest = max_date(countries)
    last7: dict[str, dict[str, dict[str, float | None]]] = {}
    for iso3, vessel_type, tonnes, wow, yoy in _week_change(countries, end).iter_rows():
        last7.setdefault(iso3, {})[vessel_type] = {
            "tonnes": tonnes,
            "wow_pct": wow,
            "yoy_pct": yoy,
        }
    return {
        "latest_date": latest.isoformat(),
        "window_start": (end - timedelta(days=6)).isoformat(),
        "window_end": end.isoformat(),
        "generated_on": today.isoformat(),
        "lag_days": (today - latest).days,
        "last7": last7,
    }


def _week_change(countries: pl.DataFrame, end: date) -> pl.DataFrame:
    """Rows (iso3, vessel_type, tonnes, wow_pct, yoy_pct) for the 7 days to ``end``."""
    group = ["iso3", "vessel_type"]

    def week_sum(end: date, name: str) -> pl.DataFrame:
        week = countries.filter(pl.col("date").is_between(end - timedelta(days=6), end))
        return week.group_by(group).agg(pl.col("tonnes").sum().alias(name))

    def change_pct(reference: str) -> pl.Expr:
        # Null, not infinity, when nothing was unloaded in the reference week
        return pl.when(pl.col(reference) > 0).then((pl.col("tonnes") / pl.col(reference) - 1) * 100)

    return (
        week_sum(end, "tonnes")
        .join(week_sum(end - timedelta(days=7), "prev"), on=group, how="left")
        .join(week_sum(end - timedelta(days=YOY_LAG_DAYS), "year_ago"), on=group, how="left")
        .select(*group, "tonnes", wow_pct=change_pct("prev"), yoy_pct=change_pct("year_ago"))
        .sort(group)
    )
