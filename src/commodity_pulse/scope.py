"""What the supply monitor covers: transport modes, ports and goods families.

Shared by the sources, the port profiles and the daily estimate, so every table names modes,
ports and families the same way. Source-specific codes (DiDo columns, HS codes) are mapped onto
these in each source module.
"""

from dataclasses import dataclass
from enum import StrEnum


class Mode(StrEnum):
    """How goods reach France. Every supply table has a ``mode`` column.

    Only sea is collected so far; rail and road are planned (see docs/JOURNAL.md).
    """

    SEA = "sea"


class Family(StrEnum):
    """Goods families of the supply tables.

    The ``other_*`` families are residuals: they hold the rest of a cargo type, so a vessel
    type's tonnage can be split without losing any of it.
    """

    CRUDE_OIL = "crude_oil"
    REFINED_PRODUCTS = "refined_products"
    LNG = "lng"
    OTHER_LIQUID_BULK = "other_liquid_bulk"  # mostly chemicals
    COAL = "coal"
    OTHER_DRY_BULK = "other_dry_bulk"  # ores, cereals, animal feed, fertilisers, other


ENERGY = frozenset({Family.CRUDE_OIL, Family.REFINED_PRODUCTS, Family.LNG, Family.COAL})

# Families each PortWatch vessel type can carry. LNG carriers count as tankers in PortWatch.
# Container, general cargo and ro-ro ships carry almost no energy, so they are out of scope.
VESSEL_FAMILIES: dict[str, tuple[Family, ...]] = {
    "tanker": (
        Family.CRUDE_OIL,
        Family.REFINED_PRODUCTS,
        Family.LNG,
        Family.OTHER_LIQUID_BULK,
    ),
    "dry_bulk": (Family.COAL, Family.OTHER_DRY_BULK),
}


@dataclass(frozen=True, slots=True)
class Port:
    """A port authority, with the PortWatch terminals that belong to it.

    Attributes:
        locode: UN/LOCODE used by SDES DiDo (``FR001`` is HAROPA: Le Havre + Rouen).
        name: Display name.
        portwatch_ids: PortWatch ``portid`` of every terminal the authority reports for.
    """

    locode: str
    name: str
    portwatch_ids: frozenset[str]


# The 7 ports receiving ~90% of metropolitan inbound tonnage (DiDo, 2025).
PORTS: tuple[Port, ...] = (
    Port(
        "FRMRS",
        "Marseille-Fos",
        # Marseille, Fos, Port-de-Bouc, Port-Saint-Louis-du-Rhône, Berre
        frozenset({"port712", "port351", "port990", "port976", "port2136"}),
    ),
    # Le Havre, Antifer (oil terminal), Rouen, Port-Jérôme
    Port("FR001", "HAROPA", frozenset({"port985", "port2137", "port986", "port958"})),
    Port("FRDKK", "Dunkerque", frozenset({"port310"})),
    # Nantes, Montoir (LNG terminal), Saint-Nazaire
    Port("FRNTE", "Nantes-Saint-Nazaire", frozenset({"port791", "port765", "port1222"})),
    Port("FRCQF", "Calais", frozenset({"port206"})),
    Port("FRLRH", "La Rochelle", frozenset({"port620"})),  # La Pallice
    Port("FRBOD", "Bordeaux", frozenset({"port158", "port2448"})),  # Bordeaux, Le Verdon
)
