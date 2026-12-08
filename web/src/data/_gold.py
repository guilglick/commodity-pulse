"""Shared helper for data loaders: stream a gold table to stdout for Observable Framework."""

import sys
from pathlib import Path

import polars as pl

GOLD = Path(__file__).resolve().parents[3] / "data" / "gold"


def emit(df: pl.DataFrame) -> None:
    """Write ``df`` as parquet to stdout (Framework captures it as the loader's output file)."""
    df.write_parquet(sys.stdout.buffer, compression="zstd")


def gold(name: str) -> pl.LazyFrame:
    """Lazily scan a gold parquet table by name (without extension)."""
    return pl.scan_parquet(GOLD / f"{name}.parquet")
