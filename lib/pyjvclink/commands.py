"""Declarative command table.

Each row says how to read and write one projector setting. Sources are in
docs/PROTOCOL.md. The rows describe the NZ700/NZ500 family, checked against
[CMD24] and the NZ500 captures. The other families come from families.py,
transcribed from and checked against their own JVC documents.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from enum import StrEnum
from types import MappingProxyType
from typing import Any

from .codec import decode_numeric, encode_numeric
from .errors import JvcProtocolError, JvcUnsupportedError
from .families import NEW, VARIANTS
from .models import Family, model_from_code
from .screens import SCREENS


class Kind(StrEnum):
    """How a command's data is encoded."""

    MAP = "map"  # a code from a table, such as "03" for Natural
    NUMERIC = "numeric"  # 4 hex characters
    TEXT = "text"  # ASCII
    CODE = "code"  # a code whose value table isn't verified yet; passed through


class Content(StrEnum):
    """Content a command was seen to answer with on the NZ500 [CAP]."""

    HDR = "hdr"
    SDR = "sdr"


ALL_FAMILIES = frozenset(Family)
NZ500_FAMILY = frozenset({Family.NZ700_NZ500})
NZ700_ONLY = frozenset({"D8A1"})


@dataclass(frozen=True, slots=True)
class Option:
    """One value of a MAP command."""

    code: str
    key: str
    models: frozenset[str] | None = None  # limited to these model codes
    writable: bool = True


@dataclass(frozen=True, slots=True)
class Variant:
    """How a command differs on one family: its value table, range, or the models that have it.

    None keeps the command's own value.
    """

    options: tuple[Option, ...] | None = None
    value_range: tuple[int, int] | None = None
    models: frozenset[str] | None = None  # only these model codes in the family have the command


@dataclass(frozen=True, slots=True)
class Command:
    """One setting or reading.

    `options`, `value_range` and the rest describe the NZ700/NZ500 family unless `variants`
    gives another family its own.
    """

    code: str
    key: str
    kind: Kind
    options: tuple[Option, ...] = ()
    readable: bool = True
    writable: bool = False
    needs_on: bool = True
    families: frozenset[Family] = NZ500_FAMILY
    signed: bool = True
    scale: int = 1
    value_range: tuple[int, int] | None = None
    raw_size: int | None = None  # the reply is unframed ASCII of this length
    op_timeout: float | None = None  # ACK timeout for operations, when longer than usual
    answers_in: Content | None = None
    variants: Mapping[Family, Variant] = field(default_factory=lambda: MappingProxyType({}))

    def supports(self, family: Family, model_code: str | None = None) -> bool:
        """Whether the family has this command, and when a model is given, whether that model does."""
        if family not in self.families:
            return False
        variant = self.variants.get(family)
        return model_code is None or variant is None or variant.models is None or model_code in variant.models

    def options_for(self, model_code: str | None) -> tuple[Option, ...]:
        """This model's value table, including values only some models have."""
        variant = self._variant(model_code)
        return variant.options if variant is not None and variant.options is not None else self.options

    def range_for(self, model_code: str | None) -> tuple[int, int] | None:
        variant = self._variant(model_code)
        return variant.value_range if variant is not None and variant.value_range is not None else self.value_range

    def readable_keys(self, model_code: str) -> list[str]:
        """Every value this model can report, including ones it can't be set to."""
        return [o.key for o in self.options_for(model_code) if o.models is None or model_code in o.models]

    def option_keys(self, model_code: str) -> list[str]:
        """Return the MAP keys this model accepts for writing."""
        return [
            option.key
            for option in self.options_for(model_code)
            if option.writable and (option.models is None or model_code in option.models)
        ]

    def _variant(self, model_code: str | None) -> Variant | None:
        if model_code is None or not self.variants:
            return None
        return self.variants.get(model_from_code(model_code).family)

    def decode(self, data: bytes, model_code: str | None = None) -> object:
        """Turn reply data into a value, using the model's value table."""
        if self.kind is Kind.MAP:
            text = data.decode("ascii", errors="replace")
            option = next((o for o in self.options_for(model_code) if o.code == text), None)
            if option is None:
                raise JvcProtocolError(f"{self.code}: unknown value {text!r}")
            return option.key
        if self.kind is Kind.NUMERIC:
            number = decode_numeric(data, signed=self.signed)
            return number / self.scale if self.scale != 1 else number
        if self.kind is Kind.TEXT:
            return data.decode("ascii", errors="replace").rstrip(" \x00")
        return data.decode("ascii", errors="replace")

    def encode(self, value: object, model_code: str) -> bytes:
        """Turn a value into operation data, checking it is allowed."""
        if not self.writable:
            raise JvcUnsupportedError(f"{self.key} can't be written")
        if self.kind is Kind.MAP:
            option = next((o for o in self.options_for(model_code) if o.key == str(value)), None)
            if option is None or not option.writable:
                raise JvcUnsupportedError(f"{self.key}: {value!r} can't be written")
            if option.models is not None and model_code not in option.models:
                raise JvcUnsupportedError(f"{self.key}: {value!r} isn't available on {model_code}")
            return option.code.encode("ascii")
        if self.kind is Kind.TEXT and self.raw_size:
            text = str(value)
            if not text or len(text) > self.raw_size or text != text.strip(" "):
                raise JvcUnsupportedError(
                    f"{self.key}: 1 to {self.raw_size} characters, not starting or ending with a space"
                )
            if any(not 0x20 <= ord(char) <= 0x7E for char in text):
                raise JvcUnsupportedError(f"{self.key}: letters, digits, symbols and spaces only")
            return text.ljust(self.raw_size).encode("ascii")
        if self.kind is Kind.NUMERIC:
            if not isinstance(value, int) or isinstance(value, bool):
                raise JvcUnsupportedError(f"{self.key}: expected an integer, got {value!r}")
            value_range = self.range_for(model_code)
            if value_range and not value_range[0] <= value <= value_range[1]:
                low, high = value_range
                raise JvcUnsupportedError(f"{self.key}: {value} is outside {low}..{high}")
            return encode_numeric(value)
        raise JvcUnsupportedError(f"{self.key} can't be written")


def _options(pairs: Iterable[tuple[str, str]]) -> tuple[Option, ...]:
    return tuple(Option(code, key) for code, key in pairs)


OFF_ON = _options([("0", "off"), ("1", "on")])


def _numeric(code: str, key: str, value_range: tuple[int, int] | None = None, **extra: object) -> Command:
    return Command(code, key, Kind.NUMERIC, writable=True, value_range=value_range, **extra)  # type: ignore[arg-type]


def _info(code: str, key: str, **extra: object) -> Command:
    return Command(code, key, Kind.NUMERIC, signed=False, **extra)  # type: ignore[arg-type]


_SOURCES = _options(
    [
        ("02", "480p"),
        ("03", "576p"),
        ("04", "720p50"),
        ("05", "720p60"),
        ("06", "1080i50"),
        ("07", "1080i60"),
        ("08", "1080p24"),
        ("09", "1080p50"),
        ("0A", "1080p60"),
        ("0B", "no_signal"),
        ("0C", "720p_3d"),
        ("0D", "1080i_3d"),
        ("0E", "1080p_3d"),
        ("0F", "out_of_range"),
        ("10", "4096x2160p60"),
        ("11", "4096x2160p50"),
        ("12", "4096x2160p30"),
        ("13", "4096x2160p25"),
        ("14", "4096x2160p24"),
        ("15", "3840x2160p60"),
        ("16", "3840x2160p50"),
        ("17", "3840x2160p30"),
        ("18", "3840x2160p25"),
        ("19", "3840x2160p24"),
        ("1C", "1080p25"),
        ("1D", "1080p30"),
        ("1E", "2048x1080p24"),
        ("1F", "2048x1080p25"),
        ("20", "2048x1080p30"),
        ("21", "2048x1080p50"),
        ("22", "2048x1080p60"),
        ("23", "3840x2160p120"),
        ("24", "4096x2160p120"),
        ("25", "vga"),
        ("26", "svga"),
        ("27", "xga"),
        ("28", "sxga"),
        ("29", "wxga_1280x768"),
        ("2A", "wxga_plus"),
        ("2B", "wsxga_plus"),
        ("2C", "wuxga"),
        ("2D", "wxga_1280x800"),
        ("2E", "fwxga"),
        ("2F", "wxga_plus_plus"),
        ("30", "uxga"),
        ("31", "qxga"),
        ("32", "wqxga"),
        ("34", "4096x2160p100"),
        ("35", "3840x2160p100"),
        ("36", "1080p100"),
        ("37", "1080p120"),
        ("38", "8k_60"),
        ("39", "8k_50"),
        ("3A", "8k_30"),
        ("3B", "8k_25"),
        ("3C", "8k_24"),
        ("3D", "wqhd60"),
        ("3E", "wqhd120"),
        ("3F", "8k_48"),
    ]
)
# The NZ700/NZ500 lists fewer: no interlaced, 3D, 100/120 Hz, 8K or most PC formats [CMD24 Table 3-60].
# The other families list their own tables (families.py).
_NZ500_SOURCE_CODES = frozenset(
    "02 03 04 05 08 09 0A 0B 0F 10 11 12 13 14 15 16 17 18 19 1C 1D 1E 1F 20 21 22 25 26 2C 30 31 3D".split()  # noqa: SIM905
)
_NZ500_SOURCES = tuple(option for option in _SOURCES if option.code in _NZ500_SOURCE_CODES)

_PICTURE_MODES = _options(
    [
        ("01", "cinema"),
        ("03", "natural"),
        ("0B", "frame_adapt_hdr"),
        ("0C", "sdr1"),
        ("0D", "sdr2"),
        ("0E", "hdr1"),
        ("0F", "hdr2"),
        ("14", "hlg"),
        ("15", "hdr10_plus"),
        ("17", "filmmaker"),
        ("18", "frame_adapt_hdr2"),
        ("1B", "vivid"),
    ]
)

_COLOR_PROFILES = (
    Option("00", "off"),
    Option("03", "bt709"),
    Option("04", "cinema"),
    Option("06", "anime", NZ700_ONLY),
    Option("08", "video"),
    Option("0B", "bt2020_wide", NZ700_ONLY),
    Option("0E", "custom1"),
    Option("0F", "custom2"),
    Option("10", "custom3"),
    Option("11", "custom4"),
    Option("21", "dci"),
    Option("23", "vivid"),
    Option("24", "bt2020_normal"),
    Option("25", "off_wide", NZ700_ONLY),
    Option("26", "auto"),
)

# What Color Profile "Auto" picked [CMD24 Table 3-34]: no Auto, and no Anime on any model.
_AUTO_COLOR_PROFILES = tuple(option for option in _COLOR_PROFILES if option.key not in {"anime", "auto"})

# [CMD24 Table 3-23]; the NZ500 menu offers the same set [MAN Gamma/Tone Mapping].
_GAMMA_TABLES = _options(
    [
        ("00", "gamma_2_2"),
        ("01", "cinema1"),
        ("02", "cinema2"),
        ("04", "custom1"),
        ("05", "custom2"),
        ("06", "custom3"),
        ("07", "hdr_hlg"),
        ("08", "gamma_2_4"),
        ("09", "gamma_2_6"),
        ("0C", "hdr_pq"),
        ("15", "hdr_auto"),
        ("16", "vivid"),
    ]
)
# The base for a Custom gamma table [CMD24 Table 3-24; MAN Correction Value].
_GAMMA_CORRECTIONS = _options(
    [
        ("01", "cinema1"),
        ("02", "cinema2"),
        ("04", "import"),
        ("05", "gamma_1_8"),
        ("06", "gamma_1_9"),
        ("07", "gamma_2_0"),
        ("08", "gamma_2_1"),
        ("09", "gamma_2_2"),
        ("0A", "gamma_2_3"),
        ("0B", "gamma_2_4"),
        ("0C", "gamma_2_5"),
        ("0D", "gamma_2_6"),
        ("14", "hdr_hlg"),
        ("15", "hdr_pq"),
        ("17", "vivid"),
    ]
)
_MEMORIES = _options([("0", "memory_1"), ("1", "memory_2"), ("2", "memory_3"), ("3", "memory_4"), ("4", "memory_5")])

_COLOR_TEMPS = (
    Option("00", "5500k"),
    Option("02", "6500k"),
    Option("04", "7500k"),
    Option("08", "9300k"),
    Option("09", "high_bright"),
    Option("0A", "custom1"),
    Option("0B", "custom2"),
    Option("0C", "hdr10"),
    Option("0D", "xenon1", NZ700_ONLY),
    Option("0E", "xenon2", NZ700_ONLY),
    Option("14", "hlg"),
    Option("15", "hdr10_plus"),
)

_COLOR_TEMP_CORRECTIONS = tuple(
    option for option in _COLOR_TEMPS if option.code in {"00", "02", "04", "08", "09", "0D", "0E"}
)

_COMMANDS: tuple[Command, ...] = (
    # Basic, all families (pyjvcprojector's limp-mode set)
    Command(
        "PW",
        "power",
        Kind.MAP,
        _options([("0", "standby"), ("1", "on"), ("2", "cooling"), ("3", "warming"), ("4", "error")]),
        needs_on=False,
        families=ALL_FAMILIES,
    ),
    Command("MD", "model", Kind.TEXT, needs_on=False, families=ALL_FAMILIES),
    Command("LSMA", "mac_address", Kind.TEXT, needs_on=False, families=ALL_FAMILIES),
    Command(
        "IP",
        "input",
        Kind.MAP,
        _options([("6", "hdmi1"), ("7", "hdmi2")]),
        writable=True,
        families=ALL_FAMILIES,
        op_timeout=10.0,
    ),
    Command("SC", "signal", Kind.MAP, _options([("0", "no_signal"), ("1", "signal")]), families=ALL_FAMILIES),
    Command("IFSV", "software_version", Kind.TEXT, families=ALL_FAMILIES),
    _info("IFLT", "light_time", families=ALL_FAMILIES),
    # Information
    Command("IFIN", "input_display", Kind.MAP, _options([("6", "hdmi1"), ("7", "hdmi2")])),
    Command("IFIS", "source", Kind.MAP, _NZ500_SOURCES),
    _info("IFRH", "horizontal_resolution"),
    _info("IFRV", "vertical_resolution"),
    _info("IFFH", "horizontal_frequency", scale=100),
    _info("IFFV", "vertical_frequency", scale=100),
    Command("IFDC", "color_depth", Kind.MAP, _options([("0", "8bit"), ("1", "10bit"), ("2", "12bit")])),
    Command(
        "IFXV",
        "color_space",
        Kind.MAP,
        _options([("0", "rgb"), ("1", "ycbcr422"), ("2", "ycbcr444"), ("3", "ycbcr420")]),
    ),
    Command(
        "IFCM",
        "colorimetry",
        Kind.MAP,
        _options(
            [
                ("0", "no_data"),
                ("1", "bt601"),
                ("2", "bt709"),
                ("3", "xvycc601"),
                ("4", "xvycc709"),
                ("5", "sycc601"),
                ("6", "adobe_ycc601"),
                ("7", "adobe_rgb"),
                ("8", "bt2020_cl"),
                ("9", "bt2020_ncl"),
                ("A", "srgb"),
                ("B", "dci_p3_d65"),
                ("C", "dci_p3_theater"),
            ]
        ),
    ),
    Command(
        "IFHR",
        "hdr",
        Kind.MAP,
        _options(
            [
                ("0", "sdr"),
                ("1", "hdr"),
                ("2", "smpte_st_2084"),
                ("3", "hybrid_log"),
                ("4", "hdr10_plus"),
                ("F", "none"),
            ]
        ),
    ),
    Command(
        "IFLR",
        "link_rate",
        Kind.MAP,
        _options(
            [
                ("0", "tmds"),
                ("1", "frl_3g_3l"),
                ("3", "frl_6g_3l"),
                ("4", "frl_6g_4l"),
                ("5", "frl_8g_4l"),
                ("6", "frl_10g_4l"),
            ]
        ),
    ),
    _info("IFMC", "max_cll"),
    _info("IFMF", "max_fall"),
    _info("IFMD", "max_dml"),
    # Picture: modes and profiles
    Command("PMPM", "picture_mode", Kind.MAP, _PICTURE_MODES, writable=True, op_timeout=10.0),
    Command("PMPR", "color_profile", Kind.MAP, _COLOR_PROFILES, writable=True),
    Command(
        "PMAT",
        "content_type_detected",
        Kind.MAP,
        _options([("1", "sdr"), ("2", "hdr10_plus"), ("3", "hdr10"), ("4", "hlg")]),
    ),
    Command("PMAF", "color_profile_detected", Kind.MAP, _AUTO_COLOR_PROFILES),
    Command(
        "PMCT",
        "content_type",
        Kind.MAP,
        _options([("0", "auto"), ("1", "sdr"), ("2", "hdr10_plus"), ("3", "hdr10"), ("4", "hlg")]),
        writable=True,
        op_timeout=10.0,
    ),
    Command("PMCL", "color_temperature", Kind.MAP, _COLOR_TEMPS, writable=True),
    Command("PMCC", "color_temperature_correction", Kind.MAP, _COLOR_TEMP_CORRECTIONS, writable=True),
    Command("PMGT", "gamma_table", Kind.MAP, _GAMMA_TABLES, writable=True),
    # Answers only while the gamma table is Custom 1 to 3 [MAN; CAP: answered at Custom 1, silent at HDR(Auto)].
    Command("PMGC", "gamma_correction", Kind.MAP, _GAMMA_CORRECTIONS, writable=True),
    _numeric("PMGR", "gain_red", (-255, 0)),
    _numeric("PMGG", "gain_green", (-255, 0)),
    _numeric("PMGB", "gain_blue", (-255, 0)),
    _numeric("PMOR", "offset_red", (-50, 50)),
    _numeric("PMOG", "offset_green", (-50, 50)),
    _numeric("PMOB", "offset_blue", (-50, 50)),
    *(
        _numeric(f"PMF{channel}", f"picture_tone_{name}", (-16, 16), answers_in=Content.SDR)
        for channel, name in (("W", "white"), ("R", "red"), ("G", "green"), ("B", "blue"))
    ),
    *(
        _numeric(f"PMR{channel}", f"bright_level_{name}", (-7, 7), answers_in=Content.SDR)
        for channel, name in (("W", "white"), ("R", "red"), ("G", "green"), ("B", "blue"))
    ),
    *(
        _numeric(f"PMK{channel}", f"dark_level_{name}", (-7, 7), answers_in=Content.SDR)
        for channel, name in (("W", "white"), ("R", "red"), ("G", "green"), ("B", "blue"))
    ),
    _numeric("PMCN", "contrast", (-50, 50)),
    _numeric("PMBR", "brightness", (-50, 50)),
    _numeric("PMCO", "color", (-50, 50)),
    _numeric("PMTI", "tint", (-50, 50)),
    Command("PMCB", "color_management", Kind.MAP, OFF_ON, writable=True),
    *(
        _numeric(f"PMH{axis}", f"cms_hue_{name}", (-30, 30))
        for axis, name in (
            ("R", "red"),
            ("Y", "yellow"),
            ("G", "green"),
            ("C", "cyan"),
            ("B", "blue"),
            ("M", "magenta"),
        )
    ),
    *(
        _numeric(f"PMS{axis}", f"cms_saturation_{name}", (-30, 30))  # [MAN Color Management]
        for axis, name in (
            ("R", "red"),
            ("Y", "yellow"),
            ("G", "green"),
            ("C", "cyan"),
            ("B", "blue"),
            ("M", "magenta"),
        )
    ),
    *(
        _numeric(f"PML{axis}", f"cms_brightness_{name}", (-30, 30))  # [MAN Color Management]
        for axis, name in (
            ("R", "red"),
            ("Y", "yellow"),
            ("G", "green"),
            ("C", "cyan"),
            ("B", "blue"),
            ("M", "magenta"),
        )
    ),
    *(Command(f"PMU{index}", f"picture_mode_name_{index}", Kind.TEXT, raw_size=10, writable=True) for index in "1234"),
    Command("PMCI", "calibrator_info", Kind.TEXT, raw_size=18),
    # Light source, dynamic and HDR
    Command("PMLP", "light_power", Kind.MAP, _options([("0", "low"), ("1", "high"), ("2", "mid")]), writable=True),
    # Light power presets map to LD current Low 109, Mid 160, High 219 [CMD24 Table 3-28]; the menu's
    # LD Power runs 0 to 100 [MAN]. Writable per [CMD24], which gives no range: 109..219 is the presets'
    # span, as pyjvcprojector also uses [LIB], and 164 was accepted live [LIVE].
    Command("PMCV", "ld_current", Kind.NUMERIC, signed=False, writable=True, value_range=(109, 219)),
    _numeric("PMLA", "lens_aperture", (-15, 0)),
    Command(
        "PMDC",
        "dynamic_control",
        Kind.MAP,
        _options([("0", "off"), ("1", "low"), ("2", "high"), ("3", "balanced")]),
        writable=True,
    ),
    Command("PMBK", "deep_black", Kind.MAP, OFF_ON, writable=True, answers_in=Content.HDR),  # [CMD24 Table 3-35]
    Command(
        "PMCM",
        "clear_motion_drive",
        Kind.MAP,
        # [CMD24 Table 3-27] gives HEX 0x33 / 0x34 but ASCII '6' / '7'; the ASCII column agrees with
        # pyjvcprojector CS20242 [LIB]. Only Off has been seen on hardware [CAP].
        _options([("0", "off"), ("6", "high"), ("7", "low")]),
        writable=True,
    ),
    Command("PMGM", "graphic_mode", Kind.MAP, _options([("0", "high"), ("1", "low"), ("2", "off")]), writable=True),
    _numeric("PMEN", "enhance", (0, 10)),
    _numeric("PMST", "smoothing", (0, 10)),  # Numeric on the NZ500 [CMD24]; menu range 0..10 [MAN]
    Command(
        "PMHL",
        "hdr_level",
        Kind.MAP,
        _options(
            [
                ("0", "auto"),
                ("1", "minus_2"),
                ("2", "minus_1"),
                ("3", "zero"),
                ("4", "plus_1"),
                ("5", "plus_2"),
                ("6", "auto_wide"),
            ]
        ),
        writable=True,
        answers_in=Content.HDR,
    ),
    Command(
        "PMHP",
        "hdr_processing",
        Kind.MAP,
        (
            Option("0", "hdr10_plus", writable=False),
            Option("1", "static"),
            Option("2", "frame_by_frame"),
            Option("3", "scene_by_scene"),
        ),
        writable=True,
        answers_in=Content.HDR,
    ),
    # Input signal
    Command(
        "ISIL",
        "hdmi_input_level",
        Kind.MAP,
        _options([("0", "standard"), ("1", "enhanced"), ("2", "super_white"), ("3", "auto")]),
        writable=True,
    ),
    Command(
        "ISHS",
        "hdmi_color_space",
        Kind.MAP,
        _options([("0", "auto"), ("1", "ycbcr444"), ("2", "ycbcr422"), ("3", "rgb")]),
        writable=True,
    ),
    Command("ISAS", "aspect", Kind.MAP, _options([("2", "zoom"), ("3", "auto"), ("4", "native")]), writable=True),
    Command("ISMA", "mask", Kind.MAP, _options([("1", "on"), ("2", "off")]), writable=True),
    _numeric("ISML", "mask_left", (0, 220)),
    _numeric("ISMR", "mask_right", (0, 220)),
    _numeric("ISMT", "mask_top", (0, 220)),
    _numeric("ISMB", "mask_bottom", (0, 220)),
    Command(
        "ISHD",
        "hdr10_picture_mode",
        Kind.MAP,
        _options(
            [("4", "hdr1"), ("5", "hdr2"), ("8", "frame_adapt_hdr"), ("C", "frame_adapt_hdr2"), ("F", "last_setting")]
        ),
        writable=True,
    ),
    Command(
        "ISS2",
        "sdr_picture_mode",
        Kind.MAP,
        _options(
            [("1", "natural"), ("2", "sdr1"), ("3", "sdr2"), ("8", "cinema"), ("E", "vivid"), ("F", "last_setting")]
        ),
        writable=True,
    ),
    Command("ISFS", "filmmaker_mode_auto", Kind.MAP, _options([("0", "manual"), ("1", "auto")]), writable=True),
    # Installation
    Command("INIP", "lens_image_pattern", Kind.MAP, OFF_ON, writable=True),
    Command("INLL", "lens_lock", Kind.MAP, OFF_ON, writable=True),
    # Whole-screen pixel adjust, -2..+2 pixels [MAN Pixel Adjust].
    _numeric("INXR", "pixel_adjust_h_red", (-2, 2)),
    _numeric("INXB", "pixel_adjust_h_blue", (-2, 2)),
    _numeric("INYR", "pixel_adjust_v_red", (-2, 2)),
    _numeric("INYB", "pixel_adjust_v_blue", (-2, 2)),
    Command("INP2", "pixel_adjust_pattern", Kind.MAP, OFF_ON, writable=True),  # [MAN Adjust Pattern]
    Command(
        "INIS",
        "installation_style",
        Kind.MAP,
        _options([("0", "front"), ("1", "ceiling_front"), ("2", "rear"), ("3", "ceiling_rear")]),
        writable=True,
    ),
    _numeric("INKV", "keystone_vertical", (-7, 7)),  # [MAN Keystone]
    Command(
        "INVS",
        "anamorphic",
        Kind.MAP,
        _options([("0", "off"), ("1", "a"), ("2", "b"), ("3", "c"), ("4", "d")]),
        writable=True,
    ),
    # Screen No. for Screen Adjust: a mode per screen model [SCR; CMD24 Numeric]. Can't be set while
    # Screen Adjust is off [MAN].
    Command(
        "INSA",
        "screen_adjust_data",
        Kind.MAP,
        tuple(Option(f"{mode:04X}", f"mode_{mode}") for mode, _, _ in SCREENS),
        writable=True,
    ),
    Command("INSC", "screen_adjust", Kind.MAP, OFF_ON, writable=True),
    Command("INPA", "panel_alignment", Kind.MAP, OFF_ON, writable=True),
    Command("INHA", "high_altitude", Kind.MAP, OFF_ON, writable=True),
    Command(
        "INNA",
        "screen_aspect",
        Kind.MAP,
        _options([("0", "16_9"), ("1", "17_9"), ("2", "cinemascope")]),
        writable=True,
    ),  # [CMD24 Table 3-51]
    Command(
        "INML",
        "installation_mode",
        Kind.MAP,
        _MEMORIES,
        readable=False,
        writable=True,
        op_timeout=60.0,
    ),
    # Saves the current lens, pixel adjust, mask, anamorphic, screen, style, keystone and aspect
    # [MAN; CMD24 Table 3-49].
    Command("INMS", "installation_mode_save", Kind.MAP, _MEMORIES, readable=False, writable=True, op_timeout=10.0),
    *(
        Command(f"INM{index}", f"installation_mode_name_{index}", Kind.TEXT, raw_size=10, writable=True)
        for index in "12345"
    ),
    # Display setup and function
    Command("DSBC", "back_color", Kind.MAP, _options([("0", "blue"), ("1", "black")]), writable=True),
    Command(
        "DSMP",
        "menu_position",
        Kind.MAP,
        _options(
            [
                ("0", "left_top"),
                ("1", "right_top"),
                ("2", "center"),
                ("3", "left_bottom"),
                ("4", "right_bottom"),
                ("5", "left"),
                ("6", "right"),
            ]
        ),
        writable=True,
    ),
    Command("DSSD", "source_display", Kind.MAP, OFF_ON, writable=True),
    Command("DSLO", "logo", Kind.MAP, OFF_ON, writable=True),
    Command(
        "DSLA",
        "language",
        Kind.MAP,
        _options(
            [
                ("0", "ja"),
                ("1", "en"),
                ("2", "de"),
                ("3", "es"),
                ("4", "it"),
                ("5", "fr"),
                ("6", "pt"),
                ("7", "nl"),
                ("8", "pl"),
                ("9", "no"),
                # No Russian ("A") on the NZ700/NZ500 [CMD24 Table 3-55]; the NZ9 and NX families have it.
                ("B", "zh_hans"),
                ("C", "zh_hant"),
            ]
        ),
        writable=True,
    ),
    Command(
        "FUOT",
        "off_timer",
        Kind.MAP,
        _options([("0", "off"), ("1", "1h"), ("2", "2h"), ("3", "3h"), ("4", "4h")]),
        writable=True,
    ),
    Command("FUEM", "eco_mode", Kind.MAP, OFF_ON, writable=True),
    Command("FUHE", "hide_eco", Kind.MAP, OFF_ON, writable=True),
    Command("FUCF", "control4", Kind.MAP, OFF_ON, writable=True),
)


def _variant(spec: dict[str, Any]) -> Variant:
    options = spec.get("options")
    return Variant(
        options=None
        if options is None
        else tuple(
            Option(code, key, frozenset(models) if models else None, writable)
            for code, key, models, writable in options
        ),
        value_range=(spec["value_range"][0], spec["value_range"][1]) if "value_range" in spec else None,
        models=frozenset(spec["models"]) if "models" in spec else None,
    )


def _with_families(command: Command) -> Command:
    """Add the other families' support for a command [CMD25; CMD21; CMD18], from families.py."""
    support = VARIANTS.get(command.key)
    if not support:
        return command
    return replace(
        command,
        families=command.families | frozenset(Family(family) for family in support),
        variants=MappingProxyType({Family(family): _variant(spec) for family, spec in support.items() if spec}),
    )


def _new_command(key: str, spec: dict[str, Any]) -> Command:
    """A command the NZ700/NZ500 doesn't have, built from families.py."""
    variants = {Family(family): _variant(variant) for family, variant in spec["variants"].items()}
    first = next(iter(variants.values()))
    kind = Kind(spec["kind"])
    return Command(
        spec["code"],
        key,
        kind,
        options=first.options or (),
        readable=spec["readable"],
        writable=spec["writable"],
        families=frozenset(variants),
        variants=MappingProxyType(variants),
        value_range=first.value_range,
        raw_size=10 if kind is Kind.TEXT else None,
    )


_ALL = tuple(_with_families(command) for command in _COMMANDS) + tuple(_new_command(k, v) for k, v in NEW.items())
COMMANDS: dict[str, Command] = {command.key: command for command in _ALL}

# Lens motors: (continuous start/stop code, one-step code) [CMD24 Table 3-43]. Only one motor runs at a
# time; the projector rejects a second and stops a motor at its limit (*3).
LENS_MOTORS: dict[str, tuple[str, str]] = {
    "focus_near": ("INFN", "IN1N"),
    "focus_far": ("INFF", "IN1F"),
    "zoom_tele": ("INZT", "IN1T"),
    "zoom_wide": ("INZW", "IN1W"),
    "shift_left": ("INSL", "IN1L"),
    "shift_right": ("INSR", "IN1R"),
    "shift_up": ("INSU", "IN1U"),
    "shift_down": ("INSD", "IN1D"),
}
# Gamma curves of the Custom 1 to 3 tables: 256 points of 16-bit little-endian binary per colour
# [CMD24 3.6]; on the NZ500, 10-bit values [LIVE]. The projector ignores these unless it is on and a
# Custom table is selected. Uploading isn't offered: the NZ500 didn't ACK an upload, sent either way
# [CMD24] allows [LIVE 2026-12-01].
GAMMA_CHANNELS: dict[str, str] = {"red": "GR", "green": "GG", "blue": "GB"}
GAMMA_POINTS = 256
CUSTOM_GAMMA_TABLES = frozenset({"custom1", "custom2", "custom3"})
# A code means one thing per family, but PMST is Smoothing on the NZ500 and Smoother on the NZ900
# [CMD24; CMD25]. Lookup by code finds the NZ700/NZ500 meaning.
BY_CODE: dict[str, Command] = {}
for _command in _ALL:
    BY_CODE.setdefault(_command.code, _command)


def lookup(name: str) -> Command:
    """Find a command by key ("picture_mode") or code ("PMPM")."""
    command = COMMANDS.get(name) or BY_CODE.get(name)
    if command is None:
        raise JvcUnsupportedError(f"unknown command {name!r}")
    return command
