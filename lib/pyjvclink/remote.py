"""Remote control key codes (docs/PROTOCOL.md §6)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .errors import JvcUnsupportedError


@dataclass(frozen=True, slots=True)
class Key:
    """A remote key: its name, 4-hex code, and whether the NZ500 manual lists it."""

    name: str
    code: str
    in_nz500_manual: bool


_KEYS = (
    Key("standby", "7306", True),
    Key("on", "7305", True),
    Key("input", "7308", True),
    Key("setting-memory", "73D4", True),
    Key("lens-control", "7330", True),
    Key("hide", "731D", True),
    Key("info", "7374", True),
    Key("up", "7301", True),
    Key("down", "7302", True),
    Key("right", "7334", True),
    Key("left", "7336", True),
    Key("ok", "732F", True),
    Key("menu", "732E", True),
    Key("back", "7303", True),
    Key("picture-mode", "73F4", True),
    Key("color-profile", "7388", True),
    Key("gamma-settings", "73F5", True),
    Key("cmd", "738A", True),
    Key("mpc", "73F0", True),
    Key("advanced-menu", "7373", True),
    Key("hdmi1", "7370", False),
    Key("hdmi2", "7371", False),
    Key("mode-1", "73D8", False),
    Key("mode-2", "73D9", False),
    Key("mode-3", "73DA", False),
    Key("mode-4", "73E5", False),
    Key("mode-5", "73E6", False),
    Key("mode-6", "73E7", False),
    Key("mode-7", "73E8", False),
    Key("mode-8", "73E9", False),
    Key("mode-9", "73EA", False),
    Key("mode-10", "73EB", False),
    Key("lens-aperture", "7320", False),
    Key("picture-adjust", "7372", False),
    Key("anamorphic", "73C5", False),
    Key("gamma", "7375", False),
    Key("color-temp", "7376", False),
    Key("3d-format", "73D6", False),
    Key("natural", "736A", False),
    Key("cinema", "7368", False),
)

KEYS: dict[str, Key] = {key.name: key for key in _KEYS}

# Names the older integrations accepted.
_ALIASES = {"anamo": "anamorphic", "lens_ap": "lens-aperture", "hdmi_1": "hdmi1", "hdmi_2": "hdmi2"}


def key_code(name: str) -> str:
    """Return the 4-hex code for a key name, an alias, or a raw 4-hex code."""
    if re.fullmatch(r"[0-9A-Fa-f]{4}", name):
        return name.upper()
    normalized = _ALIASES.get(name, name).replace("_", "-").lower()
    key = KEYS.get(normalized)
    if key is None:
        raise JvcUnsupportedError(f"unknown remote key {name!r}")
    return key.code
