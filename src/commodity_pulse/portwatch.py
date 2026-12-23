"""IMF PortWatch (ArcGIS FeatureServer) source: port reference and daily port activity."""

import logging
from collections.abc import Iterable, Iterator
from datetime import date
from itertools import chain
from typing import Any

import httpx
import polars as pl
import stamina
from pydantic import BaseModel

from commodity_pulse import http
from commodity_pulse.schemas import PORTS_SCHEMA, PORTWATCH_DAILY_SCHEMA

log = logging.getLogger(__name__)


class ArcGISError(RuntimeError):
    """ArcGIS returned HTTP 200 with an ``error`` object in the body."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__(f"ArcGIS error {code}: {message}")
        self.code = code


class _ErrorBody(BaseModel):
    code: int
    message: str


class _Feature(BaseModel):
    # Attribute values are heterogeneous (str/int/float/None); their schema is enforced by polars.
    attributes: dict[str, Any]


class ArcGISQueryResponse(BaseModel):
    """One page of an ArcGIS FeatureServer ``query`` response."""

    features: list[_Feature] = []
    exceededTransferLimit: bool = False
    error: _ErrorBody | None = None

    def records(self) -> list[dict[str, Any]]:
        """Return attribute dicts, raising :class:`ArcGISError` on an error payload."""
        if self.error is not None:
            raise ArcGISError(self.error.code, self.error.message)
        return [f.attributes for f in self.features]


PAGE_SIZE = 32_000  # the service's standardMaxRecordCount, allowed with resultType=standard


def _is_transient_arcgis(exc: BaseException) -> bool:
    return isinstance(exc, ArcGISError) and exc.code in http.RETRYABLE_STATUS


# ArcGIS reports rate limiting (429) and overload as HTTP 200 with an error body, which
# `http.get` cannot see. The quota is shared by all users (10k request units per minute) and the
# server asks to retry after 60 s, hence backoff of ~15, 30, 60, 60 s. stamina's default total
# budget (45 s) would cut that short, so it is raised.
@stamina.retry(on=_is_transient_arcgis, attempts=5, timeout=300.0, wait_initial=15.0, wait_max=60.0)
def _fetch_page(
    client: httpx.Client, url: str, params: dict[str, str | int]
) -> ArcGISQueryResponse:
    page = ArcGISQueryResponse.model_validate_json(http.get(client, url, params).content)
    page.records()  # raises on an error body, so the retry sees it
    return page


def paged_query(
    client: httpx.Client, url: str, where: str, out_fields: Iterable[str]
) -> Iterator[list[dict[str, Any]]]:
    """Yield pages of records matching ``where``, in ``ObjectId`` order.

    Each page starts after the last ``ObjectId`` seen. Unlike an offset, that stays cheap deep
    into a large table, and rows added meanwhile cannot shift the pages.
    """
    last_id = -1
    while True:
        params: dict[str, str | int] = {
            "where": f"{where} AND ObjectId > {last_id}",
            "outFields": ",".join(["ObjectId", *out_fields]),
            "returnGeometry": "false",
            "orderByFields": "ObjectId",
            "resultType": "standard",
            "resultRecordCount": PAGE_SIZE,
            "f": "json",
        }
        page = _fetch_page(client, url, params)
        records = page.records()
        log.info("PortWatch: page after ObjectId %d, %d rows", last_id, len(records))
        if records:
            yield records
            last_id = records[-1]["ObjectId"]
        if not records or not page.exceededTransferLimit:
            return


def _in_countries(countries: Iterable[str]) -> str:
    return "ISO3 IN ({})".format(",".join(f"'{c}'" for c in countries))


def fetch_ports(client: httpx.Client, url: str, countries: Iterable[str]) -> list[dict[str, Any]]:
    """Fetch the PortWatch port reference for ``countries`` (ISO3 codes)."""
    fields = ("portid", "portname", "ISO3", "LOCODE", "lat", "lon")
    return list(chain.from_iterable(paged_query(client, url, _in_countries(countries), fields)))


def fetch_daily(
    client: httpx.Client, url: str, countries: Iterable[str], since: date
) -> Iterator[list[dict[str, Any]]]:
    """Yield pages of daily port activity for ``countries``, from ``since`` onwards."""
    where = f"{_in_countries(countries)} AND date >= '{since.isoformat()}'"
    return paged_query(client, url, where, PORTWATCH_DAILY_SCHEMA.names())


def parse_ports(records: list[dict[str, Any]]) -> pl.DataFrame:
    """Normalise port records; LOCODE ``"FR BAY"`` becomes ``"FRBAY"``."""
    return (
        pl.DataFrame(records, infer_schema_length=None)
        .rename({"LOCODE": "locode", "ISO3": "iso3"})
        .with_columns(pl.col("locode").cast(pl.String).str.replace_all(" ", ""))
        .select(PORTS_SCHEMA.names())
        .cast(PORTS_SCHEMA)
    )


def parse_daily(records: list[dict[str, Any]]) -> pl.DataFrame:
    """Cast daily records to the silver schema, dropping descriptive columns kept in ``ports``."""
    if not records:
        return PORTWATCH_DAILY_SCHEMA.to_frame()
    return (
        pl.DataFrame(records, infer_schema_length=None)
        .with_columns(pl.col("date").str.to_date("%Y-%m-%d"))
        .select(PORTWATCH_DAILY_SCHEMA.names())
        .cast(PORTWATCH_DAILY_SCHEMA)
    )
