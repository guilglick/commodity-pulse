"""Gold marts: pure polars functions from silver frames to dashboard-ready tables."""

from datetime import date, timedelta
from typing import Any

import polars as pl

from commodity_pulse.schemas import VESSEL_TYPES, max_date
from commodity_pulse.scope import ENERGY

# Eurostat reports by port authority, while PortWatch splits authorities into terminals.
# PortWatch portid → Eurostat UN/LOCODE of the authority that reports its traffic.
# Ports not listed use their own LOCODE when Eurostat publishes it.
EUROSTAT_PORT_GROUP: dict[str, str] = {
    # Grand Port Maritime de Marseille (Fos, Lavéra, Port-Saint-Louis, Berre)
    "port351": "FRMRS",  # Fos
    "port990": "FRMRS",  # Port-de-Bouc
    "port976": "FRMRS",  # Port-Saint-Louis-du-Rhône
    "port2136": "FRMRS",  # Berre
    # Nantes-Saint-Nazaire
    "port765": "FRNTE",  # Montoir
    "port1222": "FRNTE",  # Saint-Nazaire
    # HAROPA: Antifer is Le Havre's oil terminal; Port-Jérôme reports with Rouen
    "port2137": "FRLEH",  # Antifer
    "port958": "FRURO",  # Port-Jérôme
    # Bordeaux and La Rochelle
    "port2448": "FRBOD",  # Le Verdon
    "port620": "FRLRH",  # La Pallice
}

IMPORT_COLS = ["import", *(f"import_{v}" for v in VESSEL_TYPES)]

# PortWatch vessel type ↔ Eurostat cargo code, for cross-checking AIS estimates against statistics
VESSEL_TO_CARGO = {
    "import": "TOTAL",
    "import_tanker": "LBK",
    "import_dry_bulk": "DBK",
    "import_container": "LCNT",
    "import_roro": "RO_TOT",
    "import_general_cargo": "OTH",
}

ANOMALY_Z = 2.5
BASELINE_DAYS = 91
YOY_LAG_DAYS = 364  # 52 weeks keeps weekdays aligned


def complete_grid(daily: pl.DataFrame, by: str = "portid") -> pl.DataFrame:
    """Give every ``by`` group one row per calendar day; missing days stay null (never zero).

    Row-based rolling windows downstream rely on this contiguity.
    """
    days = daily.select(pl.date_range(pl.col("date").min(), pl.col("date").max(), "1d"))
    grid = daily.select(by).unique().join(days, how="cross")
    return grid.join(daily, on=[by, "date"], how="left").sort(by, "date")


def france_daily(daily: pl.DataFrame) -> pl.DataFrame:
    """National daily imports by vessel type (long format), with rolling and year-ago averages.

    Columns: date, vessel_type, tonnes, avg7, avg28, avg7_ly.
    """
    return (
        daily.group_by("date")
        .agg(pl.col(IMPORT_COLS).sum())
        .unpivot(index="date", variable_name="vessel_type", value_name="tonnes")
        .with_columns(
            pl.col("vessel_type").replace({"import": "total"}).str.strip_prefix("import_")
        )
        .sort("vessel_type", "date")
        .pipe(_add_rolling, by="vessel_type", col="tonnes")
    )


def port_daily(daily: pl.DataFrame) -> pl.DataFrame:
    """Per-port daily imports with rolling averages and a z-score anomaly flag.

    See ``_add_anomaly`` for the flag.
    """
    return (
        complete_grid(daily)
        .select("date", "portid", "portcalls", *IMPORT_COLS)
        .pipe(_add_rolling, by="portid", col="import")
        .pipe(_add_anomaly, by="portid")
    )


def supply_national(supply: pl.DataFrame, summary: pl.DataFrame) -> pl.DataFrame:
    """National daily supply per goods family (scope ports, sea), with averages, flags and bands.

    Args:
        supply: Gold ``supply_daily``.
        summary: Gold ``backtest_summary`` (error bands per family).

    Returns:
        One row per day and family: date, family, tonnes, avg7, avg28, avg7_ly, zscore,
        anomaly, avg28_official_low, avg28_official_high. The last two are where national
        official imports (all ports and modes) per day have been, given the 28-day average,
        in 80% of past months; null for families without a backtest.
    """
    bands = summary.select("family", low_divisor="ratio_p90", high_divisor="ratio_p10")
    return (
        supply.group_by("date", "family")
        .agg(pl.col("tonnes_est").sum().alias("tonnes"))
        .pipe(complete_grid, by="family")
        .pipe(_add_rolling, by="family", col="tonnes")
        .pipe(_add_anomaly, by="family")
        .join(bands, on="family", how="left")
        .with_columns(
            avg28_official_low=pl.col("avg28") / pl.col("low_divisor"),
            avg28_official_high=pl.col("avg28") / pl.col("high_divisor"),
        )
        .drop("low_divisor", "high_divisor")
        .sort("family", "date")
    )


def ports_summary(ports: pl.DataFrame, daily: pl.DataFrame, days: int = 90) -> pl.DataFrame:
    """Port reference enriched with recent average daily imports and the dominant vessel type."""
    cutoff = max_date(daily) - timedelta(days=days - 1)
    recent = (
        daily.filter(pl.col("date") >= cutoff)
        .group_by("portid")
        .agg(pl.col(IMPORT_COLS).mean(), pl.col("portcalls").sum().alias("portcalls_recent"))
    )
    types = [f"import_{v}" for v in VESSEL_TYPES]
    dominant = pl.concat_list(types).list.arg_max().replace_strict(dict(enumerate(VESSEL_TYPES)))
    return (
        ports.join(recent, on="portid", how="left")
        .with_columns(dominant_type=pl.when(pl.col("import") > 0).then(dominant))
        .rename({c: f"avg_{c}" for c in IMPORT_COLS})
        .sort("avg_import", descending=True, nulls_last=True)
    )


def quarterly_compare(
    daily: pl.DataFrame, ports: pl.DataFrame, eurostat: pl.DataFrame
) -> pl.DataFrame:
    """PortWatch imports summed per quarter vs Eurostat inward tonnes, per port and nationally.

    PortWatch terminals are rolled up to Eurostat port authorities (``EUROSTAT_PORT_GROUP``).
    Only quarters fully covered by PortWatch are kept. The national row uses ``locode == "FR"``.
    """
    stat_locode = pl.col("portid").replace_strict(EUROSTAT_PORT_GROUP, default=pl.col("locode"))
    with_locode = daily.join(
        ports.select("portid", locode=stat_locode).drop_nulls(), on="portid", how="inner"
    )
    national = with_locode.with_columns(locode=pl.lit("FR"))
    portwatch = (
        pl.concat([with_locode, national])
        .with_columns(quarter_start=pl.col("date").dt.truncate("1q"))
        .group_by("locode", "quarter_start")
        .agg(pl.col(IMPORT_COLS).sum(), pl.col("date").n_unique().alias("days"))
        .filter(
            pl.col("days")
            == (
                pl.col("quarter_start").dt.offset_by("1q") - pl.col("quarter_start")
            ).dt.total_days()
        )
        .unpivot(
            index=["locode", "quarter_start"],
            on=IMPORT_COLS,
            variable_name="vessel_type",
            value_name="portwatch_tonnes",
        )
        .with_columns(cargo=pl.col("vessel_type").replace_strict(VESSEL_TO_CARGO))
    )
    return (
        portwatch.join(
            eurostat.select(
                "locode", "quarter_start", "cargo", pl.col("tonnes").alias("eurostat_tonnes")
            ),
            on=["locode", "quarter_start", "cargo"],
            how="inner",
        )
        .with_columns(
            vessel_type=pl.col("vessel_type")
            .replace({"import": "total"})
            .str.strip_prefix("import_"),
            ratio=pl.col("portwatch_tonnes") / pl.col("eurostat_tonnes"),
        )
        .sort("locode", "quarter_start", "vessel_type")
    )


def kpis(
    france: pl.DataFrame, ports: pl.DataFrame, today: date, provisional_days: int = 0
) -> dict[str, Any]:
    """Headline numbers: last 7 settled days vs the previous 7 days and the same week last year.

    Args:
        france: ``france_daily`` mart.
        ports: ``ports`` mart.
        today: Run date, for ``generated_on`` and the data lag.
        provisional_days: Newest days excluded from the window because PortWatch is still
            filling them in (they come in far below normal and get revised upwards).
    """
    latest = max_date(france)
    end = latest - timedelta(days=provisional_days)
    rows = _week_change(france, "vessel_type", end).drop("prev", "ly")
    return {
        "latest_date": latest.isoformat(),
        "window_start": (end - timedelta(days=6)).isoformat(),
        "window_end": end.isoformat(),
        "provisional_days": provisional_days,
        "generated_on": today.isoformat(),
        "lag_days": (today - latest).days,
        "ports_tracked": ports.height,
        "ports_active_90d": ports.filter(pl.col("avg_import") > 0).height,
        "last7": {r.pop("vessel_type"): r for r in rows.to_dicts()},
    }


def supply_kpis(national: pl.DataFrame, end: date) -> dict[str, dict[str, Any]]:
    """Energy families' last 7 days to ``end`` vs the week before and the same week last year.

    Args:
        national: ``supply_national`` mart.
        end: Last settled day (``kpis(...)["window_end"]``).

    Returns:
        Per energy family: tonnes, wow_pct, yoy_pct, and zscore/anomaly on ``end``.
    """
    energy = national.filter(pl.col("family").is_in(sorted(ENERGY)))
    flags = energy.filter(pl.col("date") == end).select("family", "zscore", "anomaly")
    rows = _week_change(energy, "family", end).drop("prev", "ly").join(flags, on="family")
    return {r.pop("family"): r for r in rows.to_dicts()}


def _week_change(df: pl.DataFrame, by: str, end: date) -> pl.DataFrame:
    """Tonnes over the 7 days to ``end`` per ``by``, with week-on-week and year-on-year change."""

    def window_sum(end: date) -> pl.DataFrame:
        return (
            df.filter(pl.col("date").is_between(end - timedelta(days=6), end))
            .group_by(by)
            .agg(pl.col("tonnes").sum())
        )

    previous = window_sum(end - timedelta(days=7)).rename({"tonnes": "prev"})
    last_year = window_sum(end - timedelta(days=YOY_LAG_DAYS)).rename({"tonnes": "ly"})
    return (
        window_sum(end)
        .join(previous, on=by, how="left")
        .join(last_year, on=by, how="left")
        .with_columns(
            wow_pct=(pl.col("tonnes") / pl.col("prev") - 1) * 100,
            yoy_pct=(pl.col("tonnes") / pl.col("ly") - 1) * 100,
        )
        .sort(by)
    )


def _add_anomaly(df: pl.DataFrame, by: str) -> pl.DataFrame:
    """Flag days whose 7-day average is at least ``ANOMALY_Z`` std devs from its baseline.

    The baseline is the mean/std of the 7-day averages over the preceding ``BASELINE_DAYS``,
    shifted by 7 days so the current week is not in its own baseline. Needs ``avg7``.
    """
    avg7 = pl.col("avg7")
    baseline = avg7.shift(7).rolling_mean(BASELINE_DAYS, min_samples=60).over(by)
    spread = avg7.shift(7).rolling_std(BASELINE_DAYS, min_samples=60).over(by)
    return df.with_columns(
        zscore=pl.when(spread > 0).then((avg7 - baseline) / spread)
    ).with_columns(anomaly=pl.col("zscore").abs() >= ANOMALY_Z)


def _add_rolling(df: pl.DataFrame, by: str, col: str) -> pl.DataFrame:
    """Add 7/28-day rolling means and the 52-weeks-ago 7-day mean per ``by`` group (row = day)."""
    avg7 = pl.col(col).rolling_mean(7, min_samples=5)
    return df.with_columns(
        avg7=avg7.over(by),
        avg28=pl.col(col).rolling_mean(28, min_samples=20).over(by),
        avg7_ly=avg7.shift(YOY_LAG_DAYS).over(by),
    )
