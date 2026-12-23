---
title: Methodology
---

<p class="eyebrow">About the data</p>

# Methodology

## What is measured

This site follows the cargo unloaded at 313 ports in the 22 EU countries with a coast, since January 2023.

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
about 0.5% of the official ro-ro tonnes at Calais and Dunkerque, the two ports where this was checked. Totals still include them.

## How the numbers are built

1. A GitHub Actions job runs every morning (07:00 UTC). It re-downloads the last 14 days from PortWatch,
   because PortWatch revises them.
2. Raw responses are validated with pydantic and stored as-is (bronze). They are then typed and de-duplicated into
   Parquet tables (silver).
3. Quality checks (duplicates, negative values, staleness, unknown ports, a country without data) gate the run. If any fails,
   nothing is published.
4. Gold tables add daily totals and rolling averages per country, weekly totals per port, and the headline
   comparisons. Year-on-year compares with the same 7 days 52 weeks earlier, so weekdays line up.
5. This site is rebuilt as static files. Filtering runs in your browser with DuckDB-WASM.

PortWatch revises the tonnes of recent days, up or down, so figures and charts leave out the newest 3 days. How
long the figures take to settle is still being measured.

## Caveats

- "Imports" means unloaded in the port, wherever the cargo comes from. Goods shipped from one EU port to
  another, or along one country's own coast, count too.
- Cargo can be bound for another country: crude oil landed in Rotterdam or Trieste goes on by pipeline. A
  country's figure is what its ports handle, not what it consumes.
- Small countries and ports receive few ships, so their weekly changes swing widely. Look at the trend first.
- PortWatch splits some port authorities into terminals (e.g. Fos, Port-de-Bouc, Port-Saint-Louis) and groups
  others into one port (e.g. Rotterdam).
- The Canaries, Madeira and the Azores are counted but not drawn on the map. French overseas territories are
  not included.

## Sources

IMF PortWatch (portwatch.imf.org), used under its open-data terms. Code: Python (polars, httpx,
pydantic) + Observable Framework.
