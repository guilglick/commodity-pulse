"""Daily estimate of goods arriving by sea, per scope port and goods family.

Pure polars. PortWatch gives each day's inbound tonnes per terminal and vessel type; each port's
goods profile (DiDo, pooled over the years before the day's year) splits those tonnes into
goods families. Output: gold ``SUPPLY_DAILY_SCHEMA``.
"""

import polars as pl

from commodity_pulse.schemas import SUPPLY_DAILY_SCHEMA
from commodity_pulse.scope import PORTS, VESSEL_FAMILIES, Mode

PROFILE_YEARS = 3


def pooled_profiles(
    profiles: pl.DataFrame, years: list[int], window: int = PROFILE_YEARS
) -> pl.DataFrame:
    """Goods mix to apply in each of ``years``, from the ``window`` latest profile years before it.

    Only earlier years are used, so an estimate never relies on data published after its day.
    Tonnes are summed over the window before taking shares: each year weighs by its volume, and
    a year where a port received nothing by a vessel type simply adds nothing.

    Returns:
        Columns ``year`` (the year it applies to), ``locode``, ``vessel_type``, ``family``,
        ``share``, ``profile_from``, ``profile_to``. Years with no earlier profile are absent.
    """
    available = sorted(profiles["year"].unique().to_list())
    windows = [
        (year, used) for year in years for used in [y for y in available if y < year][-window:]
    ]
    mapping = pl.DataFrame(
        windows, schema={"year": pl.Int32, "profile_year": pl.Int32}, orient="row"
    )
    keys = ["year", "locode", "vessel_type"]
    vessel_total = pl.col("tonnes").sum().over(keys)
    return (
        mapping.join(profiles.rename({"year": "profile_year"}), on="profile_year")
        .group_by(*keys, "family")
        .agg(
            pl.col("tonnes").sum(),
            profile_from=pl.col("profile_year").min(),
            profile_to=pl.col("profile_year").max(),
        )
        .with_columns(share=pl.when(vessel_total > 0).then(pl.col("tonnes") / vessel_total))
        .drop("tonnes")
    )


def daily_supply(
    daily: pl.DataFrame, profiles: pl.DataFrame, window: int = PROFILE_YEARS
) -> pl.DataFrame:
    """Split each scope port's daily inbound tonnes by vessel type into goods families.

    Args:
        daily: Silver PortWatch daily table (one row per terminal and day).
        profiles: Gold ``port_profiles`` (see ``profiles.port_profiles``).
        window: Number of profile years pooled for each day.

    Returns:
        ``SUPPLY_DAILY_SCHEMA`` rows for every day that has an earlier profile year.
    """
    terminals = pl.DataFrame(
        [(pid, port.locode) for port in PORTS for pid in port.portwatch_ids],
        schema={"portid": pl.String, "locode": pl.String},
        orient="row",
    )
    by_vessel = (
        daily.join(terminals, on="portid")
        .unpivot(
            index=["date", "locode"],
            on=[f"import_{v}" for v in VESSEL_FAMILIES],
            variable_name="vessel_type",
            value_name="tonnes",
        )
        .with_columns(
            pl.col("vessel_type").str.strip_prefix("import_"),
            year=pl.col("date").dt.year().cast(pl.Int32),
        )
        .group_by("date", "year", "locode", "vessel_type")
        .agg(pl.col("tonnes").sum())  # terminals → port authority
    )
    years = by_vessel["year"].unique().to_list()
    return (
        by_vessel.join(
            pooled_profiles(profiles, years, window), on=["year", "locode", "vessel_type"]
        )
        .with_columns(tonnes_est=pl.col("tonnes") * pl.col("share"), mode=pl.lit(Mode.SEA.value))
        .cast(SUPPLY_DAILY_SCHEMA)
        .select(SUPPLY_DAILY_SCHEMA.names())
        .sort("date", "locode", "vessel_type", "family")
    )
