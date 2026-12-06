"""Model detection from the MD reply (docs/PROTOCOL.md §5)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum


class Family(StrEnum):
    """Models that share one JVC command specification."""

    NZ700_NZ500 = "nz700_nz500"  # [CMD24], verified on an NZ500
    NZ900_NZ800 = "nz900_nz800"  # [CMD25]
    NZ9_NZ8_NZ7_NP5 = "nz9_nz8_nz7_np5"  # [CMD21], [SPEC]
    NX = "nx"  # [CMD18], with firmware-era values from pyjvcprojector
    LEGACY = "legacy"  # pyjvcprojector only
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class Model:
    """A projector model identified by its 4-character model code."""

    code: str
    name: str
    family: Family


# Model codes from [CMD25], [CMD24], [CMD21], [CMD18] (A2B*) and pyjvcprojector (B2A*, Z1, X-series).
_MODELS: dict[str, tuple[str, Family]] = {
    "D8A1": ("DLA-NZ700", Family.NZ700_NZ500),
    "D8A2": ("DLA-NZ500", Family.NZ700_NZ500),
    "B8A1": ("DLA-NZ900", Family.NZ900_NZ800),
    "B8A2": ("DLA-NZ800", Family.NZ900_NZ800),
    "B5A1": ("DLA-NZ9", Family.NZ9_NZ8_NZ7_NP5),
    "B5A2": ("DLA-NZ8", Family.NZ9_NZ8_NZ7_NP5),
    "B5A3": ("DLA-NZ7", Family.NZ9_NZ8_NZ7_NP5),
    "B5B1": ("DLA-NP5", Family.NZ9_NZ8_NZ7_NP5),
    "B2A1": ("DLA-NX9", Family.NX),
    "A2B1": ("DLA-NX9", Family.NX),
    "B2A2": ("DLA-NX7", Family.NX),
    "A2B2": ("DLA-NX7", Family.NX),
    "B2A3": ("DLA-NX5", Family.NX),
    "A2B3": ("DLA-NX5", Family.NX),
    "A0A0": ("DLA-Z1", Family.LEGACY),
}

_REPLY = re.compile(r"ILAFPJ\W+(\w{4})\s*")


def parse_model_reply(data: bytes) -> str:
    """Return the model code from an MD reply such as b"ILAFPJ -- D8A2"."""
    text = data.decode("ascii", errors="replace").strip()
    match = _REPLY.fullmatch(text)
    return match.group(1) if match else text


def model_from_code(code: str) -> Model:
    """Identify a model code.

    An unknown code takes the family of a known code sharing its first three
    characters, as pyjvcprojector does. Anything else is UNKNOWN.
    """
    if code in _MODELS:
        name, family = _MODELS[code]
        return Model(code, name, family)
    for known, (_, family) in _MODELS.items():
        if known[:3] == code[:3]:
            return Model(code, f"JVC {code}", family)
    if code.startswith("XH"):
        return Model(code, f"JVC {code}", Family.LEGACY)
    return Model(code, f"JVC {code}", Family.UNKNOWN)
