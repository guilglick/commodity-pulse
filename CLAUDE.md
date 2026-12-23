# CommodityPulse: project guide for Claude

Daily monitor of Europe's seaborne imports (22 coastal EU countries). **Learning project**: the owner wants to
understand how an end-to-end data product is built, so explain design choices and trade-offs briefly.
Global standards in `~/.claude/CLAUDE.md` apply (uv, ruff, mypy strict, pytest, polars, httpx, pydantic).

Live site: https://guilglick.github.io/commodity-pulse/ · Repo: github.com/guilglick/commodity-pulse (public)

## Keep it simple (most important rule)
- I delegate the typing, not the design: "Staying in control" in my global CLAUDE.md applies
  (plan first, small changes, walk me through each one, ask before a new dependency, module or
  pattern).
- No layers, base classes, registries or config options without a current use. A plain function
  beats a class.
- Few files, each with one job. Keep files under ~300 lines and functions under ~40 (ruff `C90`
  and `PL` enforce complexity).

## Architecture

See `ARCHITECTURE.md`: modules, what each never does, data flow, data contract (raw / silver /
gold, units). Read it before changing the structure, and propose updates when it changes.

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

- PortWatch revises the **tonnes** of recent days, up or down; port calls did not move (France, December 2026).
  KPIs and overview charts stop at `window_end` = latest − `CP_PROVISIONAL_DAYS` (3, unverified). The daily job
  keeps raw downloads for 90 days (artifact `portwatch-raw`) to measure it.
- ArcGIS reports errors, rate limiting (429) included, as **HTTP 200 with an `error` body**, so
  HTTP-level retries never see them. `portwatch._fetch_page` retries transient body codes itself.
- PortWatch LOCODEs look like `"FR BAY"` (normalised to `FRBAY`) and are sometimes null.
- `.gitignore` uses `/data/` (anchored). Plain `data/` also hid `web/src/data/` loaders. Ruff skips
  gitignored files, so check what is tracked with `git add -n .`.
- Framework caches loader output and re-runs a loader only when *its file* changes. Run `npm run clean` locally.
- Framework wraps a bare `${...}` line in a `<p>`, which is capped at 640px. Wrap block content in a `<div>`.
- Plot: stacked tooltips with `order: [...]` need an explicit `z` channel. Separator lines on stacked
  areas need `stackY2` (`stackY` gives the midline).
- GitHub Actions: `astral-sh/setup-uv` has no floating major tag past v7. Pin an exact version (`@v10.4.2`).
- Visual checks without the Chrome extension: puppeteer-core against the installed Chrome (scratchpad), screenshots + console errors.

## Design rules for the dashboard

Vessel-type colours are fixed everywhere (owner's palette: tanker `#001427`, dry bulk `#D98324`, container
`#A40606`, general cargo `#FBF2C0`; `theme.js` lightens navy and red in dark mode, and has darker `line` steps for
cream on white), checked for colour-blindness. The map uses at most
3 hues + grey "Other". Every chart has a legend, a crosshair/tooltip and a table view. No dual axes.
Ro-ro is not shown (PortWatch captures ~0.5% of ferry freight; totals still include it). Layout:
top bar with the main pages (`header` in `observablehq.config.js`), sidebar 200px and folded by
default (a `head` script seeds `sessionStorage`), white cards on a light page (`style.css`),
90-day sparklines in stat tiles (`charts.sparkline`), a small `.eyebrow` label above each `h1`.

## Workflow
Phased, from the roadmap in `docs/JOURNAL.md`. Stop for my review after each phase and add a
journal entry.

## Status

**v3 online since 2026-12-23: a simple overview of maritime inflows into Europe, from PortWatch only**
(phases 9 to 13). Next: check that `provisional_days` (3) suits every country.
Roadmap in `docs/JOURNAL.md`. The removed code (Eurostat, DiDo, goods-family
estimate, backtest) is at the git tag `v2-energy`.
