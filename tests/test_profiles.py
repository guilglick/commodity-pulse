from datetime import date
from pathlib import Path

import polars as pl
import pytest

from commodity_pulse import profiles, quality
from commodity_pulse.schemas import DIDO_PORT_GOODS_SCHEMA, PORT_PROFILE_SCHEMA
from commodity_pulse.scope import PORTS
from commodity_pulse.sources import dido

FIXTURE = Path(__file__).parent / "fixtures/dido/maritime_port_goods_2026-08.csv"


@pytest.fixture(scope="module")
def port_goods() -> pl.DataFrame:
    return dido.parse_csv(FIXTURE.read_text())


def test_parse_keeps_schema_and_bulk_tonnage(port_goods: pl.DataFrame) -> None:
    assert port_goods.schema == DIDO_PORT_GOODS_SCHEMA
    raw = pl.read_csv(FIXTURE, separator=";")
    marseille_2025_in = raw.filter(
        pl.col("LOCODE_PORT") == "FRMRS", pl.col("ANNEE") == 2025, pl.col("MOUV") == "Entree"
    )
    parsed = port_goods.filter(
        pl.col("locode") == "FRMRS", pl.col("year") == 2025, pl.col("direction") == "in"
    )
    bulk = marseille_2025_in.select(pl.sum_horizontal("VRACS_LIQUIDES", "VRACS_SOLIDES")).item()
    assert parsed["tonnes"].sum() == bulk
    crude = parsed.filter(pl.col("family") == "crude_oil")["tonnes"].item()
    assert crude == marseille_2025_in["BRUT"].item()


def test_quality_passes_on_real_data(port_goods: pl.DataFrame) -> None:
    assert quality.check_dido(port_goods, date(2026, 12, 13)) == []


def test_quality_flags_stale_and_missing_ports(port_goods: pl.DataFrame) -> None:
    assert quality.check_dido(port_goods, date(2030, 1, 1)) == [
        "dido_port_goods: stale, latest year 2025"
    ]
    no_calais = port_goods.filter(pl.col("locode") != "FRCQF")
    assert quality.check_dido(no_calais, date(2026, 12, 13)) == [
        "dido_port_goods: scope ports missing in 2025: ['FRCQF']"
    ]
    assert quality.check_dido(DIDO_PORT_GOODS_SCHEMA.to_frame(), date(2026, 12, 13)) == [
        "dido_port_goods: table is empty"
    ]


def test_profiles_shares_sum_to_one(port_goods: pl.DataFrame) -> None:
    prof = profiles.port_profiles(port_goods)
    assert prof.schema == PORT_PROFILE_SCHEMA
    assert set(prof["locode"]) == {p.locode for p in PORTS}
    sums = (
        prof.drop_nulls("share")
        .group_by("year", "locode", "vessel_type")
        .agg(pl.col("share").sum())
    )
    assert sums["share"].round(9).unique().to_list() == [1.0]


def test_profiles_marseille_tankers_mostly_crude(port_goods: pl.DataFrame) -> None:
    prof = profiles.port_profiles(port_goods).filter(
        pl.col("locode") == "FRMRS", pl.col("year") == 2025, pl.col("vessel_type") == "tanker"
    )
    shares = dict(zip(prof["family"], prof["share"], strict=True))
    assert max(shares, key=lambda f: shares[f]) == "crude_oil"


def test_profiles_null_share_when_vessel_type_brought_nothing() -> None:
    goods = pl.DataFrame(
        [
            (2025, "FRDKK", "in", "coal", 0.0),
            (2025, "FRDKK", "in", "other_dry_bulk", 0.0),
            (2025, "FRDKK", "in", "crude_oil", 10.0),
            (2025, "FRDKK", "in", "refined_products", 30.0),
            (2025, "FRDKK", "in", "lng", 0.0),
            (2025, "FRDKK", "in", "other_liquid_bulk", 0.0),
            (2025, "FRDKK", "out", "coal", 99.0),  # outbound: ignored
            (2025, "FRSET", "in", "coal", 5.0),  # out of scope: ignored
        ],
        schema=DIDO_PORT_GOODS_SCHEMA,
        orient="row",
    )
    prof = profiles.port_profiles(goods)
    assert prof["locode"].unique().to_list() == ["FRDKK"]
    dry = prof.filter(pl.col("vessel_type") == "dry_bulk")
    assert dry["share"].null_count() == dry.height
    tanker = dict(
        prof.filter(pl.col("vessel_type") == "tanker").select("family", "share").iter_rows()
    )
    assert tanker == {
        "crude_oil": 0.25,
        "lng": 0.0,
        "other_liquid_bulk": 0.0,
        "refined_products": 0.75,
    }
