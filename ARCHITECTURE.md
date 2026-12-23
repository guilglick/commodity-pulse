# CommodityPulse: architecture

One page: modules, what each does, how data flows. The owner keeps this file. Claude proposes
changes and updates it (with the owner's OK) whenever the structure changes. README.md has the
full picture.

## Modules (one direction of dependencies)

```
cli → pipeline → portwatch (network, via http) / storage (files) / quality / marts (pure)
shared leaves: schemas, settings
web (Observable Framework) reads data/gold/ only
```
- `portwatch.py`: the only data source, IMF PortWatch (ArcGIS, 32,000 rows/page, paged by `ObjectId`,
  incremental with a 14-day lookback because PortWatch revises recent days). Fetching, pydantic
  payload models and pure parsers.
- `http.py`: the HTTP client and its retries on transient errors.
- `storage.py`: Parquet reads, upserts and atomic writes; raw dumps.
- `quality.py`: gate. A failure exits non-zero, so the daily job never deploys bad data.
- `marts.py`: pure polars functions, silver → gold: country daily series, port weekly totals,
  headline KPIs.
- `pipeline.py`: the only module that combines them. `cli.py` only parses options and calls it.

What each module never does: `portwatch` never touches files; `storage` never touches the
network; `quality` and `marts` do no I/O.

## Data flow

`commodity-pulse run` = refresh → check → marts.
1. **Refresh**: download PortWatch, dump the raw answer to `data/raw/` and upsert typed rows into
   `data/silver/`. Any failure stops the run, so the site already online stays as it is.
2. **Check**: `quality` gates silver; a failure exits non-zero.
3. **Marts**: `marts` turns silver into `data/gold/` tables and `kpis.json`, which the web
   loaders read.

## Data contract

- `data/raw/`: bronze, timestamped raw API dumps. An audit trail, never read by the pipeline.
- `data/silver/`: typed tables upserted on the keys in `schemas.py`. The persisted state: CI keeps it
  as the `data-latest` release asset; `run --full` re-downloads it from the APIs.
- `data/gold/`: marts + `kpis.json`, derived from silver only, always rebuildable with `marts`.
- Parquet only, atomic writes. Dates are calendar days.
- Units: `import*`/`export*` are metric tonnes (estimated from vessel movements), `portcalls*` are
  counts. "Import" means unloaded in the port, whatever the origin (domestic and intra-EU included).
