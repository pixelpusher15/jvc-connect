"""Switches for JVC Connect: on/off settings."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import JvcConfigEntry, JvcRuntimeData
from .entity import JvcCommandEntity

PARALLEL_UPDATES = 1

# Picture settings, read with the other picture settings. All but low latency are set once per picture mode
# or input, so they sit under Configuration. That also keeps them out of voice assistants and out of an
# area-wide "turn off all switches", which would otherwise switch off Deep Black or Color Management.
PICTURE = (
    "color_management",
    "deep_black",
    # Other families [CMD25; CMD21; CMD18]
    "low_latency",
    # NZ900/NZ800 only [CMD25 Table 4-54].
    "allm",
    "theater_optimizer",
    "eshift",
    "smoother",
    "auto_tone_mapping",
)
# Installation and setup, read a few at a time.
CONFIG = (
    "mask",
    "lens_lock",
    "lens_image_pattern",
    "pixel_adjust_pattern",
    "screen_adjust",
    "panel_alignment",
    "high_altitude",
    "eco_mode",
    "source_display",
    "logo",
)
# Low latency is a one-tap control for games, so it stays on dashboards.
PRIMARY = frozenset(("low_latency",))
# Rarely wanted, so they start disabled: test patterns, menu display, high altitude, eco display and
# Control4.
HIDDEN = ("hide_eco", "control4")
DISABLED = frozenset((*HIDDEN, "lens_image_pattern", "pixel_adjust_pattern", "high_altitude", "source_display", "logo"))


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JvcConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    data = entry.runtime_data
    async_add_entities(
        JvcSwitch(data, key, rare=key not in PICTURE, config=key not in PRIMARY, enabled=key not in DISABLED)
        for key in (*PICTURE, *CONFIG, *HIDDEN)
        if data.client.supports(key)
    )


class JvcSwitch(JvcCommandEntity, SwitchEntity):
    """An on/off setting. Writes are read back."""

    def __init__(self, data: JvcRuntimeData, key: str, *, rare: bool, config: bool, enabled: bool) -> None:
        super().__init__(data, key, rare=rare)
        if config:
            self._attr_entity_category = EntityCategory.CONFIG
        self._attr_entity_registry_enabled_default = enabled

    @property
    def is_on(self) -> bool | None:
        value = self.reported()
        return None if value is None else value == "on"

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set(self.key, "on")

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set(self.key, "off")
