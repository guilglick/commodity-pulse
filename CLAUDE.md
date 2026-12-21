# CommodityPulse: project guide for Claude

Daily monitor of France's seaborne raw-material imports. **Learning project**: the owner wants to
understand how an end-to-end data product is built, so explain design choices and trade-offs briefly.
Global standards in `~/.claude/CLAUDE.md` apply (uv, ruff, mypy strict, pytest, polars, httpx, pydantic).

Live site: https://guilglick.github.io/commodity-pulse/ · Repo: github.com/guilglick/commodity-pulse (public)

## Architecture (one direction of dependencies; README.md has the full picture)

`cli` → `pipeline` → `sources/{portwatch,eurostat,dido}` (network, via `http`), `storage` (files),
`quality`, `marts`, `profiles`, `estimate` and `backtest` (pure). `schemas`, `scope` and
`settings` are shared leaves.
- `scope.py`: transport modes, the 7 ports (DiDo LOCODE → PortWatch terminals), goods
  families and which vessel type carries which. Every supply table names them the same way.
- `sources/*` never touch files; `storage` never touches the network; `quality`, `marts`,
  `profiles`, `estimate` and `backtest` do no I/O.
- `pipeline` is the only module that combines them; `cli` only parses options and calls it.

`commodity-pulse run` = refresh → check → marts. Each source refreshes on its own; failures are
raised together at the end (`pipeline.RefreshError`), so `run` stops before check.
- `sources/`: PortWatch (ArcGIS, paginated 1000 rows/page, incremental with a 14-day lookback
  because PortWatch revises recent days; its pydantic payload models live in `portwatch.py`) and
  Eurostat `mar_go_qmc` (one TSV call), and SDES DiDo port goods (one CSV, annual, all ports since
  2000; DiDo goods columns → `scope.Family` in `dido.py`) plus SDES monthly national oil imports
  (DiDo "Conjoncture mensuelle de l'énergie", file 3.3; the newest listed month is empty until
  published).
- `profiles.py`: per scope port and year, each goods family's share of a vessel type's inbound
  tonnes (gold `port_profiles`).
- `estimate.py`: gold `supply_daily`, PortWatch daily tonnes per scope port and vessel type split
  into goods families with the goods mix pooled over the 3 profile years *before* the day's year
  (no look-ahead). Has a `mode` column (`sea` only so far).
- `backtest.py`: gold `backtest_monthly` (scope ports vs SDES national monthly crude/refined
  imports, silver `energy_imports`), `backtest_annual` (per port vs DiDo), `backtest_summary`
  (per-family ratio p10/median/p90 = error bands; the estimate is never calibrated).
- `quality.py`: gate. A failure exits non-zero, so the daily job never deploys bad data.
- `marts.py`: pure polars functions (tested), plus the hand-curated PortWatch terminal → Eurostat
  port-authority mapping (e.g. Fos/Port-de-Bouc → FRMRS). `supply_national` (per family, with
  anomaly flags and `avg28_official_low/high` bands) and `kpis.json["supply"]` feed the energy pages.

## Data contract

- `data/raw/`: bronze, timestamped raw API dumps. An audit trail, never read by the pipeline.
- `data/silver/`: typed tables upserted on the keys in `schemas.py`. The persisted state: CI keeps it
  as the `data-latest` release asset; `run --full` re-downloads it from the APIs.
- `data/gold/`: marts + `kpis.json`, derived from silver only, always rebuildable with `marts`.
- Parquet only, atomic writes. Dates are calendar days (PortWatch daily, Eurostat quarterly);
  DiDo has a `year` only.
- Units: PortWatch `import*`/`export*` are metric tonnes (estimated), `portcalls*` are counts;
  Eurostat `tonnes` is converted from the API's thousand tonnes in `eurostat.parse_tsv`; DiDo
  `tonnes` are tonnes; `energy_imports.tonnes` is converted from the file's thousand tonnes.

## Web and CI

- `web/`: Observable Framework. `src/*.md` pages, `src/data/*.py` loaders (run via `uv run`, read gold),
  `src/components/theme.js` (palette and formatting), `charts.js`. Browser-side SQL via DuckDB-WASM.
- `.github/workflows/ci.yml` (lint/type/test on push), `daily.yml` (07:00 UTC: restore silver from
  release asset `data-latest` → run → upload snapshot → build site → deploy Pages).

## Commands

```bash
uv run commodity-pulse run [--full]          # pipeline (first run needs --full, ~3 min)
uv run ruff check --fix . && uv run ruff format . && uv run mypy && uv run pytest
cd web && npm run clean && npm run dev        # local site; clean is needed after gold changes
gh run list / gh run view <id> --log-failed   # CI and deploy debugging
```

Node is installed user-space: non-interactive shells need `export PATH="$HOME/.local/node/bin:$PATH"`.

## Gotchas learned the hard way

- **PortWatch's newest ~3 days arrive heavily under-counted**, then get revised. KPIs and overview charts
  stop at `window_end` = latest − `CP_PROVISIONAL_DAYS` (3, a heuristic; bronze snapshots let you measure it).
- ArcGIS reports errors, rate limiting (429) included, as **HTTP 200 with an `error` body**, so
  HTTP-level retries never see them. `portwatch._fetch_page` retries transient body codes itself.
- PortWatch LOCODEs look like `"FR BAY"` (normalised to `FRBAY`) and are sometimes null.
- Eurostat `rep_mar` looks like `FR_1FRDKK` → `FRDKK`. `FR` = national total, kept. `FR_1` = coastline aggregate, dropped.
  `mar_go_qm_fr` returns 413 (too big), so use `mar_go_qmc` with key `Q.THS_T..IN.`.
- `.gitignore` uses `/data/` (anchored). Plain `data/` also hid `web/src/data/` loaders. Ruff skips
  gitignored files, so check what is tracked with `git add -n .`.
- Framework caches loader output and re-runs a loader only when *its file* changes. Run `npm run clean` locally.
- Plot: stacked tooltips with `order: [...]` need an explicit `z` channel. Separator lines on stacked
  areas need `stackY2` (`stackY` gives the midline).
- Plot log scales: the default axis (d3 log tickFormat) blanks some ticks even with explicit `ticks`.
  Draw labels as `Plot.text` with `y: {axis: null}` (see `supply-port.md`).
- GitHub Actions: `astral-sh/setup-uv` has no floating major tag past v7. Pin an exact version (`@v10.4.2`).
- Visual checks without the Chrome extension: puppeteer-core against the installed Chrome (scratchpad), screenshots + console errors.

## Design rules for the dashboard

Vessel-type colours are fixed everywhere (tanker blue, dry bulk orange, container aqua, general cargo
yellow, ro-ro magenta; dark-mode steps in `theme.js`), validated for colour-blindness. Goods families
(supply pages only, `FAMILIES` in `theme.js`): crude violet, refined aqua, LNG yellow, coal green,
residual families grey; the stacking order is what passed the validator, keep it. The map uses at most
3 hues + grey "Other". Every chart has a legend, a crosshair/tooltip and a table view. No dual axes.
Ro-ro is not shown (PortWatch captures ~0.5% of ferry freight; totals still include it). Layout:
top bar with the main pages (`header` in `observablehq.config.js`), sidebar 200px and folded by
default (a `head` script seeds `sessionStorage`), white cards on a light page (`style.css`),
90-day sparklines in stat tiles (`charts.sparkline`), a small `.eyebrow` label above each `h1`.

## Status and next ideas

v1 done and deployed (2026-12-08). v2 phases 1–7 done (energy supply pages: `supply.md`,
`supply-port.md`); see `docs/JOURNAL.md`. Deferred: PortWatch chokepoints (Suez/Hormuz transits), Eurostat
Comext (HS products × partner country × sea transport), revision analysis to tune `provisional_days`,
seasonality-aware anomalies, alerting (GitHub issue on unusual weeks).
