"""Pydantic models validating external API payloads at the boundary."""

from typing import Any

from pydantic import BaseModel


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
