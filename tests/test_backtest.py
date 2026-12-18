from datetime import date, timedelta

import polars as pl
import pytest

from commodity_pulse import backtest
from commodity_pulse.schemas import (
    BACKTEST_ANNUAL_SCHEMA,
    BACKTEST_MONTHLY_SCHEMA,
    BACKTEST_SUMMARY_SCHEMA,
    DIDO_PORT_GOODS_SCHEMA,
    ENERGY_IMPORTS_SCHEMA,
    SUPPLY_DAILY_SCHEMA,
)


def supply(start: date, days: int, tonnes: dict[tuple[str, str], float]) -> pl.DataFrame:
    """``days`` consecutive days with the same tonnes per (locode, family) every day."""
    rows = [
        (start + timedelta(d), "sea", locode, "tanker", family, t, 2022, 2024)
        for d in range(days)
        for (locode, family), t in tonnes.items()
    ]
    return pl.DataFrame(rows, schema=SUPPLY_DAILY_SCHEMA, orient="row")


def imports(rows: list[tuple[date, str, float]]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=ENERGY_IMPORTS_SCHEMA, orient="row")


def test_monthly_national_sums_ports_and_skips_partial_months() -> None:
    daily = supply(
        date(2025, 2, 1),  # all of February (28 days), March 1-10 only
        38,
        {("FRMRS", "crude_oil"): 10.0, ("FRDKK", "crude_oil"): 5.0, ("FRMRS", "lng"): 1.0},
    )
    official = imports(
        [
            (date(2025, 2, 1), "crude_oil", 600.0),
            (date(2025, 3, 1), "crude_oil", 600.0),  # partial month: not compared
        ]
    )
    monthly = backtest.monthly_national(daily, official)
    assert monthly.schema == BACKTEST_MONTHLY_SCHEMA
    # LNG has no official series, so only crude remains: 28 days x 15 t = 420 t
    assert monthly.rows() == [(date(2025, 2, 1), "crude_oil", 420.0, 600.0, 0.7)]


def test_monthly_national_null_ratio_when_official_is_zero() -> None:
    daily = supply(date(2025, 2, 1), 28, {("FRMRS", "crude_oil"): 1.0})
    monthly = backtest.monthly_national(daily, imports([(date(2025, 2, 1), "crude_oil", 0.0)]))
    assert monthly["ratio"].to_list() == [None]


def test_annual_ports_complete_years_inbound_only() -> None:
    daily = pl.concat(
        [
            supply(date(2024, 1, 1), 366, {("FRMRS", "lng"): 1.0}),  # leap year, complete
            supply(date(2025, 1, 1), 100, {("FRMRS", "lng"): 1.0}),  # incomplete
        ]
    )
    goods = pl.DataFrame(
        [
            (2024, "FRMRS", "in", "lng", 732.0),
            (2024, "FRMRS", "out", "lng", 50.0),
            (2025, "FRMRS", "in", "lng", 400.0),
        ],
        schema=DIDO_PORT_GOODS_SCHEMA,
        orient="row",
    )
    annual = backtest.annual_ports(daily, goods)
    assert annual.schema == BACKTEST_ANNUAL_SCHEMA
    assert annual.rows() == [(2024, "FRMRS", "lng", 366.0, 732.0, 0.5)]


def test_summary_bands() -> None:
    ratios = [0.5, 0.8, 0.9, 1.0, 1.1, None]  # null ratio (official 0) is ignored
    monthly = pl.DataFrame(
        {
            "month": [date(2025, m, 1) for m in range(1, 7)],
            "family": ["crude_oil"] * 6,
            "tonnes_est": [r * 100 if r else 1.0 for r in ratios],
            "tonnes_official": [100.0] * 5 + [0.0],
            "ratio": ratios,
        },
        schema=BACKTEST_MONTHLY_SCHEMA,
    )
    row = backtest.summary(monthly).row(0, named=True)
    assert backtest.summary(monthly).schema == BACKTEST_SUMMARY_SCHEMA
    assert row["months"] == 5
    assert (row["first_month"], row["last_month"]) == (date(2025, 1, 1), date(2025, 5, 1))
    assert row["ratio_median"] == pytest.approx(0.9)
    assert row["ratio_p10"] == pytest.approx(0.62)  # linear between 0.5 and 0.8
    assert row["ratio_p90"] == pytest.approx(1.06)
    assert row["mape"] == pytest.approx((0.5 + 0.2 + 0.1 + 0 + 0.1) / 5)


def test_summary_of_no_months_is_empty() -> None:
    empty = pl.DataFrame(schema=BACKTEST_MONTHLY_SCHEMA)
    assert backtest.summary(empty).schema == BACKTEST_SUMMARY_SCHEMA
    assert backtest.summary(empty).is_empty()


def test_summary_refined_bands_start_in_2022() -> None:
    rows = [
        (date(2021, 12, 1), "refined_products", 40.0, 100.0, 0.4),  # before the break: left out
        (date(2022, 1, 1), "refined_products", 70.0, 100.0, 0.7),
        (date(2021, 12, 1), "crude_oil", 90.0, 100.0, 0.9),  # crude: every month counts
        (date(2022, 1, 1), "crude_oil", 90.0, 100.0, 0.9),
    ]
    monthly = pl.DataFrame(rows, schema=BACKTEST_MONTHLY_SCHEMA, orient="row")
    out = backtest.summary(monthly).select("family", "months", "first_month", "ratio_median")
    assert out.rows() == [
        ("crude_oil", 2, date(2021, 12, 1), 0.9),
        ("refined_products", 1, date(2022, 1, 1), 0.7),
    ]
