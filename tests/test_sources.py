from datetime import date
from typing import Any

import httpx
import pytest
import respx

from commodity_pulse import http, portwatch
from commodity_pulse.portwatch import ArcGISError
from commodity_pulse.schemas import PORTWATCH_DAILY_SCHEMA
from tests.factories import daily_record

URL = "https://arcgis.test/query"


def _page(records: list[dict[str, Any]], more: bool) -> httpx.Response:
    return httpx.Response(
        200,
        json={"features": [{"attributes": r} for r in records], "exceededTransferLimit": more},
    )


@respx.mock
def test_paged_query_resumes_after_the_last_id(client: httpx.Client) -> None:
    route = respx.get(URL).mock(
        side_effect=[
            _page([{"ObjectId": 3}, {"ObjectId": 7}], more=True),
            _page([{"ObjectId": 9}], more=False),
        ]
    )
    pages = list(portwatch.paged_query(client, URL, "1=1", ["portid"]))
    assert pages == [[{"ObjectId": 3}, {"ObjectId": 7}], [{"ObjectId": 9}]]
    wheres = [call.request.url.params["where"] for call in route.calls]
    assert wheres == ["1=1 AND ObjectId > -1", "1=1 AND ObjectId > 7"]


@respx.mock
def test_arcgis_error_payload_raises(client: httpx.Client) -> None:
    respx.get(URL).respond(200, json={"error": {"code": 400, "message": "Invalid query"}})
    with pytest.raises(ArcGISError, match="Invalid query"):
        list(portwatch.paged_query(client, URL, "bad", []))


@respx.mock
def test_arcgis_error_payload_not_retried(client: httpx.Client) -> None:
    route = respx.get(URL).respond(200, json={"error": {"code": 400, "message": "Invalid query"}})
    with pytest.raises(ArcGISError):
        list(portwatch.paged_query(client, URL, "bad", []))
    assert route.call_count == 1


@respx.mock
def test_arcgis_rate_limit_in_body_is_retried(client: httpx.Client) -> None:
    # ArcGIS signals rate limiting as HTTP 200 with an error body (seen in CI, 2026-12-21).
    rate_limited = httpx.Response(
        200, json={"error": {"code": 429, "message": "Unable to perform query. Too many requests."}}
    )
    route = respx.get(URL).mock(side_effect=[rate_limited, _page([{"ObjectId": 1}], more=False)])
    assert list(portwatch.paged_query(client, URL, "1=1", [])) == [[{"ObjectId": 1}]]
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
def test_fetch_daily_filters_countries_and_date(client: httpx.Client) -> None:
    route = respx.get(URL).mock(return_value=_page([], more=False))
    list(portwatch.fetch_daily(client, URL, ("FRA", "NLD"), since=date(2026, 12, 1)))
    where = route.calls[0].request.url.params["where"]
    assert where == "ISO3 IN ('FRA','NLD') AND date >= '2026-12-01' AND ObjectId > -1"


def test_parse_ports_normalises_locode() -> None:
    port = {"portid": "p1", "portname": "Bayonne", "ISO3": "FRA", "lat": 43.5, "lon": -1.5}
    df = portwatch.parse_ports([port | {"LOCODE": "FR BAY"}, port | {"LOCODE": None}])
    assert df["locode"].to_list() == ["FRBAY", None]
    assert df["iso3"].to_list() == ["FRA", "FRA"]


def test_parse_daily_matches_schema() -> None:
    df = portwatch.parse_daily([daily_record("p1", date(2026, 1, 2), tanker=10.0)])
    assert df.schema == PORTWATCH_DAILY_SCHEMA
    assert df.row(0, named=True)["date"] == date(2026, 1, 2)
    assert portwatch.parse_daily([]).schema == PORTWATCH_DAILY_SCHEMA
