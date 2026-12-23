"""Imports per port and 7-day window: one tonnes column per vessel type, plus port calls."""

import polars as pl
from _gold import emit, gold

emit(gold("port_weekly").with_columns(pl.col(pl.Float64).cast(pl.Float32)).collect())
