# CommodityPulse ⚓

Daily monitor of **Europe's seaborne imports** by vessel type (tankers, dry bulk, containers, general
cargo) at 313 ports in the 22 EU countries with a coast, since January 2023: a port map, a country
ranking, and a page per country and per port.

- **IMF PortWatch**: daily AIS-based import estimates per port and vessel type (ArcGIS REST API)

The earlier energy supply estimate (Eurostat, SDES DiDo) is at the git tag `v2-energy`.

```
GitHub Actions (daily 07:00 UTC)
  └─ commodity-pulse run ── httpx + pydantic ──► bronze (raw NDJSON, data/raw)
                          ── polars ───────────► silver (typed, de-duplicated parquet, data/silver)
                          ── quality checks ───► fail the run, never publish bad data
                          ── polars ───────────► gold (marts + kpis.json, data/gold)
  ├─ silver snapshot ──► GitHub Release asset "data-latest"  (state between runs, no data in git)
  └─ Observable Framework build (Python data loaders read gold) ──► GitHub Pages
                                                    (static site, DuckDB-WASM queries in the browser)
```

## Layout

| Path | What |
|---|---|
| `src/commodity_pulse/portwatch.py` | PortWatch client: ArcGIS pagination, retries, parsing |
| `src/commodity_pulse/storage.py` | Parquet upsert (atomic writes), bronze dumps |
| `src/commodity_pulse/quality.py` | Data-quality gate |
| `src/commodity_pulse/marts.py` | Gold tables: country daily series, port weekly totals, KPIs |
| `web/` | Observable Framework site (`src/*.md` pages, `src/data/*.py` loaders, `src/components/`) |
| `.github/workflows/` | `ci.yml` (lint/type/test), `daily.yml` (refresh → deploy) |

## Run locally

```bash
uv sync
uv run commodity-pulse run --full     # first time: full history (~1.5 min, ~450k rows)
uv run commodity-pulse run            # daily: re-fetches the last 14 days, upserts
uv run commodity-pulse --help         # refresh / check / marts individually

cd web && npm install && npm run dev  # http://127.0.0.1:3000
```

Framework caches loader output and re-runs a loader only when *its own file* changes. After
rebuilding gold data locally, run `npm run clean`. CI always builds from scratch.

Configuration uses environment variables prefixed `CP_` (see `.env.example`).

## Quality gate

```bash
uv run ruff check --fix . && uv run ruff format . && uv run mypy && uv run pytest
```

Tests mock HTTP with `respx` and never touch the network.

## Deploy (one-time setup)

1. Push this folder to its own GitHub repository.
2. **Settings → Pages → Source: GitHub Actions.**
3. **Actions → "Daily refresh & deploy" → Run workflow.** The first run detects that no snapshot
   exists and does a full refresh. After that it runs every morning.

## Known data behaviour

- PortWatch publishes with a lag of about 4 days, then revises the tonnes of recent days, up or down.
  Headline KPIs and overview charts stop at the last settled day (`CP_PROVISIONAL_DAYS`, default 3, not
  yet verified). The daily job keeps each day's raw download for 90 days (artifact `portwatch-raw`) to
  measure the revisions.
