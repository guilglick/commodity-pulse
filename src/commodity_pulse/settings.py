"""Runtime configuration, overridable through environment variables (prefix ``CP_``) or ``.env``."""

from datetime import date
from functools import cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ARCGIS_BASE = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services"


class Settings(BaseSettings):
    """Pipeline settings.

    Attributes:
        data_dir: Root folder holding ``raw/``, ``silver/`` and ``gold/``.
        countries: ISO3 codes to follow (the 22 EU countries with a coast).
        history_start: First day downloaded by a full refresh.
        lookback_days: Days re-fetched on incremental runs (PortWatch revises recent days).
        provisional_days: Newest days left out of headline KPIs, as PortWatch may revise them.
        http_timeout: Per-request timeout in seconds.
    """

    model_config = SettingsConfigDict(env_prefix="CP_", env_file=".env", extra="ignore")

    data_dir: Path = Path("data")
    countries: tuple[str, ...] = (
        *("BEL", "BGR", "CYP", "DEU", "DNK", "ESP", "EST", "FIN", "FRA", "GRC", "HRV"),
        *("IRL", "ITA", "LTU", "LVA", "MLT", "NLD", "POL", "PRT", "ROU", "SVN", "SWE"),
    )
    history_start: date = date(2023, 1, 1)
    lookback_days: int = 14
    provisional_days: int = 3
    http_timeout: float = 60.0

    portwatch_daily_url: str = f"{ARCGIS_BASE}/Daily_Ports_Data/FeatureServer/0/query"
    portwatch_ports_url: str = f"{ARCGIS_BASE}/PortWatch_ports_database/FeatureServer/0/query"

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
