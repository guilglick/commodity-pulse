from pathlib import Path

import polars as pl

from commodity_pulse import storage


def test_upsert_new_rows_win_and_dedupe(tmp_path: Path) -> None:
    path = tmp_path / "t.parquet"
    storage.upsert(path, pl.DataFrame({"k": [1, 2], "v": ["a", "b"]}), key=["k"])
    merged = storage.upsert(path, pl.DataFrame({"k": [2, 3], "v": ["B", "c"]}), key=["k"])

    assert merged.rows() == [(1, "a"), (2, "B"), (3, "c")]
    assert pl.read_parquet(path).equals(merged)
    assert not path.with_suffix(".tmp").exists()


def test_read_table_missing_returns_empty_with_schema(tmp_path: Path) -> None:
    schema = pl.Schema({"k": pl.Int64})
    assert storage.read_table(tmp_path / "nope.parquet", schema).schema == schema
