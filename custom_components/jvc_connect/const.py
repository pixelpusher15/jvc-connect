"""Constants for JVC Connect."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

from .pyjvclink import Timeouts, Timing

DOMAIN: Final = "jvc_connect"
MANUFACTURER: Final = "JVC"
DEFAULT_PORT: Final = 20554

# Poll every 5 s outside standby so the 12 s of cooling isn't missed, and every 10 s in standby.
INTERVAL_ACTIVE: Final = timedelta(seconds=5)
INTERVAL_STANDBY: Final = timedelta(seconds=10)
# While a dashboard shows settings, the wait after a poll shrinks by the time spent reading them, down to this.
INTERVAL_SHORTEST: Final = timedelta(seconds=1)

POWER_STATES: Final = ["standby", "warming", "on", "cooling", "error"]
ON_STATES: Final = ("on", "warming")

# Library settings. Tests replace these with faster ones.
TIMING: Timing | None = None
TIMEOUTS: Timeouts | None = None
