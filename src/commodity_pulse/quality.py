"""Data-quality checks run before marts are published: a failing day must never deploy."""

from collections.abc import Sequence
from datetime import date, timedelta

import polars as pl

from commodity_pulse.schemas import (
    DIDO_PORT_GOODS_KEY,
    ENERGY_IMPORTS_KEY,
    EUROSTAT_CARGO_KEY,
    PORTWATCH_DAILY_KEY,
    max_date,
)
from commodity_pulse.scope import PORTS


class DataQualityError(RuntimeError):
    """Raised when one or more data-quality checks fail."""


def _duplicates(df: pl.DataFrame, key: Sequence[str], name: str) -> list[str]:
    n = df.height - df.unique(subset=list(key)).height
    return [f"{name}: {n} duplicate rows on {list(key)}"] if n else []


def check_portwatch(
    daily: pl.DataFrame, ports: pl.DataFrame, today: date, max_lag_days: int = 10
) -> list[str]:
    """Return failure messages for the PortWatch silver tables (empty list = healthy)."""
    if daily.is_empty():
        return ["portwatch_daily: table is empty"]
    failures = _duplicates(daily, PORTWATCH_DAILY_KEY, "portwatch_daily")
    import_cols = [c for c in daily.columns if c.startswith("import")]
    if (n := daily.filter(pl.any_horizontal(pl.col(import_cols) < 0)).height) > 0:
        failures.append(f"portwatch_daily: {n} rows with negative imports")
    latest = max_date(daily)
    if latest < today - timedelta(days=max_lag_days):
        failures.append(f"portwatch_daily: stale, latest date {latest} (> {max_lag_days} days)")
    unknown = set(daily["portid"].unique()) - set(ports["portid"])
    if unknown:
        failures.append(f"portwatch_daily: portids missing from ports table: {sorted(unknown)}")
    return failures


def check_eurostat(cargo: pl.DataFrame) -> list[str]:
    """Return failure messages for the Eurostat silver table."""
    if cargo.is_empty():
        return ["eurostat_port_cargo: table is empty"]
    failures = _duplicates(cargo, EUROSTAT_CARGO_KEY, "eurostat_port_cargo")
    if (n := cargo.filter(pl.col("tonnes") < 0).height) > 0:
        failures.append(f"eurostat_port_cargo: {n} rows with negative tonnes")
    if "FR" not in set(cargo["locode"]):
        failures.append("eurostat_port_cargo: national total (locode FR) missing")
    return failures


def check_dido(port_goods: pl.DataFrame, today: date, max_lag_years: int = 2) -> list[str]:
    """Return failure messages for the DiDo port goods silver table.

    DiDo is released once a year, around August, for the year before: data more than
    ``max_lag_years`` behind ``today`` means a release was missed.
    """
    if port_goods.is_empty():
        return ["dido_port_goods: table is empty"]
    failures = _duplicates(port_goods, DIDO_PORT_GOODS_KEY, "dido_port_goods")
    if (n := port_goods.filter(pl.col("tonnes") < 0).height) > 0:
        failures.append(f"dido_port_goods: {n} rows with negative tonnes")
    latest = port_goods["year"].max()
    if not isinstance(latest, int):
        failures.append("dido_port_goods: no years")
    elif latest < today.year - max_lag_years:
        failures.append(f"dido_port_goods: stale, latest year {latest}")
    else:
        present = set(port_goods.filter(pl.col("year") == latest)["locode"])
        if missing := sorted(p.locode for p in PORTS if p.locode not in present):
            failures.append(f"dido_port_goods: scope ports missing in {latest}: {missing}")
    return failures


def check_energy_imports(imports: pl.DataFrame, today: date, max_lag_months: int = 4) -> list[str]:
    """Return failure messages for the official monthly energy imports silver table.

    SDES publishes about two months after the month ends; a family whose latest month is more
    than ``max_lag_months`` behind ``today`` has stopped being updated.
    """
    if imports.is_empty():
        return ["energy_imports: table is empty"]
    failures = _duplicates(imports, ENERGY_IMPORTS_KEY, "energy_imports")
    if (n := imports.filter(pl.col("tonnes") < 0).height) > 0:
        failures.append(f"energy_imports: {n} rows with negative tonnes")
    latest = imports.group_by("family").agg(pl.col("month").max()).sort("family")
    for family, month in latest.iter_rows():
        if (today.year - month.year) * 12 + today.month - month.month > max_lag_months:
            failures.append(f"energy_imports: {family} stale, latest month {month:%Y-%m}")
    return failures
