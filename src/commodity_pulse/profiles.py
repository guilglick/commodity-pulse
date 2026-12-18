"""Port profiles: which goods each vessel type brings into each scope port, by year.

Pure polars: silver DiDo port goods in, gold ``PORT_PROFILE_SCHEMA`` out. The daily estimate
splits PortWatch tonnes by vessel type into goods families with these shares.
"""

import polars as pl

from commodity_pulse.schemas import PORT_PROFILE_SCHEMA
from commodity_pulse.scope import PORTS, VESSEL_FAMILIES


def port_profiles(port_goods: pl.DataFrame) -> pl.DataFrame:
    """Share of each goods family in each vessel type's inbound tonnes, per port and year.

    DiDo reports every goods family for every port and year (zero when none arrived), so each
    vessel type always has all its families. Shares within a vessel type sum to 1; they are
    null when the port received nothing by that vessel type that year.
    """
    family_vessel = pl.DataFrame(
        [(v, f.value) for v, families in VESSEL_FAMILIES.items() for f in families],
        schema={"vessel_type": pl.String, "family": pl.String},
        orient="row",
    )
    vessel_total = pl.col("tonnes").sum().over("year", "locode", "vessel_type")
    return (
        port_goods.filter(
            pl.col("direction") == "in", pl.col("locode").is_in([p.locode for p in PORTS])
        )
        .join(family_vessel, on="family")
        .with_columns(share=pl.when(vessel_total > 0).then(pl.col("tonnes") / vessel_total))
        .cast(PORT_PROFILE_SCHEMA)
        .select(PORT_PROFILE_SCHEMA.names())
        .sort("locode", "year", "vessel_type", "family")
    )
