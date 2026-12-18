"""The scope port authorities (``scope.PORTS``): locode and display name."""

import json
import sys

from commodity_pulse.scope import PORTS

json.dump([{"locode": p.locode, "name": p.name} for p in PORTS], sys.stdout)
