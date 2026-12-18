from datetime import date

import polars as pl
import pytest

from commodity_pulse import estimate
from commodity_pulse.schemas import PORT_PROFILE_SCHEMA, SUPPLY_DAILY_SCHEMA
from commodity_pulse.sources.portwatch import parse_daily
from tests.factories import daily_record


def profile_rows(locode: str, year: int, crude: float, lng: float) -> list[tuple[object, ...]]:
    """Tanker profile of one port-year with only crude and LNG (shares are not used)."""
    return [
        (year, locode, "tanker", "crude_oil", crude, None),
        (year, locode, "tanker", "lng", lng, None),
        (year, locode, "tanker", "refined_products", 0.0, None),
        (year, locode, "tanker", "other_liquid_bulk", 0.0, None),
        (year, locode, "dry_bulk", "coal", 0.0, None),
        (year, locode, "dry_bulk", "other_dry_bulk", 0.0, None),
    ]


@pytest.fixture
def profiles() -> pl.DataFrame:
    rows = [
        *profile_rows("FRMRS", 2021, crude=100.0, lng=0.0),  # outside the 3-year window
        *profile_rows("FRMRS", 2022, crude=60.0, lng=40.0),
        *profile_rows("FRMRS", 2023, crude=20.0, lng=80.0),
        *profile_rows("FRMRS", 2024, crude=70.0, lng=30.0),
        *profile_rows("FRMRS", 2025, crude=0.0, lng=100.0),  # after the day: never used
    ]
    return pl.DataFrame(rows, schema=PORT_PROFILE_SCHEMA, orient="row")


def shares(pooled: pl.DataFrame, year: int) -> dict[str, float]:
    tanker = pooled.filter(pl.col("year") == year, pl.col("vessel_type") == "tanker")
    return dict(tanker.select("family", "share").iter_rows())


def test_pooled_profiles_use_three_years_before_the_day(profiles: pl.DataFrame) -> None:
    pooled = estimate.pooled_profiles(profiles, [2025])
    # 2022-2024: crude 150, LNG 150 out of 300 tanker tonnes
    assert shares(pooled, 2025) == {
        "crude_oil": 0.5,
        "lng": 0.5,
        "refined_products": 0.0,
        "other_liquid_bulk": 0.0,
    }
    assert pooled.select("profile_from", "profile_to").unique().rows() == [(2022, 2024)]


def test_pooled_profiles_shorter_window_and_no_earlier_year(profiles: pl.DataFrame) -> None:
    pooled = estimate.pooled_profiles(profiles, [2021, 2022])
    assert set(pooled["year"]) == {2022}  # 2021 has no earlier profile year
    assert shares(pooled, 2022)["crude_oil"] == 1.0


def test_pooled_profiles_null_share_when_vessel_type_never_used(profiles: pl.DataFrame) -> None:
    pooled = estimate.pooled_profiles(profiles, [2025])
    dry = pooled.filter(pl.col("vessel_type") == "dry_bulk")
    assert dry["share"].null_count() == dry.height == 2


def test_daily_supply_splits_port_tonnes(profiles: pl.DataFrame) -> None:
    day = date(2025, 3, 1)
    daily = parse_daily(
        [
            daily_record("port351", day, tanker=600.0),  # Fos → Marseille-Fos
            daily_record("port712", day, tanker=400.0),  # Marseille → Marseille-Fos
            daily_record("port1183", day, tanker=999.0),  # Sète: out of scope
        ]
    )
    supply = estimate.daily_supply(daily, profiles)
    assert supply.schema == SUPPLY_DAILY_SCHEMA
    assert set(supply["locode"]) == {"FRMRS"}
    assert set(supply["mode"]) == {"sea"}
    tanker = dict(
        supply.filter(pl.col("vessel_type") == "tanker").select("family", "tonnes_est").iter_rows()
    )
    assert tanker["crude_oil"] == tanker["lng"] == 500.0
    assert sum(tanker.values()) == 1000.0  # no tonnage lost in the split
    assert supply.filter(pl.col("vessel_type") == "dry_bulk")["tonnes_est"].null_count() == 2
