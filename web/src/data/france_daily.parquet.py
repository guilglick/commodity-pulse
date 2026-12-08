"""National daily imports by vessel type, with rolling averages."""

from _gold import emit, gold

emit(gold("france_daily").collect())
