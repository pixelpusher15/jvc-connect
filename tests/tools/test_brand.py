"""The brand images Home Assistant serves for the integration (scripts/brand.py draws them)."""

from __future__ import annotations

import struct
from pathlib import Path

import pytest

BRAND = Path(__file__).parents[2] / "custom_components" / "jvc_connect" / "brand"
PNG = b"\x89PNG\r\n\x1a\n"


def size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == PNG and data[12:16] == b"IHDR"
    width, height = struct.unpack(">II", data[16:24])
    # Colour type 6 is RGBA, so the background is transparent.
    assert data[25] == 6
    return width, height


@pytest.mark.parametrize("prefix", ["", "dark_"])
def test_icons_are_square(prefix: str) -> None:
    assert size(BRAND / f"{prefix}icon.png") == (256, 256)
    assert size(BRAND / f"{prefix}icon@2x.png") == (512, 512)


@pytest.mark.parametrize("prefix", ["", "dark_"])
def test_logos_are_landscape(prefix: str) -> None:
    width, height = size(BRAND / f"{prefix}logo.png")
    assert height <= 128 < width
    width2, height2 = size(BRAND / f"{prefix}logo@2x.png")
    assert height2 <= 256 < width2
