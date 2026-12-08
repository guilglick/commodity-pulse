"""Eurostat inward tonnes by port and cargo type."""

from _gold import emit, gold

emit(gold("eurostat_port_cargo").collect())
