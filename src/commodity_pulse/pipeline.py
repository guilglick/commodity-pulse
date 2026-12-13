"""Orchestration: fetch → silver upsert → quality checks → gold marts."""

import json
import logging
from datetime import date, timedelta
from enum import StrEnum

import polars as pl

from commodity_pulse import marts, quality, storage
from commodity_pulse.http import make_client
from commodity_pulse.schemas import (
    EUROSTAT_CARGO_KEY,
    EUROSTAT_CARGO_SCHEMA,
    PORTS_KEY,
    PORTS_SCHEMA,
    PORTWATCH_DAILY_KEY,
    PORTWATCH_DAILY_SCHEMA,
    max_date,
)
from commodity_pulse.settings import Settings
from commodity_pulse.sources import eurostat, portwatch

log = logging.getLogger(__name__)


class Source(StrEnum):
    """Which source(s) `refresh` fetches."""

    PORTWATCH = "portwatch"
    EUROSTAT = "eurostat"
    ALL = "all"


SILVER_TABLES = {
    "ports": ("ports.parquet", PORTS_SCHEMA),
    "daily": ("portwatch_daily.parquet", PORTWATCH_DAILY_SCHEMA),
    "cargo": ("eurostat_port_cargo.parquet", EUROSTAT_CARGO_SCHEMA),
}


def load_silver(s: Settings) -> dict[str, pl.DataFrame]:
    """Read all silver tables (empty frames when absent)."""
    return {
        name: storage.read_table(s.silver_dir / file, schema)
        for name, (file, schema) in SILVER_TABLES.items()
    }


def refresh(s: Settings, source: Source, full: bool = False) -> None:
    """Fetch new data from the selected source(s) and upsert it into the silver layer."""
    silver = s.silver_dir
    with make_client(s.http_timeout) as client:
        if source in (Source.PORTWATCH, Source.ALL):
            ports_raw = portwatch.fetch_ports(client, s.portwatch_ports_url, s.country_iso3)
            storage.upsert(silver / "ports.parquet", portwatch.parse_ports(ports_raw), PORTS_KEY)

            daily_path = silver / "portwatch_daily.parquet"
            since = None
            if not full and daily_path.exists():
                last = max_date(pl.read_parquet(daily_path, columns=["date"]))
                since = last - timedelta(days=s.lookback_days)
            records = portwatch.fetch_daily(client, s.portwatch_daily_url, s.country_iso3, since)
            storage.write_bronze(s.raw_dir, "portwatch_daily", records)
x            merged = storage.upsert(daily_path, portwatch.parse_daily(records), PORTWATCH_DAILY_KEY)
            log.info(
                "PortWatch: fetched %d rows since %s → %d total", len(records), since, merged.height
            )

        if source in (Source.EUROSTAT, Source.ALL):
            text = eurostat.fetch_tsv(client, s.eurostat_url, s.eurostat_start)
            s.raw_dir.mkdir(parents=True, exist_ok=True)
            (s.raw_dir / f"eurostat_mar_go_qmc_{date.today():%Y%m%d}.tsv").write_text(text)
            cargo = eurostat.parse_tsv(text)
            merged = storage.upsert(
                silver / "eurostat_port_cargo.parquet", cargo, EUROSTAT_CARGO_KEY
            )
            log.info("Eurostat: parsed %d rows → %d total", cargo.height, merged.height)


def check(s: Settings, today: date) -> None:
    """Run all silver quality checks.

    Raises:
        quality.DataQualityError: If any check fails.
    """
    t = load_silver(s)
    failures = [
        *quality.check_portwatch(t["daily"], t["ports"], today),
        *quality.check_eurostat(t["cargo"]),
    ]
    if failures:
        raise quality.DataQualityError("\n".join(failures))
    log.info("Quality checks passed")


def build_marts(s: Settings, today: date) -> None:
    """Build every gold table from silver."""
    t = load_silver(s)
    gold = s.gold_dir
    france = marts.france_daily(t["daily"])
    ports = marts.ports_summary(t["ports"], t["daily"])
    storage.write_table(gold / "france_daily.parquet", france)
    storage.write_table(gold / "port_daily.parquet", marts.port_daily(t["daily"]))
    storage.write_table(gold / "ports.parquet", ports)
    storage.write_table(
        gold / "quarterly_compare.parquet",
        marts.quarterly_compare(t["daily"], t["ports"], t["cargo"]),
    )
    storage.write_table(gold / "eurostat_port_cargo.parquet", t["cargo"])
    headline = marts.kpis(france, ports, today, s.provisional_days)
    (gold / "kpis.json").write_text(json.dumps(headline, indent=2))
    log.info("Gold marts written to %s", gold)
