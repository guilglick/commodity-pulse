"""Orchestration: fetch → silver upsert → quality checks → gold marts."""

import json
import logging
from collections.abc import Callable
from datetime import date, timedelta
from enum import StrEnum

import httpx
import polars as pl

from commodity_pulse import backtest, estimate, marts, profiles, quality, storage
from commodity_pulse.http import make_client
from commodity_pulse.schemas import (
    DIDO_PORT_GOODS_KEY,
    DIDO_PORT_GOODS_SCHEMA,
    ENERGY_IMPORTS_KEY,
    ENERGY_IMPORTS_SCHEMA,
    EUROSTAT_CARGO_KEY,
    EUROSTAT_CARGO_SCHEMA,
    PORTS_KEY,
    PORTS_SCHEMA,
    PORTWATCH_DAILY_KEY,
    PORTWATCH_DAILY_SCHEMA,
    max_date,
)
from commodity_pulse.settings import Settings
from commodity_pulse.sources import dido, eurostat, portwatch

log = logging.getLogger(__name__)


class Source(StrEnum):
    """Which source(s) `refresh` fetches."""

    PORTWATCH = "portwatch"
    EUROSTAT = "eurostat"
    DIDO = "dido"
    ALL = "all"


SILVER_TABLES = {
    "ports": ("ports.parquet", PORTS_SCHEMA),
    "daily": ("portwatch_daily.parquet", PORTWATCH_DAILY_SCHEMA),
    "cargo": ("eurostat_port_cargo.parquet", EUROSTAT_CARGO_SCHEMA),
    "port_goods": ("dido_port_goods.parquet", DIDO_PORT_GOODS_SCHEMA),
    "energy_imports": ("energy_imports.parquet", ENERGY_IMPORTS_SCHEMA),
}


def load_silver(s: Settings) -> dict[str, pl.DataFrame]:
    """Read all silver tables (empty frames when absent)."""
    return {
        name: storage.read_table(s.silver_dir / file, schema)
        for name, (file, schema) in SILVER_TABLES.items()
    }


class RefreshError(ExceptionGroup[Exception]):
    """Raised after a refresh when one or more sources failed; the others were still refreshed."""


def _refresh_portwatch(client: httpx.Client, s: Settings, full: bool) -> None:
    silver = s.silver_dir
    ports_raw = portwatch.fetch_ports(client, s.portwatch_ports_url, s.country_iso3)
    storage.upsert(silver / "ports.parquet", portwatch.parse_ports(ports_raw), PORTS_KEY)

    daily_path = silver / "portwatch_daily.parquet"
    since = None
    if not full and daily_path.exists():
        last = max_date(pl.read_parquet(daily_path, columns=["date"]))
        since = last - timedelta(days=s.lookback_days)
    records = portwatch.fetch_daily(client, s.portwatch_daily_url, s.country_iso3, since)
    storage.write_bronze(s.raw_dir, "portwatch_daily", records)
    merged = storage.upsert(daily_path, portwatch.parse_daily(records), PORTWATCH_DAILY_KEY)
    log.info("PortWatch: fetched %d rows since %s → %d total", len(records), since, merged.height)


def _refresh_eurostat(client: httpx.Client, s: Settings, full: bool) -> None:
    text = eurostat.fetch_tsv(client, s.eurostat_url, s.eurostat_start)
    s.raw_dir.mkdir(parents=True, exist_ok=True)
    (s.raw_dir / f"eurostat_mar_go_qmc_{date.today():%Y%m%d}.tsv").write_text(text)
    cargo = eurostat.parse_tsv(text)
    merged = storage.upsert(s.silver_dir / "eurostat_port_cargo.parquet", cargo, EUROSTAT_CARGO_KEY)
    log.info("Eurostat: parsed %d rows → %d total", cargo.height, merged.height)


def _refresh_dido(client: httpx.Client, s: Settings, full: bool) -> None:
    s.raw_dir.mkdir(parents=True, exist_ok=True)
    text = dido.fetch_csv(client, s.dido_port_goods_url)
    (s.raw_dir / f"dido_port_goods_{date.today():%Y%m%d}.csv").write_text(text)
    goods = dido.parse_csv(text)
    merged = storage.upsert(s.silver_dir / "dido_port_goods.parquet", goods, DIDO_PORT_GOODS_KEY)
    log.info("DiDo: parsed %d rows → %d total", goods.height, merged.height)

    text = dido.fetch_csv(client, s.dido_oil_monthly_url)
    (s.raw_dir / f"dido_oil_monthly_{date.today():%Y%m%d}.csv").write_text(text)
    imports = dido.parse_oil_imports(text)
    merged = storage.upsert(s.silver_dir / "energy_imports.parquet", imports, ENERGY_IMPORTS_KEY)
    log.info("DiDo oil imports: parsed %d rows → %d total", imports.height, merged.height)


# Full history and incremental runs only differ for PortWatch; the others re-download everything.
REFRESHERS: dict[Source, Callable[[httpx.Client, Settings, bool], None]] = {
    Source.PORTWATCH: _refresh_portwatch,
    Source.EUROSTAT: _refresh_eurostat,
    Source.DIDO: _refresh_dido,
}


def refresh(s: Settings, source: Source, full: bool = False) -> None:
    """Fetch new data from the selected source(s) and upsert it into the silver layer.

    Each source is refreshed on its own: one that fails does not stop the others.

    Raises:
        RefreshError: After every selected source was tried, if any of them failed. It holds
            each source's exception.
    """
    selected = list(REFRESHERS) if source is Source.ALL else [source]
    failed: list[Source] = []
    errors: list[Exception] = []
    with make_client(s.http_timeout) as client:
        for name in selected:
            try:
                REFRESHERS[name](client, s, full)
            except Exception as exc:  # any failure: logged now, re-raised below in RefreshError
                log.exception("%s: refresh failed", name)
                exc.add_note(f"source: {name}")
                failed.append(name)
                errors.append(exc)
    if errors:
        raise RefreshError(f"refresh failed for: {', '.join(failed)}", errors)


def check(s: Settings, today: date) -> None:
    """Run all silver quality checks.

    Raises:
        quality.DataQualityError: If any check fails.
    """
    t = load_silver(s)
    failures = [
        *quality.check_portwatch(t["daily"], t["ports"], today),
        *quality.check_eurostat(t["cargo"]),
        *quality.check_dido(t["port_goods"], today),
        *quality.check_energy_imports(t["energy_imports"], today),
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
    port_profiles = profiles.port_profiles(t["port_goods"])
    storage.write_table(gold / "port_profiles.parquet", port_profiles)
    supply = estimate.daily_supply(t["daily"], port_profiles)
    storage.write_table(gold / "supply_daily.parquet", supply)
    monthly = backtest.monthly_national(supply, t["energy_imports"])
    storage.write_table(gold / "backtest_monthly.parquet", monthly)
    summary = backtest.summary(monthly)
    storage.write_table(gold / "backtest_summary.parquet", summary)
    storage.write_table(
        gold / "backtest_annual.parquet", backtest.annual_ports(supply, t["port_goods"])
    )
    national = marts.supply_national(supply, summary)
    storage.write_table(gold / "supply_national.parquet", national)
    headline = marts.kpis(france, ports, today, s.provisional_days)
    headline["supply"] = marts.supply_kpis(national, date.fromisoformat(headline["window_end"]))
    (gold / "kpis.json").write_text(json.dumps(headline, indent=2))
    log.info("Gold marts written to %s", gold)
