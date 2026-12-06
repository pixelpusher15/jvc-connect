from __future__ import annotations

import hashlib

import pytest

from pyjvclink import codec
from pyjvclink.errors import JvcProtocolError


def test_reference_packet_matches_the_spec() -> None:
    assert codec.reference("PMPM") == b"?\x89\x01PMPM\n"


def test_operation_packet_matches_the_spec_example() -> None:
    # MENU key: 21 89 01 52 43 37 33 32 45 0A [SPEC §4.4]
    assert codec.operation("RC", b"732E") == bytes.fromhex("21890152433733324 50A".replace(" ", ""))


def test_null_command() -> None:
    assert codec.null_command() == b"!\x89\x01\x00\x00\n"


@pytest.mark.parametrize("code", ["pm", "P", "PMPMX", "PM PM", ""])
def test_invalid_codes_are_refused(code: str) -> None:
    with pytest.raises(ValueError):
        codec.reference(code)


def test_operation_data_cannot_hold_lf() -> None:
    with pytest.raises(ValueError):
        codec.operation("PW", b"1\n")


def test_parse_ack_and_response() -> None:
    ack = codec.parse_frame(b"\x06\x89\x01PM\n")
    assert (ack.header, ack.family, ack.data) == (codec.Header.ACK, b"PM", b"")
    response = codec.parse_frame(b"@\x89\x01PM03\n")
    assert (response.header, response.family, response.data) == (codec.Header.RESPONSE, b"PM", b"03")


@pytest.mark.parametrize("raw", [b"@\x89\x01PM03", b"\x06\x89\n", b"Z\x89\x01PM\n", b"@\x88\x01PM03\n"])
def test_bad_frames_raise(raw: bytes) -> None:
    with pytest.raises(JvcProtocolError):
        codec.parse_frame(raw)


@pytest.mark.parametrize(("value", "encoded"), [(20, b"0014"), (-2, b"FFFE"), (-3, b"FFFD"), (0, b"0000")])
def test_numeric_round_trip(value: int, encoded: bytes) -> None:
    assert codec.encode_numeric(value) == encoded
    assert codec.decode_numeric(encoded) == value


def test_unsigned_numeric() -> None:
    assert codec.decode_numeric(b"FFFF", signed=False) == 0xFFFF


@pytest.mark.parametrize("value", [0x8000, -0x8001])
def test_numeric_range(value: int) -> None:
    with pytest.raises(ValueError):
        codec.encode_numeric(value)


@pytest.mark.parametrize("raw", [b"12", b"XYZW", b"12345"])
def test_bad_numeric(raw: bytes) -> None:
    with pytest.raises(JvcProtocolError):
        codec.decode_numeric(raw)


def test_auth_hash_and_prehashed() -> None:
    assert codec.auth_hash("abc12345") == hashlib.sha256(b"abc12345JVCKWPJ").hexdigest()
    assert codec.auth_hash("F" * 64) == "F" * 64


def test_auth_plain_pads_to_16() -> None:
    assert codec.auth_plain("abc12345") == b"abc12345" + b"\x00" * 8
    assert len(codec.auth_plain("a" * 16)) == 16
