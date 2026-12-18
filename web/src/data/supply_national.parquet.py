"""National daily supply per goods family (gold ``supply_national``), floats downcast."""

import polars as pl
from _gold import emit, gold

emit(gold("supply_national").with_columns(pl.selectors.float().cast(pl.Float32)).collect())
