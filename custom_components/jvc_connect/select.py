"""Selects for JVC Connect."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN
from .coordinator import JvcConfigEntry, JvcRuntimeData
from .entity import JvcCommandEntity, JvcEntity
from .pyjvclink import Command, Family, lookup

PARALLEL_UPDATES = 1

# Picture settings, in the order the projector's menu shows them.
SETTINGS = (
    "picture_mode",
    "color_profile",
    "color_temperature",
    "color_temperature_correction",
    "gamma_table",
    "gamma_correction",
    "light_power",
    "dynamic_control",
    "clear_motion_drive",
    "graphic_mode",
    "hdr_processing",
    "hdr_level",
    "content_type",
    "anamorphic",
    # Other families [CMD25; CMD21; CMD18]
    "motion_enhance",
    "theater_optimizer_level",
    "intelligent_lens_aperture",
    "highlight_color",
)
# Automatic picture mode choice: read with the picture settings.
AUTO_MODES = ("sdr_picture_mode", "hdr10_picture_mode", "hlg_picture_mode", "filmmaker_mode_auto")
# Set once per picture mode, usually while calibrating: shown under Configuration, but read with the picture
# settings. The rest (picture mode, light power, HDR processing and level, motion and aperture controls)
# are what people change while watching, so they stay on dashboards.
PICTURE_CONFIG = frozenset(
    (
        "color_profile",
        "color_temperature",
        "color_temperature_correction",
        "gamma_table",
        "gamma_correction",
        "graphic_mode",
        "content_type",
        "theater_optimizer_level",
        "highlight_color",
        *AUTO_MODES,
    )
)
# Gamma tables each picture mode offers [MAN Gamma/Tone Mapping]. Modes not listed don't offer a choice.
_CUSTOM_GAMMA = ("custom1", "custom2", "custom3")
_SDR_GAMMA = ("gamma_2_2", "gamma_2_4", "gamma_2_6", "cinema1", "cinema2", *_CUSTOM_GAMMA)
GAMMA_BY_PICTURE_MODE: dict[str, tuple[str, ...]] = {
    "vivid": ("vivid", *_CUSTOM_GAMMA),
    "cinema": _SDR_GAMMA,
    "natural": _SDR_GAMMA,
    "sdr1": _SDR_GAMMA,
    "sdr2": _SDR_GAMMA,
    "hlg": ("hdr_hlg", *_CUSTOM_GAMMA),
    "hdr1": ("hdr_pq", *_CUSTOM_GAMMA),
    "hdr2": ("hdr_pq", *_CUSTOM_GAMMA),
}
# Picture modes for each kind of content [MAN Setting the Picture Mode].
PICTURE_MODES_BY_CONTENT: dict[str, tuple[str, ...]] = {
    "sdr": ("natural", "cinema", "vivid", "filmmaker", "sdr1", "sdr2"),
    "hdr10": ("frame_adapt_hdr", "frame_adapt_hdr2", "filmmaker", "hdr1", "hdr2"),
    "hdr10_plus": ("hdr10_plus",),
    "hlg": ("hlg",),
}
# Colour temperatures each picture mode offers [MAN Color Temp.].
_TEMPS = ("5500k", "6500k", "7500k", "9300k", "high_bright", "custom1", "custom2")
COLOR_TEMPS_BY_PICTURE_MODE: dict[str, tuple[str, ...]] = {
    **dict.fromkeys(("natural", "vivid", "sdr1", "sdr2"), _TEMPS),
    "cinema": (*_TEMPS, "xenon1", "xenon2"),
    **dict.fromkeys(("frame_adapt_hdr", "frame_adapt_hdr2", "hdr1", "hdr2"), (*_TEMPS, "hdr10")),
    "filmmaker": ("6500k",),
    "hdr10_plus": ("hdr10_plus",),
    "hlg": (*_TEMPS, "hlg"),
}


def _content(values: Mapping[str, object]) -> object:
    """The content the picture follows: the Content type setting, or what the projector detected."""
    forced = values.get("content_type")
    return forced if forced not in (None, "auto") else values.get("content_type_detected")


# Choices that depend on other settings. None means no narrowing.
NARROWED: dict[str, Callable[[Mapping[str, object]], tuple[str, ...] | None]] = {
    "picture_mode": lambda values: PICTURE_MODES_BY_CONTENT.get(str(_content(values))),
    "color_temperature": lambda values: COLOR_TEMPS_BY_PICTURE_MODE.get(str(values.get("picture_mode"))),
    "gamma_table": lambda values: GAMMA_BY_PICTURE_MODE.get(str(values.get("picture_mode"))),
}
# Signal, installation and setup: set once, rarely changed, read a few at a time.
CONFIG_SETTINGS = (
    "hdmi_input_level",
    "hdmi_color_space",
    "aspect",
    "screen_aspect",
    "screen_adjust_data",
    "screen_size",
    "screen_gain",
    "installation_style",
    "off_timer",
    # Trigger output: NZ900/NZ800, NZ9 family and NX [CMD25; CMD21; CMD18], not the NZ500.
    "trigger",
    "back_color",
    "menu_position",
    "language",
)
# Menu and installation settings few people change from Home Assistant: they start disabled.
HIDDEN = frozenset(("installation_style", "back_color", "menu_position", "language"))


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JvcConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    data = entry.runtime_data
    entities: list[SelectEntity] = [JvcInputSelect(data)]
    for key in (*SETTINGS, *AUTO_MODES, *CONFIG_SETTINGS):
        if data.client.supports(key):
            select = JvcNarrowedSelect if key in NARROWED else JvcSettingSelect
            if key == "hdr_level" and data.model.family in (Family.NZ700_NZ500, Family.NZ900_NZ800):
                select = JvcHdrLevelSelect
            rare = key in CONFIG_SETTINGS
            entities.append(
                select(data, key, rare=rare, config=rare or key in PICTURE_CONFIG, enabled=key not in HIDDEN)
            )
    async_add_entities(entities)


def readable_options(command: Command, model_code: str) -> list[str]:
    """Every value this model can report, including ones that can only be read."""
    return command.readable_keys(model_code)


class JvcInputSelect(JvcEntity, SelectEntity):
    """HDMI input. Unknown unless the projector is on."""

    _attr_translation_key = "input"

    def __init__(self, data: JvcRuntimeData) -> None:
        super().__init__(data, "input")
        self._attr_options = lookup("input").option_keys(data.model.code)

    @property
    def current_option(self) -> str | None:
        return self.coordinator.data.input

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_set("input", option)


class JvcSettingSelect(JvcCommandEntity, SelectEntity):
    """A picture or signal setting. Unavailable while the projector is off or the setting doesn't apply."""

    def __init__(
        self, data: JvcRuntimeData, key: str, *, rare: bool = False, config: bool = False, enabled: bool = True
    ) -> None:
        super().__init__(data, key, rare=rare)
        self._attr_entity_registry_enabled_default = enabled
        self._readable = readable_options(self.commands[0], data.model.code)
        self._writable = frozenset(self.commands[0].option_keys(data.model.code))
        self._attr_options = self._readable
        if config:
            self._attr_entity_category = EntityCategory.CONFIG

    @property
    def options(self) -> list[str]:
        # Values the projector only reports (HDR10+ processing, say) show while in use, but
        # aren't offered: the projector would ignore them.
        current = self.current_option
        return [option for option in self._readable if option in self._writable or option == current]

    @property
    def current_option(self) -> str | None:
        value = self.reported()
        return value if isinstance(value, str) and value in self._readable else None

    @property
    def extra_state_attributes(self) -> Mapping[str, Any] | None:
        if self.key == "picture_mode" and self.coordinator.picture_mode_names:
            return {"user_names": dict(self.coordinator.picture_mode_names)}
        return None

    async def async_select_option(self, option: str) -> None:
        if self.key == "screen_adjust_data" and self.reported("screen_adjust") == "off":
            # The projector ignores the screen while Screen Adjust is off [MAN; LIVE].
            raise ServiceValidationError(translation_domain=DOMAIN, translation_key="screen_adjust_off")
        await self.coordinator.async_set(self.key, option)


class JvcNarrowedSelect(JvcSettingSelect):
    """A setting whose choices depend on others, such as the picture modes for the current content.

    Offers what the projector's menu offers [MAN], plus the value in use.
    """

    @property
    def options(self) -> list[str]:
        # The rules come from the NZ700/NZ500 manual; other families offer every value.
        every = super().options
        if self.data.model.family is not Family.NZ700_NZ500:
            return every
        allowed = NARROWED[self.key](self.coordinator.data.values)
        current = self.current_option
        if allowed is None:
            return every
        return [option for option in every if option in allowed or option == current]


# In HDR10+ the NZ700/NZ500 has three HDR levels, sent with the codes of -1, 0 and +1
# [CMD24 Table 3-30; CMD25 Table 4-34, HDR10+ columns].
HDR10_PLUS_LEVELS = {"minus_1": "hdr10_plus_low", "zero": "hdr10_plus_mid", "plus_1": "hdr10_plus_high"}
# The NZ900/NZ800's mode 19 is HDR Vivid, which has the same three levels [CMD25 Tables 4-19, 4-34; MAN-NZ900].
# On the NZ9 family the same code is Frame Adapt HDR 3, with the full range.
HDR_VIVID = {Family.NZ900_NZ800: "frame_adapt_hdr3"}


class JvcHdrLevelSelect(JvcSettingSelect):
    """HDR level, which offers Low, Mid and High instead while the picture mode is HDR10+ or HDR Vivid."""

    def _hdr10_plus(self) -> bool:
        mode = self.reported("picture_mode")
        return mode == "hdr10_plus" or (mode is not None and mode == HDR_VIVID.get(self.data.model.family))

    @property
    def options(self) -> list[str]:
        if self._hdr10_plus():
            return list(HDR10_PLUS_LEVELS.values())
        return super().options

    @property
    def current_option(self) -> str | None:
        value = super().current_option
        if value is not None and self._hdr10_plus():
            return HDR10_PLUS_LEVELS.get(value)
        return value

    async def async_select_option(self, option: str) -> None:
        sent = {shown: key for key, shown in HDR10_PLUS_LEVELS.items()}.get(option, option)
        await self.coordinator.async_set(self.key, sent)
