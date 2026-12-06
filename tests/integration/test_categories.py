"""Entity categories and which entities start disabled, as decided in the entity audit (docs/SPEC.md)."""

from __future__ import annotations

from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

PREFIX = "jvc_dla_nz500"
CONFIG = EntityCategory.CONFIG
DIAGNOSTIC = EntityCategory.DIAGNOSTIC

# entity id suffix: (category, enabled by default)
EXPECTED = {
    # On dashboards: what people change while watching.
    "select.input": (None, True),
    "select.picture_mode": (None, True),
    "select.light_power": (None, True),
    "select.hdr_processing": (None, True),
    "select.hdr_level": (None, True),
    "select.anamorphic": (None, True),
    "number.ld_power": (None, True),
    "button.installation_memory_1": (None, True),
    "button.hide_picture": (None, True),
    "sensor.status": (None, True),
    "sensor.resolution": (None, True),
    # Set once per picture mode: Configuration, still enabled.
    "select.color_profile": (CONFIG, True),
    "select.gamma_table": (CONFIG, True),
    "select.content_type": (CONFIG, True),
    "select.sdr_picture_mode": (CONFIG, True),
    "switch.color_management": (CONFIG, True),
    "switch.deep_black": (CONFIG, True),
    "number.contrast": (CONFIG, True),
    "number.mask_top": (CONFIG, True),
    "select.screen": (CONFIG, True),
    "switch.eco_mode": (CONFIG, True),
    # Calibration, installation and menu settings: Configuration, disabled.
    "number.cms_hue_red": (CONFIG, False),
    "number.gain_red": (CONFIG, False),
    "number.keystone_vertical": (CONFIG, False),
    "number.pixel_adjust_h_red": (CONFIG, False),
    "button.lens_focus_near": (CONFIG, False),
    "switch.lens_image_pattern": (CONFIG, False),
    "switch.logo": (CONFIG, False),
    "switch.control4": (CONFIG, False),
    "select.language": (CONFIG, False),
    "select.installation_style": (CONFIG, False),
    # Diagnostics.
    "sensor.refresh_rate": (DIAGNOSTIC, True),
    "sensor.light_source_time": (DIAGNOSTIC, True),
    "sensor.ld_current": (DIAGNOSTIC, False),
    "sensor.link_rate": (DIAGNOSTIC, False),
    "sensor.horizontal_frequency": (DIAGNOSTIC, False),
}


async def test_categories_and_defaults(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    registry = er.async_get(hass)
    found = {}
    for suffix in EXPECTED:
        domain, key = suffix.split(".")
        entry = registry.async_get(f"{domain}.{PREFIX}_{key}")
        assert entry is not None, suffix
        found[suffix] = (entry.entity_category, entry.disabled_by is None)
    assert found == EXPECTED


async def test_no_uncategorised_switch_but_low_latency(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    # Uncategorised switches go to voice assistants and area-wide turn_off by default.
    entries = er.async_entries_for_config_entry(er.async_get(hass), loaded.entry_id)
    primary = [entry.entity_id for entry in entries if entry.domain == "switch" and entry.entity_category is None]
    assert primary == []  # the NZ500 has no low latency [CMD24]
