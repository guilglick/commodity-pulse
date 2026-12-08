---
title: Methodology
---

# Methodology

## What is measured

**IMF PortWatch** estimates, for every port and day, the tonnage that cargo vessels load and unload.
It works from AIS vessel positions and changes in each ship's draught. These are *estimates*
of seaborne trade volume, not customs declarations. They are published with a lag of a few days, and recent
days are often revised.

**Eurostat `mar_go_qmc`** gives the official quarterly gross weight of goods handled in each main port,
by cargo type. It is published several months after the quarter ends.

## The raw-material lens

PortWatch does not identify the commodity, only the vessel type. Vessel type is a good proxy at port level:

| Vessel type | Typically carries | Eurostat cargo |
|---|---|---|
| Tanker | crude oil, refined products, LNG, chemicals | Liquid bulk |
| Dry bulk | iron ore, coal, grain, fertilisers, aggregates | Dry bulk |
| Container | manufactured and semi-finished goods | Containers |
| General cargo | steel, timber, project cargo | Other cargo |
| Ro-ro | vehicles, trucks, trailers | Ro-ro units |

## How the numbers are built

1. A GitHub Actions job runs every morning (07:00 UTC). It re-downloads the last 14 days from PortWatch,
   because PortWatch revises them, plus the full Eurostat series.
2. Raw responses are validated with pydantic and stored as-is (bronze). They are then typed and de-duplicated into
   Parquet tables (silver).
3. Quality checks (duplicates, negative values, staleness, unknown ports) gate the run. If any fails,
   nothing is published.
4. Gold tables add rolling averages, a weekday-aligned year-on-year comparison and anomaly scores. An
   *unusual week* means the 7-day average sits at least 2.5 standard deviations from that port's previous 90 days.
5. This site is rebuilt as static files. Filtering runs in your browser with DuckDB-WASM.

## Caveats

- Small ports with few calls produce noisy daily series. Prefer the 28-day view.
- PortWatch splits port authorities into terminals (e.g. Fos, Port-de-Bouc, Port-Saint-Louis). The quarterly check
  rolls them up to the authority Eurostat reports.
- Overseas territories are not included (PortWatch country code `FRA` covers metropolitan France and Corsica).

## Sources

IMF PortWatch (portwatch.imf.org), Eurostat (ec.europa.eu/eurostat, dataset `mar_go_qmc`).
Both are used under their open-data terms. Code: Python (polars, httpx, pydantic) + Observable Framework.
