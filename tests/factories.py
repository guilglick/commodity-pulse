"""Builders for API-shaped records and silver frames used across tests."""

from datetime import date, timedelta
from typing import Any

import polars as pl

from commodity_pulse.schemas import VESSEL_TYPES
from commodity_pulse.sources.portwatch import parse_daily


def daily_record(portid: str, day: date, tanker: float = 0, dry_bulk: float = 0) -> dict[str, Any]:
    """A PortWatch-shaped attribute dict (ISO string date, every metric column present)."""
    rec: dict[str, Any] = {"date": day.isoformat(), "portid": portid, "portname": portid}
    rec |= {f"{m}_{v}": 0 for m in ("import", "export", "portcalls") for v in VESSEL_TYPES}
    rec |= {"import_tanker": tanker, "import_dry_bulk": dry_bulk, "import": tanker + dry_bulk}
    rec |= {"export": 0, "portcalls": int(tanker > 0) + int(dry_bulk > 0)}
    return rec


def make_daily(tanker_by_port: dict[str, float], start: date, days: int) -> pl.DataFrame:
    """Silver daily frame where each port imports a constant tanker tonnage every day."""
    return parse_daily(
        [
            daily_record(pid, start + timedelta(days=i), tanker=t)
            for pid, t in tanker_by_port.items()
            for i in range(days)
        ]
    )
