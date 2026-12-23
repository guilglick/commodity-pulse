from collections.abc import Callable
from datetime import date, timedelta

import polars as pl
import pytest

from commodity_pulse import quality
from tests.factories import make_daily, make_ports

START = date(2026, 11, 1)
PORTS = make_ports({"a": "FRA"})
COUNTRIES = ("FRA",)


def test_healthy_portwatch_passes() -> None:
    daily = make_daily({"a": 1.0}, START, 30)
    assert quality.check_portwatch(daily, PORTS, COUNTRIES, START + timedelta(days=32)) == []


@pytest.mark.parametrize(
    ("mutate", "today_offset", "expected"),
    [
        (lambda df: pl.concat([df, df.head(1)]), 32, "duplicate"),
        (lambda df: df.with_columns(pl.col("import_tanker") * -1), 32, "negative"),
        (lambda df: df, 60, "stale"),
        (lambda df: df.with_columns(portid=pl.lit("zzz")), 32, "missing from ports"),
        (lambda df: df.clear(), 32, "empty"),
    ],
)
def test_portwatch_failures(
    mutate: Callable[[pl.DataFrame], pl.DataFrame], today_offset: int, expected: str
) -> None:
    daily = mutate(make_daily({"a": 1.0}, START, 30))
    failures = quality.check_portwatch(
        daily, PORTS, COUNTRIES, START + timedelta(days=today_offset)
    )
    assert any(expected in f for f in failures), failures


def test_country_without_recent_rows_fails() -> None:
    ports = make_ports({"a": "FRA", "b": "NLD"})
    stopped = make_daily({"b": 1.0}, START, 29)  # one day behind the others
    daily = pl.concat([make_daily({"a": 1.0}, START, 30), stopped])
    failures = quality.check_portwatch(daily, ports, ("FRA", "NLD"), START + timedelta(days=32))
    assert failures == ["portwatch_daily: no rows on 2026-11-30 for ['NLD']"]
