"""Gamma, CMS saturation and brightness, installation, LD power, names, lens and gamma curves."""

from __future__ import annotations

import asyncio

import probatio
import pytest
from fake_projector import FakeProjector
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.jvc_connect.const import DOMAIN

PREFIX = "jvc_dla_nz500"
REMOTE = f"remote.{PREFIX}"


@pytest.fixture
def enable() -> tuple[str, ...]:
    """Entities these tests read that start disabled."""
    return (
        "cms_saturation_red",
        "cms_brightness_red",
        "cms_saturation_cyan",
        "keystone_vertical",
        "pixel_adjust_h_red",
        "pixel_adjust_pattern",
        "horizontal_frequency",
        "lens_zoom_tele",
    )


def state(hass: HomeAssistant, domain: str, key: str) -> str:
    current = hass.states.get(f"{domain}.{PREFIX}_{key}")
    assert current is not None, f"{domain}.{PREFIX}_{key}"
    return current.state


async def test_new_settings_in_sdr(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    expected = {
        ("select", "gamma_table"): "custom1",
        ("select", "gamma_correction"): "gamma_2_3",
        ("select", "screen_aspect"): "16_9",
        ("select", "screen"): "mode_0",
        ("number", "cms_saturation_red"): "0",
        ("number", "cms_brightness_red"): "-2",
        ("number", "keystone_vertical"): "0",
        ("number", "pixel_adjust_h_red"): "-1",
        ("number", "ld_power"): "100",
        ("switch", "pixel_adjust_pattern"): "on",
        ("sensor", "detected_color_profile"): "bt709",
        ("text", "sdr1_name"): "Max Con.",
        ("text", "installation_memory_2_name"): "Mode 2",
    }
    assert {key: state(hass, *key) for key in expected} == expected
    assert float(state(hass, "sensor", "horizontal_frequency")) == pytest.approx(134.91)
    # Deep Black answers only with HDR content [CAP].
    assert state(hass, "switch", "deep_black") == STATE_UNAVAILABLE
    gamma = hass.states.get(f"select.{PREFIX}_gamma_table")
    assert gamma is not None
    # Natural offers the SDR gammas and the custom tables [MAN].
    assert gamma.attributes["options"] == [
        "gamma_2_2",
        "cinema1",
        "cinema2",
        "custom1",
        "custom2",
        "custom3",
        "gamma_2_4",
        "gamma_2_6",
    ]


@pytest.mark.parametrize("fixture_name", ["hdr10"])
async def test_new_settings_in_hdr10(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    assert state(hass, "select", "gamma_table") == "hdr_auto"
    # Not a Custom table, so there's no correction to ask for.
    assert state(hass, "select", "gamma_correction") == STATE_UNAVAILABLE
    assert not any(line[3:-1] == b"PMGC" for line in fake.received if line[0] == 0x3F)
    assert state(hass, "switch", "deep_black") == "on"
    assert state(hass, "sensor", "detected_color_profile") == "bt2020_normal"


async def test_writes(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    await hass.services.async_call(
        "select", "select_option", {"entity_id": f"select.{PREFIX}_gamma_table", "option": "gamma_2_4"}, blocking=True
    )
    assert fake.state["PMGT"] == "08"
    await hass.services.async_call(
        "number", "set_value", {"entity_id": f"number.{PREFIX}_ld_power", "value": 50}, blocking=True
    )
    assert fake.state["PMCV"] == "00A4"  # 109 + 55
    assert state(hass, "number", "ld_power") == "50"
    await hass.services.async_call(
        "number", "set_value", {"entity_id": f"number.{PREFIX}_cms_saturation_cyan", "value": -4}, blocking=True
    )
    assert fake.state["PMSC"] == "FFFC"
    # Screen adjust is off in the recording, and the projector ignores the screen then.
    with pytest.raises(ServiceValidationError) as info:
        await hass.services.async_call(
            "select", "select_option", {"entity_id": f"select.{PREFIX}_screen", "option": "mode_174"}, blocking=True
        )
    assert info.value.translation_key == "screen_adjust_off"
    await hass.services.async_call("switch", "turn_on", {"entity_id": f"switch.{PREFIX}_screen_adjust"}, blocking=True)
    await hass.services.async_call(
        "select", "select_option", {"entity_id": f"select.{PREFIX}_screen", "option": "mode_174"}, blocking=True
    )
    assert fake.state["INSA"] == "00AE"  # Stewart FireHawk G5
    await hass.services.async_call(
        "text", "set_value", {"entity_id": f"text.{PREFIX}_sdr2_name", "value": "Daytime"}, blocking=True
    )
    assert fake.state["PMU2"] == "Daytime   "
    assert state(hass, "text", "sdr2_name") == "Daytime"
    picture_mode = hass.states.get(f"select.{PREFIX}_picture_mode")
    assert picture_mode is not None
    assert picture_mode.attributes["user_names"]["sdr2"] == "Daytime"


async def test_lens_buttons_and_moves(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    await hass.services.async_call("button", "press", {"entity_id": f"button.{PREFIX}_lens_zoom_tele"}, blocking=True)
    await hass.services.async_call(
        DOMAIN, "lens_move", {"entity_id": REMOTE, "motor": "focus_far", "duration": 0.1}, blocking=True
    )
    assert fake.operations == ["IN1T", "INFF1", "INFF0"]
    # A stop ends the move before its duration.
    move = asyncio.create_task(
        hass.services.async_call(DOMAIN, "lens_move", {"entity_id": REMOTE, "motor": "shift_up"}, blocking=True)
    )
    for _ in range(50):
        if "INSU1" in fake.operations:
            break
        await asyncio.sleep(0.01)
    await hass.services.async_call(DOMAIN, "lens_stop", {"entity_id": REMOTE}, blocking=True)
    await asyncio.wait_for(move, 2)
    assert fake.operations[-2:] == ["INSU1", "INSU0"]
    with pytest.raises(probatio.Invalid):
        await hass.services.async_call(DOMAIN, "lens_move", {"entity_id": REMOTE, "motor": "sideways"}, blocking=True)


async def test_save_installation_memory(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    await hass.services.async_call(
        DOMAIN, "save_installation_memory", {"entity_id": REMOTE, "memory": 4}, blocking=True
    )
    assert fake.operations == ["INMS3"]


async def test_gamma_curves(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    response = await hass.services.async_call(
        DOMAIN, "get_gamma_curve", {"entity_id": REMOTE}, blocking=True, return_response=True
    )
    curves = response[REMOTE]
    assert isinstance(curves, dict)
    assert curves["gamma_table"] == "custom1"
    assert len(curves["green"]) == 256


def options(hass: HomeAssistant, entity_id: str) -> list[str]:
    current = hass.states.get(entity_id)
    assert current is not None
    return list(current.attributes["options"])


async def test_choices_follow_the_content(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    # SDR content in Natural [MAN Setting the Picture Mode; Color Temp.].
    assert options(hass, f"select.{PREFIX}_picture_mode") == ["cinema", "natural", "sdr1", "sdr2", "filmmaker", "vivid"]
    assert options(hass, f"select.{PREFIX}_color_temperature") == [
        "5500k",
        "6500k",
        "7500k",
        "9300k",
        "high_bright",
        "custom1",
        "custom2",
    ]


@pytest.mark.parametrize("fixture_name", ["hdr10"])
async def test_choices_follow_hdr10_content(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert options(hass, f"select.{PREFIX}_picture_mode") == [
        "frame_adapt_hdr",
        "hdr1",
        "hdr2",
        "filmmaker",
        "frame_adapt_hdr2",
    ]
    assert "hdr10" in options(hass, f"select.{PREFIX}_color_temperature")
    assert "hdr10_plus" not in options(hass, f"select.{PREFIX}_color_temperature")


@pytest.mark.parametrize("fixture_name", ["hdr10"])
async def test_read_only_values_are_shown_but_not_offered(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    # HDR10+ processing can only be reported [CMD24 Table 3-31], so it isn't a choice.
    entity_id = f"select.{PREFIX}_hdr_processing"
    assert "hdr10_plus" not in options(hass, entity_id)
    fake.state["PMHP"] = "0"
    for _ in range(20):  # read a few settings per poll
        await loaded.runtime_data.coordinator.async_refresh()
        await hass.async_block_till_done()
        if state(hass, "select", "hdr_processing") == "hdr10_plus":
            break
    assert state(hass, "select", "hdr_processing") == "hdr10_plus"
    assert "hdr10_plus" in options(hass, entity_id)


@pytest.mark.parametrize("fixture_name", ["hdr10"])
async def test_hdr_level_in_hdr10_plus(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    # In HDR10+ the codes of -1, 0 and +1 mean Low, Mid and High [CMD24 Table 3-30].
    fake.state.update({"PMPM": "15", "PMAT": "2", "PMHL": "3"})
    await loaded.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()
    entity_id = f"select.{PREFIX}_hdr_level"
    assert state(hass, "select", "hdr_level") == "hdr10_plus_mid"
    assert options(hass, entity_id) == ["hdr10_plus_low", "hdr10_plus_mid", "hdr10_plus_high"]
    await hass.services.async_call(
        "select", "select_option", {"entity_id": entity_id, "option": "hdr10_plus_high"}, blocking=True
    )
    assert fake.state["PMHL"] == "4"
    assert state(hass, "select", "hdr_level") == "hdr10_plus_high"
