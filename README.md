# CommodityPulse ⚓

Daily monitor of **France's seaborne raw-material imports**: tankers (energy, chemicals), dry bulk
(ores, coal, grain, fertilisers), containers and more, at 32 French ports. Since v2 it also
estimates **daily energy supply by goods family** (crude oil, refined products, LNG, coal) at the
7 main port authorities, with error bands from a backtest against official figures.

- **IMF PortWatch**: daily AIS-based import estimates per port and vessel type (ArcGIS REST API)
- **Eurostat `mar_go_qmc`**: official quarterly port tonnage by cargo type (SDMX API), used to
  check the estimates
- **SDES DiDo**: annual port goods per port (splits each vessel type's tonnes into goods families)
  and monthly national oil imports (backtest)

```
GitHub Actions (daily 07:00 UTC)
  └─ commodity-pulse run ── httpx + pydantic ──► bronze (raw NDJSON/TSV, data/raw)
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
| `src/commodity_pulse/sources/` | API clients: ArcGIS pagination, Eurostat TSV parsing, DiDo CSVs |
| `src/commodity_pulse/scope.py` | Transport modes, the 7 ports and their PortWatch terminals, goods families |
| `src/commodity_pulse/profiles.py` | Goods mix per port, vessel type and year (gold `port_profiles`) |
| `src/commodity_pulse/estimate.py` | Daily supply per port and goods family (gold `supply_daily`), mix pooled over the 3 previous years |
| `src/commodity_pulse/backtest.py` | Estimate vs official figures, monthly national and annual per port, error bands |
| `src/commodity_pulse/storage.py` | Parquet upsert (atomic writes), bronze dumps |
| `src/commodity_pulse/quality.py` | Data-quality gate |
| `src/commodity_pulse/marts.py` | Gold tables (rolling averages, YoY, anomalies, PortWatch-vs-Eurostat, national supply by family) and the hand-curated PortWatch terminal → Eurostat port-authority mapping |
| `web/` | Observable Framework site (`src/*.md` pages, `src/data/*.py` loaders, `src/components/`) |
| `.github/workflows/` | `ci.yml` (lint/type/test), `daily.yml` (refresh → deploy) |

## Run locally

```bash
uv sync
uv run commodity-pulse run --full     # first time: full history (~3 min, ~93k rows)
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

- PortWatch publishes with a lag of about 4 days, and the **newest ~3 days come in far below
  normal**, then get revised. Headline KPIs and overview charts stop at the last settled day
  (`CP_PROVISIONAL_DAYS`, default 3). Bronze snapshots are kept, so you can measure the real
  revision pattern and tune this value.
- Eurostat reports port *authorities*; PortWatch reports *terminals*. See `EUROSTAT_PORT_GROUP` in `marts.py`.
