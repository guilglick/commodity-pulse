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
