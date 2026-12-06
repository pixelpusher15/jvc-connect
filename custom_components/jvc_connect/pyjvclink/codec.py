"""Packet encoding and decoding (docs/PROTOCOL.md §2)."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from enum import IntEnum

from .errors import JvcProtocolError

UNIT_ID = b"\x89\x01"
END = b"\n"
NULL_CODE = b"\x00\x00"
AUTH_SALT = "JVCKWPJ"

_CODE = re.compile(rb"[A-Z0-9]{2}(?:[A-Z0-9]{2})?")


class Header(IntEnum):
    """First byte of a packet."""

    OPERATION = 0x21
    REFERENCE = 0x3F
    RESPONSE = 0x40
    ACK = 0x06


@dataclass(frozen=True, slots=True)
class Frame:
    """A packet from the projector: header, 2-byte command family and data."""

    header: Header
    family: bytes
    data: bytes


def _check_code(code: str) -> bytes:
    raw = code.encode("ascii")
    if not _CODE.fullmatch(raw):
        raise ValueError(f"invalid command code {code!r}")
    return raw


def operation(code: str, data: bytes = b"") -> bytes:
    """Build an operation packet, such as PW with data b"1"."""
    if END in data:
        raise ValueError("operation data can't contain LF")
    return bytes([Header.OPERATION]) + UNIT_ID + _check_code(code) + data + END


def reference(code: str) -> bytes:
    """Build a reference packet, such as PMPM."""
    return bytes([Header.REFERENCE]) + UNIT_ID + _check_code(code) + END


def null_command() -> bytes:
    """Build the NULL connection check, which works in standby."""
    return bytes([Header.OPERATION]) + UNIT_ID + NULL_CODE + END


def family_of(code: str) -> bytes:
    """Return the 2 bytes the projector echoes in an ACK or response."""
    return code.encode("ascii")[:2]


def parse_frame(raw: bytes) -> Frame:
    """Parse one LF-terminated packet from the projector."""
    if len(raw) < 6 or not raw.endswith(END):
        raise JvcProtocolError(f"short or unterminated frame: {raw!r}")
    try:
        header = Header(raw[0])
    except ValueError as err:
        raise JvcProtocolError(f"unknown header in {raw!r}") from err
    if raw[1:3] != UNIT_ID:
        raise JvcProtocolError(f"unexpected unit ID in {raw!r}")
    return Frame(header, raw[3:5], raw[5:-1])


def encode_numeric(value: int) -> bytes:
    """Encode a signed 16-bit value as 4 hex characters (-2 is FFFE)."""
    if not -0x8000 <= value <= 0x7FFF:
        raise ValueError(f"{value} is outside the signed 16-bit range")
    return f"{value & 0xFFFF:04X}".encode("ascii")


def decode_numeric(data: bytes, *, signed: bool = True) -> int:
    """Decode 4 hex characters, signed by default (FFFD is -3)."""
    if len(data) != 4:
        raise JvcProtocolError(f"expected 4 hex characters, got {data!r}")
    try:
        value = int(data.decode("ascii"), 16)
    except (UnicodeDecodeError, ValueError) as err:
        raise JvcProtocolError(f"not a hex number: {data!r}") from err
    if signed and value >= 0x8000:
        value -= 0x10000
    return value


def auth_hash(password: str) -> str:
    """Return the SHA-256 network password value used by 2024 models.

    A 64-character hex string is treated as already hashed.
    """
    if re.fullmatch(r"[0-9a-fA-F]{64}", password):
        return password
    return hashlib.sha256((password + AUTH_SALT).encode()).hexdigest()


def auth_plain(password: str) -> bytes:
    """Return the plain password, NUL-padded to 16 bytes, used by 2021 models."""
    raw = password.encode("ascii")
    return raw + b"\x00" * max(0, 16 - len(raw))
