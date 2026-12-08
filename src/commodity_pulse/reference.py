"""Hand-curated reference data that no API provides."""

# Eurostat reports by port authority, while PortWatch splits authorities into terminals.
# PortWatch portid → Eurostat UN/LOCODE of the authority that reports its traffic.
# Ports not listed use their own LOCODE when Eurostat publishes it.
EUROSTAT_PORT_GROUP: dict[str, str] = {
    # Grand Port Maritime de Marseille (Fos, Lavéra, Port-Saint-Louis, Berre)
    "port351": "FRMRS",  # Fos
    "port990": "FRMRS",  # Port-de-Bouc
    "port976": "FRMRS",  # Port-Saint-Louis-du-Rhône
    "port2136": "FRMRS",  # Berre
    # Nantes-Saint-Nazaire
    "port765": "FRNTE",  # Montoir
    "port1222": "FRNTE",  # Saint-Nazaire
    # HAROPA: Antifer is Le Havre's oil terminal; Port-Jérôme reports with Rouen
    "port2137": "FRLEH",  # Antifer
    "port958": "FRURO",  # Port-Jérôme
    # Bordeaux and La Rochelle
    "port2448": "FRBOD",  # Le Verdon
    "port620": "FRLRH",  # La Pallice
}
