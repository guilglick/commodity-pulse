from pathlib import Path

import polars as pl

from commodity_pulse.schemas import VESSEL_TYPES
from commodity_pulse.scope import ENERGY, PORTS, VESSEL_FAMILIES, Family

DIDO_PORT_GOODS = Path(__file__).parent / "fixtures/dido/maritime_port_goods_2026-08.csv"


def test_each_terminal_belongs_to_one_port() -> None:
    ids = [pid for port in PORTS for pid in port.portwatch_ids]
    assert len(ids) == len(set(ids))


def test_vessel_types_are_portwatch_types() -> None:
    assert set(VESSEL_FAMILIES) <= set(VESSEL_TYPES)


def test_every_family_is_carried_by_exactly_one_vessel_type() -> None:
    carried = [f for families in VESSEL_FAMILIES.values() for f in families]
    assert sorted(carried) == sorted(Family)
    assert set(carried) >= ENERGY


def test_ports_exist_in_dido() -> None:
    locodes = set(pl.read_csv(DIDO_PORT_GOODS, separator=";")["LOCODE_PORT"])
    assert {p.locode for p in PORTS} <= locodes


def test_dido_goods_columns_add_up_to_bulk_totals() -> None:
    # Port profiles split each bulk total into families: this must lose no tonnage.
    df = pl.read_csv(DIDO_PORT_GOODS, separator=";")
    liquid = pl.sum_horizontal("BRUT", "RAFFINE", "GAZ_LIQUEFIE", "AUTRES_VRACS_L")
    dry = pl.sum_horizontal(
        "CEREALES", "NOUR_ANIMALES", "CHARBON", "MINERAIS", "ENGRAIS", "AUTRES_VRACS_S"
    )
    assert df.filter(pl.col("VRACS_LIQUIDES") != liquid).is_empty()
    assert df.filter(pl.col("VRACS_SOLIDES") != dry).is_empty()
