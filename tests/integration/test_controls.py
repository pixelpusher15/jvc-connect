"""Installation, masking, colour management, gamma fine-tuning and setup controls."""

from __future__ import annotations

import pytest
from conftest import MAC
from fake_projector import FakeProjector
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.jvc_connect.const import DOMAIN

PREFIX = "jvc_dla_nz500"


@pytest.fixture
def enable() -> tuple[str, ...]:
    """Entities these tests read that start disabled."""
    return (
        "lens_image_pattern",
        "high_altitude",
        "source_display",
        "logo",
        "installation_style",
        "back_color",
        "menu_position",
        "language",
        "cms_hue_red",
        "cms_hue_green",
    )


def state(hass: HomeAssistant, domain: str, key: str) -> str:
    current = hass.states.get(f"{domain}.{PREFIX}_{key}")
    assert current is not None, f"{domain}.{PREFIX}_{key}"
    return current.state


async def poll(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()


async def test_switches(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    expected = {
        "color_management": "on",
        "mask": "off",
        "lens_lock": "off",
        "lens_image_pattern": "on",
        "screen_adjust": "off",
        "panel_alignment": "on",
        "high_altitude": "off",
        "eco_mode": "off",
        "source_display": "on",
        "logo": "on",
    }
    assert {key: state(hass, "switch", key) for key in expected} == expected
    registry_entry = er.async_get(hass).async_get(f"switch.{PREFIX}_control4")
    assert registry_entry is not None
    assert registry_entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION


async def test_setup_selects(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    expected = {
        "installation_style": "front",
        "aspect": "zoom",
        "sdr_picture_mode": "natural",
        "hdr10_picture_mode": "frame_adapt_hdr",
        "filmmaker_mode_auto": "auto",
        "off_timer": "3h",
        "back_color": "black",
        "menu_position": "left_top",
        "language": "en",
    }
    assert {key: state(hass, "select", key) for key in expected} == expected


async def test_cms_and_gamma_in_sdr(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert state(hass, "number", "cms_hue_red") == "0"
    assert state(hass, "number", "picture_tone_white") == "-1"
    assert state(hass, "number", "dark_level_white") == "-1"
    assert state(hass, "number", "mask_top") == "0"
    assert state(hass, "sensor", "calibrator_info") == STATE_UNKNOWN  # 18 spaces: nothing stored


@pytest.mark.parametrize("fixture_name", ["hdr10"])
async def test_gamma_fine_tuning_is_sdr_only(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert state(hass, "number", "picture_tone_white") == STATE_UNAVAILABLE
    assert state(hass, "number", "cms_hue_green") == "-6"
    assert state(hass, "switch", "color_management") == "off"


async def test_turn_on_the_mask(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    await hass.services.async_call("switch", "turn_on", {"entity_id": f"switch.{PREFIX}_mask"}, blocking=True)
    assert fake.state["ISMA"] == "1"
    assert state(hass, "switch", "mask") == "on"
    await hass.services.async_call(
        "number", "set_value", {"entity_id": f"number.{PREFIX}_mask_top", "value": 12}, blocking=True
    )
    assert fake.state["ISMT"] == "000C"
    await hass.services.async_call("switch", "turn_off", {"entity_id": f"switch.{PREFIX}_mask"}, blocking=True)
    assert fake.state["ISMA"] == "2"


async def test_eco_mode_raises_a_repair_issue(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    issue_id = f"eco_mode_{loaded.entry_id}"
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    await hass.services.async_call("switch", "turn_on", {"entity_id": f"switch.{PREFIX}_eco_mode"}, blocking=True)
    await poll(hass, loaded)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    await hass.services.async_call("switch", "turn_off", {"entity_id": f"switch.{PREFIX}_eco_mode"}, blocking=True)
    await poll(hass, loaded)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_eco_mode_issue_follows_the_projector_with_its_switch_disabled(
    hass: HomeAssistant, entry: MockConfigEntry, fake: FakeProjector
) -> None:
    # The issue used to depend on the switch: disabled, ECO mode was never read and the issue stayed.
    entry.add_to_hass(hass)
    er.async_get(hass).async_get_or_create(
        "switch",
        DOMAIN,
        f"{MAC}_eco_mode",
        config_entry=entry,
        suggested_object_id=f"{PREFIX}_eco_mode",
        disabled_by=er.RegistryEntryDisabler.USER,
    )
    issue_id = f"eco_mode_{entry.entry_id}"
    fake.state["FUEM"] = "1"
    assert await hass.config_entries.async_setup(entry.entry_id)
    try:
        await hass.async_block_till_done(wait_background_tasks=True)
        assert hass.states.get(f"switch.{PREFIX}_eco_mode") is None
        assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
        fake.state["FUEM"] = "0"
        for _ in range(60):
            if ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None:
                break
            await poll(hass, entry)
        assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    finally:
        await hass.config_entries.async_unload(entry.entry_id)
        await hass.async_block_till_done()


async def test_setup_values_refresh_one_at_a_time(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    fake.state["FUOT"] = "1"
    for _ in range(60):
        if state(hass, "select", "off_timer") == "1h":
            break
        await poll(hass, loaded)
    assert state(hass, "select", "off_timer") == "1h"


async def test_color_temperature_correction_needs_a_custom_temperature(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    # 6500K in the SDR recording: the projector ACKs the correction query but never answers it.
    assert state(hass, "select", "color_temperature_correction") == STATE_UNAVAILABLE
    assert not any(line[3:-1] == b"PMCC" for line in fake.received if line[0] == 0x3F)
    fake.state["PMCC"] = "02"  # as if a custom temperature answered with its 6500K base
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": f"select.{PREFIX}_color_temperature", "option": "custom1"},
        blocking=True,
    )
    await hass.async_block_till_done()
    await poll(hass, loaded)
    assert state(hass, "select", "color_temperature_correction") == "6500k"
    await hass.services.async_call(
        "select",
        "select_option",
        {"entity_id": f"select.{PREFIX}_color_temperature_correction", "option": "5500k"},
        blocking=True,
    )
    assert fake.state["PMCC"] == "00"
    assert state(hass, "select", "color_temperature_correction") == "5500k"
