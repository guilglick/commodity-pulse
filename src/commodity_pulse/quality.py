"""Data-quality checks run before marts are published: a failing day must never deploy."""

from collections.abc import Sequence
from datetime import date, timedelta

import polars as pl

from commodity_pulse.schemas import EUROSTAT_CARGO_KEY, PORTWATCH_DAILY_KEY, max_date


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
