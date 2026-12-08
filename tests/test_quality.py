from collections.abc import Callable
from datetime import date, timedelta

import polars as pl
import pytest

from commodity_pulse import quality
from tests.factories import make_daily

START = date(2026, 11, 1)
PORTS = pl.DataFrame({"portid": ["a"]})


def test_healthy_portwatch_passes() -> None:
    daily = make_daily({"a": 1.0}, START, 30)
    assert quality.check_portwatch(daily, PORTS, today=START + timedelta(days=32)) == []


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
    failures = quality.check_portwatch(daily, PORTS, today=START + timedelta(days=today_offset))
    assert any(expected in f for f in failures), failures


def test_eurostat_requires_national_total() -> None:
    cargo = pl.DataFrame(
        {
            "locode": ["FRDKK"],
            "cargo": ["LBK"],
            "direction": ["IN"],
            "period": ["2025-Q1"],
            "tonnes": [1.0],
        }
    )
    assert any("national total" in f for f in quality.check_eurostat(cargo))
