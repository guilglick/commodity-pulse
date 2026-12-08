"""Headline KPIs (already JSON in gold)."""

import sys

from _gold import GOLD

sys.stdout.write((GOLD / "kpis.json").read_text())
