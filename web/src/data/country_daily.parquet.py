"""Daily imports per country (``EUR`` = all of them) and vessel type, with rolling averages."""

import polars as pl
from _gold import emit, gold

emit(gold("country_daily").with_columns(pl.col(pl.Float64).cast(pl.Float32)).collect())
