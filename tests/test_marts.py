from datetime import date, timedelta

import polars as pl
import pytest

from commodity_pulse import marts
from commodity_pulse.schemas import SUPPLY_DAILY_SCHEMA
from tests.factories import make_daily

START = date(2025, 1, 1)


def _ports(*rows: tuple[str, str | None]) -> pl.DataFrame:
    return pl.DataFrame(
        {
            "portid": [p for p, _ in rows],
            "portname": [p for p, _ in rows],
            "locode": [loc for _, loc in rows],
            "lat": 0.0,
            "lon": 0.0,
        }
    )


def test_complete_grid_keeps_missing_days_null() -> None:
    daily = make_daily({"a": 1.0}, START, 3).filter(pl.col("date") != START + timedelta(days=1))
    grid = marts.complete_grid(daily)
    assert grid.height == 3
    assert grid["import"].to_list() == [1.0, None, 1.0]


def test_france_daily_sums_ports_and_rolls() -> None:
    out = marts.france_daily(make_daily({"a": 10.0, "b": 5.0}, START, 30))
    tanker = out.filter(pl.col("vessel_type") == "tanker").sort("date")
    assert set(out["vessel_type"]) == {
        "total",
        "container",
        "dry_bulk",
        "general_cargo",
        "roro",
        "tanker",
    }
    assert tanker["tonnes"].unique().to_list() == [15.0]
    assert tanker["avg7"][3] is None  # fewer than 5 days of history
    assert tanker["avg7"][-1] == pytest.approx(15.0)
    assert tanker["avg28"][-1] == pytest.approx(15.0)


def test_port_daily_flags_spike_as_anomaly() -> None:
    days = 120
    base = make_daily({"a": 100.0}, START, days)
    # gentle noise so the baseline std is non-zero, then a 10x spike over the last week
    noisy = base.with_columns(
        pl.when(pl.int_range(pl.len()) >= days - 7)
        .then(1000.0)
        .otherwise(100.0 + (pl.int_range(pl.len()) % 3))
        .alias("import")
    )
    out = marts.port_daily(noisy)
    assert out["anomaly"][-1] is True
    assert not out["anomaly"][100]


def test_ports_summary_dominant_type() -> None:
    daily = make_daily({"a": 10.0, "b": 0.0}, START, 10)
    out = marts.ports_summary(_ports(("a", "FRAAA"), ("b", None)), daily)
    by_port = {r["portid"]: r for r in out.to_dicts()}
    assert by_port["a"]["dominant_type"] == "tanker"
    assert by_port["b"]["dominant_type"] is None  # no imports → no dominant type
    assert out["portid"][0] == "a"  # sorted by average imports


def test_quarterly_compare_rolls_up_terminals_and_full_quarters_only() -> None:
    # Q1 2025 is complete (90 days); Q2 is partial and must be dropped
    daily = make_daily({"port351": 1.0, "port712": 2.0}, START, 100)  # Fos + Marseille
    ports = _ports(("port351", "FRFOS"), ("port712", "FRMRS"))
    eurostat = pl.DataFrame(
        {
            "locode": ["FRMRS", "FR"],
            "quarter_start": [START, START],
            "cargo": ["LBK", "LBK"],
            "tonnes": [300.0, 600.0],
        }
    )
    out = marts.quarterly_compare(daily, ports, eurostat)
    assert out["quarter_start"].unique().to_list() == [START]
    rows = {r["locode"]: r for r in out.to_dicts()}
    assert rows["FRMRS"]["portwatch_tonnes"] == pytest.approx(270.0)  # (1 + 2) * 90 days
    assert rows["FRMRS"]["ratio"] == pytest.approx(0.9)
    assert rows["FR"]["vessel_type"] == "tanker"


def test_kpis_week_on_week() -> None:
    france = marts.france_daily(make_daily({"a": 10.0}, START, 400))
    ports = marts.ports_summary(_ports(("a", "FRAAA")), make_daily({"a": 10.0}, START, 400))
    latest = START + timedelta(days=399)
    k = marts.kpis(france, ports, today=latest + timedelta(days=4), provisional_days=3)
    assert k["latest_date"] == latest.isoformat()
    assert k["lag_days"] == 4
    assert k["provisional_days"] == 3
    assert k["window_end"] == (latest - timedelta(days=3)).isoformat()
    assert k["last7"]["tanker"]["tonnes"] == pytest.approx(70.0)
    assert k["last7"]["tanker"]["wow_pct"] == pytest.approx(0.0)
    assert k["last7"]["tanker"]["yoy_pct"] == pytest.approx(0.0)


def _supply(days: int, tonnes: dict[tuple[str, str], float], start: date = START) -> pl.DataFrame:
    """``supply_daily`` rows: the same tonnes per (locode, family) on each of ``days`` days."""
    rows = [
        (start + timedelta(d), "sea", locode, "tanker", family, t, 2022, 2024)
        for d in range(days)
        for (locode, family), t in tonnes.items()
    ]
    return pl.DataFrame(rows, schema=SUPPLY_DAILY_SCHEMA, orient="row")


SUMMARY = pl.DataFrame(
    {"family": ["crude_oil"], "ratio_p10": [0.5], "ratio_median": [0.8], "ratio_p90": [1.25]}
)


def test_supply_national_sums_ports_fills_days_and_bands() -> None:
    supply = _supply(40, {("FRMRS", "crude_oil"): 60.0, ("FRLEH", "crude_oil"): 40.0})
    supply = pl.concat([supply, _supply(40, {("FRMRS", "lng"): 10.0})])
    supply = supply.filter(pl.col("date") != START + timedelta(days=10))  # a missing day
    out = marts.supply_national(supply, SUMMARY)

    crude = out.filter(pl.col("family") == "crude_oil")
    assert crude.height == 40  # the missing day is back, as null
    assert crude["tonnes"][10] is None
    last = crude.row(-1, named=True)
    assert last["tonnes"] == last["avg28"] == pytest.approx(100.0)
    # official figure between E / p90 and E / p10
    assert last["avg28_official_low"] == pytest.approx(80.0)
    assert last["avg28_official_high"] == pytest.approx(200.0)
    lng = out.filter(pl.col("family") == "lng")
    assert lng["avg28_official_low"].null_count() == lng.height  # no backtest for LNG


def test_supply_kpis_energy_families_only() -> None:
    supply = _supply(
        400,
        {("FRMRS", "crude_oil"): 10.0, ("FRMRS", "coal"): 2.0, ("FRMRS", "other_dry_bulk"): 5.0},
    )
    national = marts.supply_national(supply, SUMMARY)
    k = marts.supply_kpis(national, end=START + timedelta(days=396))
    assert set(k) == {"crude_oil", "coal"}
    assert k["crude_oil"]["tonnes"] == pytest.approx(70.0)
    assert k["crude_oil"]["wow_pct"] == pytest.approx(0.0)
    assert k["crude_oil"]["yoy_pct"] == pytest.approx(0.0)
    assert k["crude_oil"]["anomaly"] is None  # flat series: no spread, so no z-score
