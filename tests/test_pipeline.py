import json
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest

from commodity_pulse import pipeline, portwatch
from commodity_pulse.settings import Settings
from tests.factories import daily_record

START = date(2025, 1, 1)
DAYS = 400
LATEST = START + timedelta(days=DAYS - 1)


def test_refresh_check_marts_end_to_end(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    fetched_since: list[date] = []

    def fetch_ports(*_: object) -> list[dict[str, Any]]:
        return [{"portid": "a", "portname": "A", "ISO3": "FRA", "LOCODE": None, "lat": 1, "lon": 2}]

    def fetch_daily(
        _client: httpx.Client, _url: str, _countries: tuple[str, ...], since: date
    ) -> Iterator[list[dict[str, Any]]]:
        fetched_since.append(since)
        days = [START + timedelta(days=i) for i in range(DAYS)]
        yield [daily_record("a", d, tanker=10.0) for d in days if d >= since]

    monkeypatch.setattr(portwatch, "fetch_ports", fetch_ports)
    monkeypatch.setattr(portwatch, "fetch_daily", fetch_daily)
    s = Settings(data_dir=tmp_path, countries=("FRA",), history_start=START)

    pipeline.refresh(s)
    pipeline.refresh(s)  # incremental: only the lookback window is fetched again
    pipeline.check(s, LATEST)
    pipeline.build_marts(s, LATEST)

    assert fetched_since == [START, LATEST - timedelta(days=s.lookback_days)]
    assert pipeline.load_silver(s)[1].height == DAYS
    kpis = json.loads((s.gold_dir / "kpis.json").read_text())
    assert kpis["last7"]["FRA"]["tanker"]["tonnes"] == pytest.approx(70.0)
