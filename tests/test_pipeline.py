from pathlib import Path

import httpx
import pytest

from commodity_pulse import pipeline
from commodity_pulse.settings import Settings
from commodity_pulse.sources import dido, eurostat, portwatch

FIXTURES = Path(__file__).parent / "fixtures" / "dido"


def _down(*_: object, **__: object) -> str:
    raise httpx.ConnectError("source is down")


def _dido_csv(_: httpx.Client, url: str) -> str:
    s = Settings()
    files = {
        s.dido_port_goods_url: "maritime_port_goods_2026-08.csv",
        s.dido_oil_monthly_url: "conjoncture_petrole.csv",
    }
    return (FIXTURES / files[url]).read_text()


def test_refresh_one_source_failing_does_not_stop_the_others(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(portwatch, "fetch_ports", _down)
    monkeypatch.setattr(eurostat, "fetch_tsv", _down)
    monkeypatch.setattr(dido, "fetch_csv", _dido_csv)
    s = Settings(data_dir=tmp_path)

    with pytest.raises(pipeline.RefreshError) as info:
        pipeline.refresh(s, pipeline.Source.ALL)

    assert "portwatch, eurostat" in str(info.value)
    assert len(info.value.exceptions) == 2
    assert (s.silver_dir / "dido_port_goods.parquet").exists()
    assert (s.silver_dir / "energy_imports.parquet").exists()
