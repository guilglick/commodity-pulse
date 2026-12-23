"""Parquet persistence for the bronze / silver / gold layers."""

import json
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import polars as pl


def write_bronze(raw_dir: Path, source: str, records: Iterable[dict[str, Any]]) -> Path:
    """Dump raw API records as timestamped NDJSON (audit trail, not used downstream)."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / f"{source}_{datetime.now(UTC):%Y%m%dT%H%M%S%f}.ndjson"
    with path.open("w", encoding="utf-8") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    return path


def read_table(path: Path, schema: pl.Schema) -> pl.DataFrame:
    """Read a parquet table, or return an empty frame with ``schema`` if it does not exist."""
    return pl.read_parquet(path) if path.exists() else schema.to_frame()


def upsert(path: Path, new: pl.DataFrame, key: Sequence[str]) -> pl.DataFrame:
    """Merge ``new`` into the table at ``path``: new rows win on ``key`` collisions.

    Returns:
        The merged table, sorted by ``key`` and written atomically.
    """
    merged = (
        pl.concat([read_table(path, new.schema), new], how="vertical")
        .unique(subset=list(key), keep="last", maintain_order=True)
        .sort(key)
    )
    write_table(path, merged)
    return merged


def write_table(path: Path, df: pl.DataFrame) -> None:
    """Write parquet atomically (temp file + rename) so readers never see a partial file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    df.write_parquet(tmp, compression="zstd")
    tmp.replace(path)
