"""Orchestration: fetch → silver upsert → quality checks → gold marts."""

import json
import logging
from datetime import date, timedelta

import polars as pl

from commodity_pulse import marts, portwatch, quality, storage
from commodity_pulse.http import make_client
from commodity_pulse.schemas import (
    PORTS_KEY,
    PORTS_SCHEMA,
    PORTWATCH_DAILY_KEY,
    PORTWATCH_DAILY_SCHEMA,
    max_date,
)
from commodity_pulse.settings import Settings

log = logging.getLogger(__name__)

PORTS_FILE = "ports.parquet"
DAILY_FILE = "portwatch_daily.parquet"


def load_silver(s: Settings) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Read the silver tables ``(ports, daily)`` (empty frames when absent)."""
    return (
        storage.read_table(s.silver_dir / PORTS_FILE, PORTS_SCHEMA),
        storage.read_table(s.silver_dir / DAILY_FILE, PORTWATCH_DAILY_SCHEMA),
    )


def refresh(s: Settings, full: bool = False) -> None:
    """Fetch PortWatch into silver.

    Incremental by default: the last ``lookback_days`` are fetched again and merged in. A full
    refresh (also the first run) downloads from ``history_start`` and replaces the tables.
    """
    ports_path, daily_path = s.silver_dir / PORTS_FILE, s.silver_dir / DAILY_FILE
    full = full or not daily_path.exists()
    since = s.history_start
    if not full:
        last = max_date(pl.read_parquet(daily_path, columns=["date"]))
        since = last - timedelta(days=s.lookback_days)

    pages = [PORTWATCH_DAILY_SCHEMA.to_frame()]
    with make_client(s.http_timeout) as client:
        ports = portwatch.parse_ports(
            portwatch.fetch_ports(client, s.portwatch_ports_url, s.countries)
        )
        for records in portwatch.fetch_daily(client, s.portwatch_daily_url, s.countries, since):
            storage.write_bronze(s.raw_dir, "portwatch_daily", records)
            pages.append(portwatch.parse_daily(records))
    daily = pl.concat(pages)

    if full:
        storage.write_table(ports_path, ports)
        storage.write_table(daily_path, daily)
    else:
        storage.upsert(ports_path, ports, PORTS_KEY)
        storage.upsert(daily_path, daily, PORTWATCH_DAILY_KEY)
    log.info("PortWatch: %d rows since %s, %d ports", daily.height, since, ports.height)


def check(s: Settings, today: date) -> None:
    """Run the silver quality checks.

    Raises:
        quality.DataQualityError: If any check fails.
    """
    ports, daily = load_silver(s)
    if failures := quality.check_portwatch(daily, ports, s.countries, today):
        raise quality.DataQualityError("\n".join(failures))
    log.info("Quality checks passed")


def build_marts(s: Settings, today: date) -> None:
    """Build every gold table from silver."""
    ports, daily = load_silver(s)
    gold = s.gold_dir
    settled = max_date(daily) - timedelta(days=s.provisional_days)
    countries = marts.country_daily(daily, ports)
    storage.write_table(gold / "country_daily.parquet", countries)
    storage.write_table(gold / "port_weekly.parquet", marts.port_weekly(daily, settled))
    storage.write_table(gold / "ports.parquet", ports)
    headline = marts.kpis(countries, settled, today)
    (gold / "kpis.json").write_text(json.dumps(headline, indent=2, allow_nan=False))
    log.info("Gold marts written to %s", gold)
