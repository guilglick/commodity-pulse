"""Runtime configuration, overridable through environment variables (prefix ``CP_``) or ``.env``."""

from functools import cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

DIDO_BASE = "https://data.statistiques.developpement-durable.gouv.fr/dido/api/v1"
ARCGIS_BASE = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services"


class Settings(BaseSettings):
    """Pipeline settings.

    Attributes:
        data_dir: Root folder holding ``raw/``, ``silver/`` and ``gold/``.
        country_iso3: PortWatch country filter.
        lookback_days: Days re-fetched on incremental runs (PortWatch revises recent days).
        provisional_days: Newest days left out of headline KPIs while still incomplete.
        eurostat_start: First quarter pulled from Eurostat.
        http_timeout: Per-request timeout in seconds.
    """

    model_config = SettingsConfigDict(env_prefix="CP_", env_file=".env", extra="ignore")

    data_dir: Path = Path("data")
    country_iso3: str = "FRA"
    lookback_days: int = 14
    provisional_days: int = 3
    eurostat_start: str = "2015-Q1"
    http_timeout: float = 60.0

    portwatch_daily_url: str = f"{ARCGIS_BASE}/Daily_Ports_Data/FeatureServer/0/query"
    portwatch_ports_url: str = f"{ARCGIS_BASE}/PortWatch_ports_database/FeatureServer/0/query"
    eurostat_url: str = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data/mar_go_qmc"
    dido_port_goods_url: str = f"{DIDO_BASE}/datafiles/89c4e831-27ae-4fe7-8ff7-d6c82fa4a841/csv"
    # "Conjoncture mensuelle de l'énergie", file 3.3 Pétrole: national monthly oil imports.
    dido_oil_monthly_url: str = f"{DIDO_BASE}/datafiles/e7879404-fad6-423f-b9cd-fab9c8771752/csv"

    @property
    def raw_dir(self) -> Path:
        """``raw/`` under ``data_dir``."""
        return self.data_dir / "raw"

    @property
    def silver_dir(self) -> Path:
        """``silver/`` under ``data_dir``."""
        return self.data_dir / "silver"

    @property
    def gold_dir(self) -> Path:
        """``gold/`` under ``data_dir``."""
        return self.data_dir / "gold"


@cache
def get_settings() -> Settings:
    """Return the process-wide settings (cached)."""
    return Settings()
