"""Daily estimated tonnes per scope port and goods family (vessel types summed)."""

import polars as pl
from _gold import emit, gold

emit(
    gold("supply_daily")
    .group_by("date", "locode", "family")
    .agg(pl.col("tonnes_est").sum().cast(pl.Float32).alias("tonnes"))
    .sort("locode", "family", "date")
    .collect()
)
