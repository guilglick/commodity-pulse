"""Per-port daily imports: slimmed to the columns the pages use, floats downcast to keep it small."""

import polars as pl
from _gold import emit, gold

emit(
    gold("port_daily")
    .join(gold("ports").select("portid", "portname"), on="portid", how="left")
    .select(
        "date",
        "portid",
        "portname",
        "portcalls",
        pl.col("^import.*$", "avg7", "avg28", "avg7_ly", "zscore").cast(pl.Float32),
        "anomaly",
    )
    .collect()
)
