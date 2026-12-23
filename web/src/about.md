---
title: Methodology
---

<p class="eyebrow">About the data</p>

# Methodology

## What is measured

**IMF PortWatch** estimates, for every port and day, the tonnage that cargo vessels load and unload.
It works from AIS vessel positions and changes in each ship's draught. These are *estimates*
of seaborne trade volume, not customs declarations. They are published with a lag of a few days, and recent
days are often revised.

## The raw-material lens

PortWatch does not identify the commodity, only the vessel type. Vessel type is a good proxy at port level:

| Vessel type | Typically carries |
|---|---|
| Tanker | crude oil, refined products, LNG, chemicals |
| Dry bulk | iron ore, coal, grain, fertilisers, aggregates |
| Container | manufactured and semi-finished goods |
| General cargo | steel, timber, project cargo |

Ro-ro ferries (trucks, trailers, vehicles) are left out of the charts: PortWatch captures
about 0.5% of the official ro-ro tonnes at Calais and Dunkerque. Totals still include them.

## How the numbers are built

1. A GitHub Actions job runs every morning (07:00 UTC). It re-downloads the last 14 days from PortWatch,
   because PortWatch revises them.
2. Raw responses are validated with pydantic and stored as-is (bronze). They are then typed and de-duplicated into
   Parquet tables (silver).
3. Quality checks (duplicates, negative values, staleness, unknown ports) gate the run. If any fails,
   nothing is published.
4. Gold tables add rolling averages, a weekday-aligned year-on-year comparison and anomaly scores. An
   *unusual week* means the 7-day average sits at least 2.5 standard deviations from that port's previous 90 days.
5. This site is rebuilt as static files. Filtering runs in your browser with DuckDB-WASM.

## Caveats

- Small ports with few calls produce noisy daily series. Prefer the 28-day view.
- PortWatch splits port authorities into terminals (e.g. Fos, Port-de-Bouc, Port-Saint-Louis).
- Overseas territories are not included (PortWatch country code `FRA` covers metropolitan France and Corsica).

## Sources

IMF PortWatch (portwatch.imf.org), used under its open-data terms. Code: Python (polars, httpx,
pydantic) + Observable Framework.
