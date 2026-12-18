"""Explicit polars schemas and primary keys for silver tables."""

from datetime import date

import polars as pl


def max_date(df: pl.DataFrame, col: str = "date") -> date:
    """Latest date in ``col`` (typed, unlike ``Series.max``); the frame must be non-empty."""
    value = df[col].max()
    if not isinstance(value, date):
        # None means an empty or all-null column: a data problem, not a wrong type.
        raise ValueError(f"column {col!r} has no dates")  # noqa: TRY004
    return value


VESSEL_TYPES = ("container", "dry_bulk", "general_cargo", "roro", "tanker")

PORTS_SCHEMA = pl.Schema(
    {
        "portid": pl.String,
        "portname": pl.String,
        "locode": pl.String,
        "lat": pl.Float64,
        "lon": pl.Float64,
    }
)
PORTS_KEY = ("portid",)

PORTWATCH_DAILY_SCHEMA = pl.Schema(
    {
        "date": pl.Date,
        "portid": pl.String,
        "portcalls": pl.Int32,
        **{f"portcalls_{v}": pl.Int32 for v in VESSEL_TYPES},
        "import": pl.Float64,
        **{f"import_{v}": pl.Float64 for v in VESSEL_TYPES},
        "export": pl.Float64,
        **{f"export_{v}": pl.Float64 for v in VESSEL_TYPES},
    }
)
PORTWATCH_DAILY_KEY = ("portid", "date")

EUROSTAT_CARGO_SCHEMA = pl.Schema(
    {
        "period": pl.String,
        "quarter_start": pl.Date,
        "locode": pl.String,
        "cargo": pl.String,
        "direction": pl.String,
        "tonnes": pl.Float64,
        "flag": pl.String,
    }
)
EUROSTAT_CARGO_KEY = ("locode", "cargo", "direction", "period")

DIDO_PORT_GOODS_SCHEMA = pl.Schema(
    {
        "year": pl.Int32,
        "locode": pl.String,
        "direction": pl.String,  # "in" | "out"
        "family": pl.String,  # scope.Family
        "tonnes": pl.Float64,
    }
)
DIDO_PORT_GOODS_KEY = ("locode", "year", "direction", "family")

# Official national imports per month and goods family, all transport modes (SDES monthly
# energy statistics). month = first day of the calendar month.
ENERGY_IMPORTS_SCHEMA = pl.Schema(
    {
        "month": pl.Date,
        "family": pl.String,  # scope.Family
        "tonnes": pl.Float64,
    }
)
ENERGY_IMPORTS_KEY = ("family", "month")

# Gold: each scope port's inbound goods mix per vessel type and year.
PORT_PROFILE_SCHEMA = pl.Schema(
    {
        "year": pl.Int32,
        "locode": pl.String,
        "vessel_type": pl.String,
        "family": pl.String,
        "tonnes": pl.Float64,
        "share": pl.Float64,  # of the vessel type's tonnes; null when the port had none
    }
)

# Gold: estimated daily arrivals per scope port and goods family. One row per day, mode, port
# and family; profile_from/profile_to name the DiDo years whose goods mix split the tonnes.
SUPPLY_DAILY_SCHEMA = pl.Schema(
    {
        "date": pl.Date,
        "mode": pl.String,  # scope.Mode
        "locode": pl.String,
        "vessel_type": pl.String,
        "family": pl.String,  # scope.Family
        "tonnes_est": pl.Float64,  # null when the profile has no share for this vessel type
        "profile_from": pl.Int32,
        "profile_to": pl.Int32,
    }
)

# Gold: estimate vs official figures. ratio = tonnes_est / tonnes_official (null when the
# official figure is 0). Only periods fully covered by supply_daily are compared.
BACKTEST_MONTHLY_SCHEMA = pl.Schema(
    {
        "month": pl.Date,
        "family": pl.String,
        "tonnes_est": pl.Float64,  # scope ports, sea
        "tonnes_official": pl.Float64,  # national, all modes
        "ratio": pl.Float64,
    }
)
BACKTEST_ANNUAL_SCHEMA = pl.Schema(
    {
        "year": pl.Int32,
        "locode": pl.String,
        "family": pl.String,
        "tonnes_est": pl.Float64,
        "tonnes_official": pl.Float64,  # DiDo inbound tonnes of the port
        "ratio": pl.Float64,
    }
)
# Gold: one row per family, the spread of the monthly ratio. For an estimate E, the official
# figure has been between E / ratio_p90 and E / ratio_p10 in 80% of past months.
BACKTEST_SUMMARY_SCHEMA = pl.Schema(
    {
        "family": pl.String,
        "months": pl.UInt32,
        "first_month": pl.Date,
        "last_month": pl.Date,
        "ratio_p10": pl.Float64,
        "ratio_median": pl.Float64,
        "ratio_p90": pl.Float64,
        "mape": pl.Float64,  # mean absolute percentage error, as a fraction
        "corr": pl.Float64,  # Pearson correlation of monthly tonnes
    }
)
