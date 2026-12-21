from datetime import date
from pathlib import Path
from typing import Any

import httpx
import polars as pl
import pytest
import respx

from commodity_pulse import http
from commodity_pulse.schemas import ENERGY_IMPORTS_SCHEMA, PORTWATCH_DAILY_SCHEMA
from commodity_pulse.sources import dido, eurostat, portwatch
from commodity_pulse.sources.portwatch import ArcGISError
from tests.factories import daily_record

FIXTURES = Path(__file__).parent / "fixtures"

URL = "https://arcgis.test/query"


def _page(records: list[dict[str, Any]], more: bool) -> httpx.Response:
    return httpx.Response(
        200,
        json={"features": [{"attributes": r} for r in records], "exceededTransferLimit": more},
    )


@respx.mock
def test_paged_query_follows_offsets(client: httpx.Client) -> None:
    route = respx.get(URL).mock(
        side_effect=[_page([{"i": 0}, {"i": 1}], more=True), _page([{"i": 2}], more=False)]
    )
    assert [r["i"] for r in portwatch.paged_query(client, URL, "1=1")] == [0, 1, 2]
    offsets = [call.request.url.params["resultOffset"] for call in route.calls]
    assert offsets == ["0", "2"]


@respx.mock
def test_arcgis_error_payload_raises(client: httpx.Client) -> None:
    respx.get(URL).respond(200, json={"error": {"code": 400, "message": "Invalid query"}})
    with pytest.raises(ArcGISError, match="Invalid query"):
        list(portwatch.paged_query(client, URL, "bad"))


@respx.mock
def test_arcgis_error_payload_not_retried(client: httpx.Client) -> None:
    route = respx.get(URL).respond(200, json={"error": {"code": 400, "message": "Invalid query"}})
    with pytest.raises(ArcGISError):
        list(portwatch.paged_query(client, URL, "bad"))
    assert route.call_count == 1


@respx.mock
def test_arcgis_rate_limit_in_body_is_retried(client: httpx.Client) -> None:
    # ArcGIS signals rate limiting as HTTP 200 with an error body (seen in CI, 2026-12-21).
    rate_limited = httpx.Response(
        200, json={"error": {"code": 429, "message": "Unable to perform query. Too many requests."}}
    )
    route = respx.get(URL).mock(side_effect=[rate_limited, _page([{"i": 0}], more=False)])
    assert [r["i"] for r in portwatch.paged_query(client, URL, "1=1")] == [0]
    assert route.call_count == 2


@respx.mock
def test_http_retries_transient_errors(client: httpx.Client) -> None:
    route = respx.get(URL).mock(side_effect=[httpx.Response(503), httpx.Response(200, text="ok")])
    assert http.get(client, URL).text == "ok"
    assert route.call_count == 2


@respx.mock
def test_http_does_not_retry_client_errors(client: httpx.Client) -> None:
    route = respx.get(URL).respond(404)
    with pytest.raises(httpx.HTTPStatusError):
        http.get(client, URL)
    assert route.call_count == 1


@respx.mock
def test_fetch_daily_incremental_filter(client: httpx.Client) -> None:
    route = respx.get(URL).mock(return_value=_page([], more=False))
    portwatch.fetch_daily(client, URL, "FRA", since=date(2026, 12, 1))
    assert route.calls[0].request.url.params["where"] == "ISO3='FRA' AND date >= '2026-12-01'"


def test_parse_ports_normalises_locode() -> None:
    df = portwatch.parse_ports(
        [
            {"portid": "p1", "portname": "Bayonne", "LOCODE": "FR BAY", "lat": 43.5, "lon": -1.5},
            {"portid": "p2", "portname": "Antifer", "LOCODE": None, "lat": 49.6, "lon": 0.1},
        ]
    )
    assert df["locode"].to_list() == ["FRBAY", None]


def test_parse_daily_matches_schema() -> None:
    df = portwatch.parse_daily([daily_record("p1", date(2026, 1, 2), tanker=10.0)])
    assert df.schema == PORTWATCH_DAILY_SCHEMA
    assert df.row(0, named=True)["date"] == date(2026, 1, 2)
    assert portwatch.parse_daily([]).schema == PORTWATCH_DAILY_SCHEMA


EUROSTAT_TSV = (
    "freq,unit,cargo,direct,rep_mar\\TIME_PERIOD\t2025-Q3 \t2025-Q4 \n"
    "Q,THS_T,LBK,IN,FR\t100 \t120 p\n"
    "Q,THS_T,LBK,IN,FR_1\t60 \t70 \n"
    "Q,THS_T,LBK,IN,FR_1FRDKK\t5.5 \t: \n"
    "Q,THS_T,LBK,IN,BE_ANR\t999 \t999 \n"
)


def test_eurostat_parse_tsv() -> None:
    df = eurostat.parse_tsv(EUROSTAT_TSV)
    rows = {(r["locode"], r["period"]): r for r in df.to_dicts()}
    # coastline aggregate FR_1, missing ':' and other countries are dropped
    assert set(rows) == {("FR", "2025-Q3"), ("FR", "2025-Q4"), ("FRDKK", "2025-Q3")}
    assert rows["FRDKK", "2025-Q3"]["tonnes"] == pytest.approx(5_500)
    assert rows["FR", "2025-Q4"]["flag"] == "p"
    assert rows["FR", "2025-Q4"]["quarter_start"] == date(2025, 10, 1)
    assert df["direction"].unique().to_list() == ["IN"]
    assert df["tonnes"].dtype == pl.Float64


def test_dido_parse_oil_imports() -> None:
    text = (FIXTURES / "dido" / "conjoncture_petrole.csv").read_text()
    imports = dido.parse_oil_imports(text)
    assert imports.schema == ENERGY_IMPORTS_SCHEMA
    # 2026-10 is listed but not yet published: dropped, not read as zero
    assert imports["month"].max() == date(2026, 9, 1)
    assert imports.group_by("family").len().sort("family").rows() == [
        ("crude_oil", 24),
        ("refined_products", 24),
    ]
    sept = imports.filter(pl.col("month") == date(2026, 9, 1))
    assert dict(sept.select("family", "tonnes").iter_rows()) == {
        "crude_oil": pytest.approx(4_019_134.0),  # 4019.134 kt
        "refined_products": pytest.approx(2_576_704.0),
    }
