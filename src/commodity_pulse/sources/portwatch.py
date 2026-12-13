"""IMF PortWatch (ArcGIS FeatureServer) source: port reference and daily port activity."""

import logging
from collections.abc import Iterator
from datetime import date
from typing import Any

import httpx
import polars as pl
from pydantic import BaseModel

from commodity_pulse import http
from commodity_pulse.schemas import PORTS_SCHEMA, PORTWATCH_DAILY_SCHEMA

log = logging.getLogger(__name__)


class ArcGISError(RuntimeError):
    """ArcGIS returned HTTP 200 with an ``error`` object in the body."""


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
            raise ArcGISError(f"ArcGIS error {self.error.code}: {self.error.message}")
        return [f.attributes for f in self.features]


PAGE_SIZE = 1000  # the service's maxRecordCount


def paged_query(
    client: httpx.Client, url: str, where: str, out_fields: str = "*"
) -> Iterator[dict[str, Any]]:
    """Yield every record matching ``where``, following ArcGIS offset pagination.

    Ordering by ``ObjectId`` keeps pages stable while we walk the offsets.
    """
    offset = 0
    while True:
        params: dict[str, str | int] = {
            "where": where,
            "outFields": out_fields,
            "returnGeometry": "false",
            "orderByFields": "ObjectId",
            "resultOffset": offset,
            "resultRecordCount": PAGE_SIZE,
            "f": "json",
        }
        page = ArcGISQueryResponse.model_validate_json(http.get(client, url, params).content)
        records = page.records()
        yield from records
        log.debug("PortWatch page offset=%d rows=%d", offset, len(records))
        if not records or not page.exceededTransferLimit:
            return
        offset += len(records)


def fetch_ports(client: httpx.Client, url: str, iso3: str) -> list[dict[str, Any]]:
    """Fetch the PortWatch port reference for one country."""
    return list(paged_query(client, url, f"ISO3='{iso3}'", "portid,portname,LOCODE,lat,lon"))


def fetch_daily(
    client: httpx.Client, url: str, iso3: str, since: date | None
) -> list[dict[str, Any]]:
    """Fetch daily port activity for one country, optionally only from ``since`` onwards."""
    where = f"ISO3='{iso3}'" + (f" AND date >= '{since.isoformat()}'" if since else "")
    return list(paged_query(client, url, where))


def parse_ports(records: list[dict[str, Any]]) -> pl.DataFrame:
    """Normalise port records; LOCODE ``"FR BAY"`` becomes ``"FRBAY"``."""
    return (
        pl.DataFrame(records, infer_schema_length=None)
        .rename({"LOCODE": "locode"})
        .with_columns(pl.col("locode").str.replace_all(" ", ""))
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
