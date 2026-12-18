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

Ro-ro ferries (trucks, trailers, vehicles) are left out of the charts: PortWatch captures
about 0.5% of the official ro-ro tonnes at Calais and Dunkerque. Totals still include them.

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

## Energy supply by goods family

PortWatch knows the vessel type, not the cargo. The energy pages split each port's daily tanker
and bulk-carrier tonnes into goods families (crude oil, refined products, LNG, coal, and the rest)
using the port's goods mix from **SDES DiDo** annual port statistics. The mix is pooled over the
3 years *before* the estimated day, so an estimate never uses data published after it. This makes
the mix stable, but slow to follow a sharp change (e.g. a power plant that stops burning coal).

The estimate is checked against official figures:

- **Monthly, national** (crude oil and refined products): SDES monthly energy statistics. They
  count every port, pipeline, rail and road, so the estimate sits below them. Crude oil runs about
  10% below; refined products about 25–30% below since 2022.
- **Annual, per port** (every family, LNG included): DiDo inbound tonnes.

The estimate is not corrected. The shaded range on the charts shows where the official figure has
been, given the estimate, in 80% of past months (10th to 90th percentile of the ratio estimate ÷
official). An *unusual week* uses the same rule as for ports: a 7-day average at least 2.5
standard deviations from the previous 90 days.

## Caveats

- Small ports with few calls produce noisy daily series. Prefer the 28-day view.
- PortWatch splits port authorities into terminals (e.g. Fos, Port-de-Bouc, Port-Saint-Louis). The quarterly check
  rolls them up to the authority Eurostat reports.
- Overseas territories are not included (PortWatch country code `FRA` covers metropolitan France and Corsica).

## Sources

IMF PortWatch (portwatch.imf.org), Eurostat (ec.europa.eu/eurostat, dataset `mar_go_qmc`), SDES DiDo
(data.statistiques.developpement-durable.gouv.fr: port goods, monthly energy statistics).
Both are used under their open-data terms. Code: Python (polars, httpx, pydantic) + Observable Framework.
