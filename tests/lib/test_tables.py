"""Checks on the command table, model detection and remote keys."""

from __future__ import annotations

import pytest
from fake_projector import load_fixture

from pyjvclink import COMMANDS, Family, Kind, key_code, lookup, model_from_code
from pyjvclink.commands import BY_CODE
from pyjvclink.errors import JvcProtocolError, JvcUnsupportedError
from pyjvclink.models import parse_model_reply


def test_codes_and_keys_are_unique() -> None:
    # PMST is Smoothing on the NZ700/NZ500 and Smoother on the NZ900/NZ800 [CMD24; CMD25].
    shared = [command.code for command in COMMANDS.values() if command.code == "PMST"]
    assert len(shared) == 2
    assert len(COMMANDS) == len(BY_CODE) + 1


def test_every_map_command_has_options() -> None:
    for command in COMMANDS.values():
        assert (command.kind is Kind.MAP) == bool(command.options), command.key
        codes = [option.code for option in command.options]
        keys = [option.key for option in command.options]
        assert len(codes) == len(set(codes)), command.key
        assert len(keys) == len(set(keys)), command.key


@pytest.mark.parametrize("fixture", ["standby", "sdr", "hdr10"])
def test_every_recorded_value_decodes(fixture: str) -> None:
    """Each value the NZ500 sent must be in the table for that command."""
    checked = 0
    for code, value in load_fixture(fixture).items():
        command = BY_CODE.get(code)
        if command is None or value is None:
            continue
        command.decode(value.encode("latin-1"))
        checked += 1
    assert checked >= (3 if fixture == "standby" else 100)


@pytest.mark.parametrize(
    ("code", "raw", "expected"),
    [
        ("PMPM", b"0B", "frame_adapt_hdr"),
        ("PMPM", b"03", "natural"),
        ("IFIS", b"19", "3840x2160p24"),
        ("IFFV", b"095E", 23.98),
        ("IFLT", b"01E5", 485),
        ("PMGR", b"FFED", -19),
        ("IFHR", b"2", "smpte_st_2084"),
        ("PMU1", b"Max Con.  ", "Max Con."),
        ("IFSV", b"0102PJ", "0102PJ"),
        ("PMCV", b"00DB", 219),
    ],
)
def test_decode_examples(code: str, raw: bytes, expected: object) -> None:
    assert BY_CODE[code].decode(raw) == expected


def test_unknown_map_value_raises() -> None:
    with pytest.raises(JvcProtocolError):
        lookup("PMPM").decode(b"7F")


def test_encode_checks_values_and_models() -> None:
    profile = lookup("color_profile")
    assert profile.encode("bt709", "D8A2") == b"03"
    assert profile.encode("anime", "D8A1") == b"06"
    with pytest.raises(JvcUnsupportedError):
        profile.encode("anime", "D8A2")  # NZ700 only
    assert "anime" not in profile.option_keys("D8A2")
    with pytest.raises(JvcUnsupportedError):
        lookup("hdr_processing").encode("hdr10_plus", "D8A2")  # read-only value
    with pytest.raises(JvcUnsupportedError):
        lookup("contrast").encode(51, "D8A2")
    assert lookup("contrast").encode(-3, "D8A2") == b"FFFD"
    with pytest.raises(JvcUnsupportedError):
        lookup("contrast").encode(True, "D8A2")
    with pytest.raises(JvcUnsupportedError):
        lookup("source").encode("480p", "D8A2")  # read-only command


def test_source_table_follows_the_family() -> None:
    source = lookup("source")
    # The NZ700/NZ500 lists 32 sources: no interlaced, 3D, 120 Hz or 8K [CMD24 Table 3-60].
    assert len(source.readable_keys("D8A2")) == 32
    for raw in (b"06", b"0E", b"23", b"38"):
        with pytest.raises(JvcProtocolError):
            source.decode(raw, "D8A2")
    assert source.decode(b"3D", "D8A2") == "wqhd60"
    # The NZ900 and NZ9 documents list 59 [CMD25 Table 4-77; CMD21 Table 4-68], the NX 47 [CMD18 Table 4-53].
    assert source.decode(b"38", "B8A1") == "8k_60"
    assert source.decode(b"06", "B5A1") == "1080i50"
    assert len(source.readable_keys("B5B1")) == 59
    assert len(source.readable_keys("A2B1")) == 47


def test_nz9_family_follows_ver_1_5() -> None:
    """What the Ver. 1.5 document for the NZ9 family [SPEC] adds to [CMD21]."""
    picture = lookup("picture_mode")
    assert picture.decode(b"17", "B5A1") == "filmmaker"
    assert picture.decode(b"19", "B5B1") == "frame_adapt_hdr3"
    assert lookup("hdr10_picture_mode").decode(b"D", "B5A2") == "frame_adapt_hdr3"
    assert lookup("dynamic_control").encode("mode3", "B5A1") == b"3"
    graphic = lookup("graphic_mode")
    assert graphic.encode("high_res2", "B5A1") == b"2"
    assert graphic.decode(b"F", "B5A1") == "off"
    with pytest.raises(JvcUnsupportedError):
        graphic.encode("off", "B5A1")  # reference only [SPEC Table 4-34]
    assert lookup("hdr_level").decode(b"6", "B5A1") == "auto_wide"
    assert lookup("theater_optimizer_level").decode(b"6", "B5A1") == "auto_wide"
    assert lookup("filmmaker_mode_auto").supports(Family.NZ9_NZ8_NZ7_NP5, "B5B1")
    # LD Current Value: NZ9/NZ8/NZ7 only, with the LD power presets' span [SPEC Tables 4-18, 4-31].
    current = lookup("ld_current")
    assert current.supports(Family.NZ9_NZ8_NZ7_NP5, "B5A3")
    assert not current.supports(Family.NZ9_NZ8_NZ7_NP5, "B5B1")
    assert current.range_for("B5A1") == (109, 219)


def test_lookup_by_key_or_code() -> None:
    assert lookup("picture_mode") is lookup("PMPM")
    assert lookup("PMLL").key == "low_latency"
    assert not lookup("PMLL").supports(Family.NZ700_NZ500)  # not on the NZ500 [CAP]
    with pytest.raises(JvcUnsupportedError):
        lookup("XXXX")


@pytest.mark.parametrize(
    ("key", "model", "raw", "expected"),
    [
        ("picture_mode", "B8A2", b"0C", "user1"),  # NZ800: User1 [CMD25]
        ("picture_mode", "D8A2", b"0C", "sdr1"),  # NZ500: SDR1 [CMD24]
        ("clear_motion_drive", "B5A1", b"4", "high"),  # NZ9: 4 is High [CMD21]
        ("clear_motion_drive", "D8A2", b"6", "high"),  # NZ500: 6 is High [CMD24]
        ("picture_mode", "A2B1", b"06", "thx"),  # NX9 [CMD18]
        ("smoother", "B8A1", b"0001", "off"),  # NZ900 [CMD25]
        ("trigger", "B8A1", b"C", "memory_10"),  # NZ900: Inst. 10 [CMD25 Table 4-72 p.42]
        ("trigger", "B5A1", b"C", "memory_10"),  # NZ9: Inst. 10 [CMD21 Table 4-63]
        ("trigger", "A2B1", b"2", "anamorphic"),  # NX9 [CMD18 Table 4-48]
        ("allm", "B8A2", b"1", "on"),  # NZ800 [CMD25 Table 4-54]
    ],
)
def test_values_follow_the_family(key: str, model: str, raw: bytes, expected: object) -> None:
    assert lookup(key).decode(raw, model) == expected


def test_support_follows_the_model() -> None:
    film = lookup("picture_mode")
    assert "film" in film.option_keys("A2B1")  # NX9
    assert "film" not in film.option_keys("A2B3")  # NX5 [CMD18]
    assert "thx" not in film.option_keys("A2B2")
    assert lookup("eshift").supports(Family.NX, "A2B1")
    assert not lookup("eshift").supports(Family.NX, "A2B3")  # NX9 only [CMD18]
    assert lookup("mask_top").supports(Family.NX, "A2B1")  # Mask On hides the edges [MAN-NX p.66]
    # NX9s that report B2A1 [LIB] keep the NX9-only values.
    assert "film" in film.option_keys("B2A1")
    assert lookup("eshift").supports(Family.NX, "B2A1")
    assert not lookup("eshift").supports(Family.NX, "B2A3")
    # The NP5's manual gives no aperture range [MAN-NZ9 p.66], but JVC's NP5 page does [WEB-NP5].
    assert lookup("lens_aperture").supports(Family.NZ9_NZ8_NZ7_NP5, "B5B1")
    assert lookup("lens_aperture").range_for("B5B1") == (-15, 0)
    assert lookup("lens_aperture").range_for("A2B1") == (-15, 0)  # same as the others [OWNER]
    # Screen modes per family, from JVC's screen table [SCR]: 211 is the last everywhere but the
    # NZ9 family (203) and the NX (172); none has 119.
    screen = lookup("screen_adjust_data")
    assert screen.option_keys("B8A1") == screen.option_keys("D8A2")
    for code, last in (("B5A1", 203), ("A2B1", 172)):
        modes = {int(key.removeprefix("mode_")) for key in screen.option_keys(code)}
        assert modes == set(range(last + 1)) - {119}, code
    # Russian is in [CMD21] and [CMD18] but not [CMD24].
    language = lookup("language")
    assert "ru" not in language.option_keys("D8A2")
    assert "ru" in language.option_keys("B5A1")
    assert "ru" in language.option_keys("A2B1")
    # Power 3 is warming on every family [CMD24; CAP; LIB], whatever the older documents call it.
    for code in ("D8A2", "B8A1", "B5A1", "A2B1"):
        assert lookup("power").decode(b"3", code) == "warming"
    assert lookup("mask_top").supports(Family.NZ900_NZ800, "B8A1")
    assert not lookup("smoothing").supports(Family.NZ900_NZ800, "B8A1")
    assert lookup("noise_reduction").range_for("A2B1") is not None
    # The trigger output is in [CMD25], [CMD21] and [CMD18] but not [CMD24]; ALLM only in [CMD25].
    trigger = lookup("trigger")
    assert not trigger.supports(Family.NZ700_NZ500, "D8A2")
    assert "memory_10" in trigger.option_keys("B8A1")  # Inst. 10 on p.42 [CMD25 Table 4-72]
    assert "memory_10" in trigger.option_keys("B5B1")
    assert lookup("allm").supports(Family.NZ900_NZ800, "B8A1")
    assert not any(lookup("allm").supports(model_from_code(code).family, code) for code in ("D8A2", "B5A1", "A2B1"))


@pytest.mark.parametrize(
    ("reply", "code", "family"),
    [
        (b"ILAFPJ -- D8A2", "D8A2", Family.NZ700_NZ500),
        (b"ILAFPJ -- B8A1", "B8A1", Family.NZ900_NZ800),
        (b"ILAFPJ -- B5B1", "B5B1", Family.NZ9_NZ8_NZ7_NP5),
        (b"ILAFPJ -- D8A9", "D8A9", Family.NZ700_NZ500),
        (b"ILAFPJ -- XHP1", "XHP1", Family.LEGACY),
        (b"ILAFPJ -- ZZZZ", "ZZZZ", Family.UNKNOWN),
    ],
)
def test_model_detection(reply: bytes, code: str, family: Family) -> None:
    model = model_from_code(parse_model_reply(reply))
    assert (model.code, model.family) == (code, family)


def test_nz500_name() -> None:
    assert model_from_code("D8A2").name == "DLA-NZ500"


@pytest.mark.parametrize(
    ("name", "code"),
    [("menu", "732E"), ("mode-1", "73D8"), ("mode_1", "73D8"), ("anamo", "73C5"), ("hdmi_1", "7370"), ("73ab", "73AB")],
)
def test_remote_keys(name: str, code: str) -> None:
    assert key_code(name) == code


def test_unknown_remote_key() -> None:
    with pytest.raises(JvcUnsupportedError):
        key_code("launch")
