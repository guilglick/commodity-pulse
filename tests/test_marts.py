import json
from datetime import date, timedelta

import polars as pl
import pytest

from commodity_pulse import marts
from tests.factories import make_daily, make_ports

START = date(2025, 1, 1)


def _pick(df: pl.DataFrame, iso3: str, vessel_type: str) -> pl.DataFrame:
    return df.filter(iso3=iso3, vessel_type=vessel_type).sort("date")


def test_country_daily_sums_ports_per_country_and_for_europe() -> None:
    daily = make_daily({"a": 10.0, "b": 5.0, "c": 1.0}, START, 30)
    out = marts.country_daily(daily, make_ports({"a": "FRA", "b": "FRA", "c": "NLD"}))

    assert set(out["iso3"]) == {"FRA", "NLD", marts.EUROPE}
    assert set(out["vessel_type"]) == set(marts.IMPORT_COLS.values())
    assert _pick(out, "FRA", "tanker")["tonnes"].unique().to_list() == [15.0]
    assert _pick(out, marts.EUROPE, "total")["tonnes"].unique().to_list() == [16.0]


def test_country_daily_averages_need_enough_days_and_follow_the_calendar() -> None:
    daily = make_daily({"a": 10.0}, START, 30).filter(pl.col("date") != START + timedelta(days=20))
    fra = _pick(marts.country_daily(daily, make_ports({"a": "FRA"})), "FRA", "tanker")

    assert fra["avg7"][3] is None  # 4 days of history
    assert fra["avg7"][4] == pytest.approx(10.0)
    assert fra["avg28"][18] is None  # 19 days of history
    assert fra["avg28"][-1] == pytest.approx(10.0)  # the missing day is ignored, not a zero


def test_port_weekly_windows_end_on_the_settled_day() -> None:
    daily = make_daily({"a": 1.0}, START, 20)
    end = START + timedelta(days=16)  # the last 3 days are unsettled
    out = marts.port_weekly(daily, end)

    # 17 settled days = 2 full weeks; the 3 oldest days do not make a week
    assert out["week_end"].to_list() == [end - timedelta(days=7), end]
    assert out["tanker"].to_list() == out["total"].to_list() == [7.0, 7.0]
    assert out["portcalls"].to_list() == [7, 7]


def test_kpis_compare_with_last_week_and_last_year() -> None:
    daily = make_daily({"a": 10.0}, START, 400)
    latest = START + timedelta(days=399)
    end = latest - timedelta(days=3)
    last_week = pl.col("date").is_between(end - timedelta(days=6), end)
    daily = daily.with_columns(pl.when(last_week).then(15.0).otherwise(10.0).alias("import_tanker"))
    countries = marts.country_daily(daily, make_ports({"a": "FRA"}))

    k = marts.kpis(countries, end, today=latest + timedelta(days=4))

    assert (k["latest_date"], k["window_end"], k["lag_days"]) == (
        latest.isoformat(),
        end.isoformat(),
        4,
    )
    assert k["last7"]["FRA"]["tanker"] == {
        "tonnes": pytest.approx(105.0),
        "wow_pct": pytest.approx(50.0),
        "yoy_pct": pytest.approx(50.0),
    }


def test_kpis_change_is_null_when_the_reference_week_is_zero() -> None:
    countries = marts.country_daily(make_daily({"a": 10.0}, START, 400), make_ports({"a": "MLT"}))
    k = marts.kpis(countries, START + timedelta(days=396), today=START + timedelta(days=400))
    assert k["last7"]["MLT"]["container"] == {"tonnes": 0.0, "wow_pct": None, "yoy_pct": None}
    json.dumps(k, allow_nan=False)  # browsers reject NaN and Infinity in JSON
