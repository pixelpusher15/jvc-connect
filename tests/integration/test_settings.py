"""Picture settings, signal details and installation memories."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from fake_projector import FakeProjector
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.jvc_connect.coordinator import RARE_PER_POLL, SLOW_PER_POLL

PREFIX = "jvc_dla_nz500"


@pytest.fixture
def enable() -> tuple[str, ...]:
    """Entities these tests read that start disabled."""
    return (
        "link_rate",
        "ld_current",
    )


def entity(domain: str, key: str) -> str:
    return f"{domain}.{PREFIX}_{key}"


def state(hass: HomeAssistant, domain: str, key: str) -> str:
    current = hass.states.get(entity(domain, key))
    assert current is not None, entity(domain, key)
    return current.state


async def poll(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await entry.runtime_data.coordinator.async_refresh()
    await hass.async_block_till_done()


def references(fake: FakeProjector, code: str) -> int:
    return sum(1 for line in fake.received if line[0] == 0x3F and line[3:-1] == code.encode())


async def test_picture_settings_in_sdr(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    expected = {
        "picture_mode": "natural",
        "color_profile": "auto",
        "color_temperature": "6500k",
        "light_power": "high",
        "dynamic_control": "high",
        "clear_motion_drive": "off",
        "graphic_mode": "low",
        "content_type": "auto",
        "anamorphic": "off",
        "hdmi_input_level": "standard",
        "hdmi_color_space": "auto",
    }
    assert {key: state(hass, "select", key) for key in expected} == expected
    # HDR settings don't apply to SDR, and aren't even asked for: the projector would never answer.
    assert state(hass, "select", "hdr_processing") == STATE_UNAVAILABLE
    assert state(hass, "select", "hdr_level") == STATE_UNAVAILABLE
    assert references(fake, "PMHP") == 0
    picture_mode = hass.states.get(entity("select", "picture_mode"))
    assert picture_mode is not None
    assert picture_mode.attributes["user_names"] == {
        "sdr1": "Max Con.",
        "sdr2": "SDR 2",
        "hdr1": "HDR 1",
        "hdr2": "HDR 2",
    }


async def test_signal_details_in_sdr(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert state(hass, "sensor", "resolution") == "3840x2160p60"
    assert state(hass, "sensor", "hdr") == "sdr"
    assert state(hass, "sensor", "detected_content_type") == "sdr"
    assert state(hass, "sensor", "colorimetry") == "srgb"
    assert state(hass, "sensor", "color_depth") == "8bit"
    assert state(hass, "sensor", "link_rate") == "tmds"
    assert state(hass, "sensor", "active_resolution") == "3840×2160"
    assert float(state(hass, "sensor", "refresh_rate")) == pytest.approx(59.96)
    assert state(hass, "sensor", "maxcll") == "0"
    # High light power: the top of JVC's Low (109) to High (219) range.
    assert state(hass, "sensor", "ld_current") == "100"
    ld_current = hass.states.get(entity("sensor", "ld_current"))
    assert ld_current is not None
    assert ld_current.attributes["raw_value"] == 219


@pytest.mark.parametrize("fixture_name", ["hdr10"])
async def test_hdr10_settings_and_metadata(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    assert state(hass, "select", "picture_mode") == "frame_adapt_hdr"
    assert state(hass, "select", "hdr_processing") == "frame_by_frame"
    assert state(hass, "select", "hdr_level") == "auto"
    assert state(hass, "sensor", "hdr") == "smpte_st_2084"
    assert state(hass, "sensor", "detected_content_type") == "hdr10"
    assert state(hass, "sensor", "colorimetry") == "bt2020_ncl"
    assert float(state(hass, "sensor", "refresh_rate")) == pytest.approx(23.98)
    assert state(hass, "sensor", "maxcll") == "1242"
    assert state(hass, "sensor", "maxfall") == "436"
    assert state(hass, "sensor", "max_mastering_luminance") == "4000"
    # SDR-only gamma correction isn't asked for in HDR.
    assert references(fake, "PMGC") == 0


async def test_adjustments(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert state(hass, "number", "contrast") == "0"
    assert state(hass, "number", "enhance") == "5"
    assert state(hass, "number", "smoothing") == "0"
    assert state(hass, "number", "lens_aperture") == "0"
    number = hass.states.get(entity("number", "lens_aperture"))
    assert number is not None
    assert (number.attributes["min"], number.attributes["max"]) == (-15, 0)
    # White balance starts disabled.
    assert hass.states.get(entity("number", "gain_red")) is None
    registry_entry = er.async_get(hass).async_get(entity("number", "gain_red"))
    assert registry_entry is not None
    assert registry_entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION


async def test_select_picture_mode(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    fake.state["PMLP"] = "0"  # as if the new picture mode had its own light power
    await hass.services.async_call(
        "select", "select_option", {"entity_id": entity("select", "picture_mode"), "option": "cinema"}, blocking=True
    )
    await hass.async_block_till_done()
    assert fake.state["PMPM"] == "01"
    assert state(hass, "select", "picture_mode") == "cinema"
    # A picture mode change reads every setting again.
    await poll(hass, loaded)
    assert state(hass, "select", "light_power") == "low"


async def test_set_a_number(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity("number", "brightness"), "value": -3}, blocking=True
    )
    assert fake.state["PMBR"] == "FFFD"
    assert state(hass, "number", "brightness") == "-3"


async def test_a_write_the_projector_ignores_is_reported(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    fake.ignore_writes.add("PMCN")
    with pytest.raises(HomeAssistantError) as info:
        await hass.services.async_call(
            "number", "set_value", {"entity_id": entity("number", "contrast"), "value": 5}, blocking=True
        )
    assert info.value.translation_key == "write_not_applied"
    assert state(hass, "number", "contrast") == "0"


async def test_installation_memory(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    button = hass.states.get("button.jvc_dla_nz500_installation_memory_2")
    assert button is not None
    assert button.attributes["memory_name"] == "Mode 2"
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.jvc_dla_nz500_installation_memory_2"}, blocking=True
    )
    assert b"!\x89\x01INML1\n" in fake.received


async def test_installation_memory_rereads_what_it_changes(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    # A memory holds the mask, aspect, anamorphic and the rest [MAN]: loading one changes them all.
    assert state(hass, "switch", "mask") == "off"
    fake.state["ISMA"] = "1"
    fake.state["ISAS"] = "4"
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.jvc_dla_nz500_installation_memory_2"}, blocking=True
    )
    await hass.async_block_till_done(wait_background_tasks=True)
    assert state(hass, "switch", "mask") == "on"
    assert state(hass, "select", "aspect") == "native"


async def test_a_write_during_a_poll_is_kept(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    coordinator = loaded.runtime_data.coordinator
    client = coordinator.client
    read = client.get
    wrote = False

    async def get_and_write(command: str) -> object:
        # The write lands while the poll is under way, after it has copied the last values.
        nonlocal wrote
        if command == "picture_mode" and not wrote:
            wrote = True
            await hass.services.async_call(
                "number", "set_value", {"entity_id": entity("number", "contrast"), "value": 5}, blocking=True
            )
        return await read(command)

    # This poll's share of the slow settings is brightness alone, so contrast isn't read again after the write.
    coordinator._queue.clear()
    coordinator._queue.append("brightness")
    with patch.object(client, "get", get_and_write):
        await poll(hass, loaded)
    assert wrote
    assert fake.state["PMCN"] == "0005"
    assert coordinator.data.values["contrast"] == 5
    assert state(hass, "number", "contrast") == "5"


async def test_slow_settings_are_read_a_few_at_a_time(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    fake.state["PMCM"] = "6"
    before = len(fake.received)
    await poll(hass, loaded)
    # Power, input, signal, light hours, the four fast keys, one batch of the rest and one rare key.
    assert len(fake.received) - before <= 8 + SLOW_PER_POLL + RARE_PER_POLL
    for _ in range(20):
        if state(hass, "select", "clear_motion_drive") == "high":
            break
        await poll(hass, loaded)
    assert state(hass, "select", "clear_motion_drive") == "high"


async def test_signal_change_reads_everything(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    fake.state["IFIS"] = "19"
    fake.state["PMDC"] = "0"
    await poll(hass, loaded)
    assert state(hass, "sensor", "resolution") == "3840x2160p24"
    assert state(hass, "select", "dynamic_control") == "off"


async def test_no_signal(hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector) -> None:
    fake.state["SC"] = "0"
    await poll(hass, loaded)
    assert state(hass, "sensor", "resolution") == "no_signal"
    assert state(hass, "sensor", "hdr") == STATE_UNAVAILABLE
    assert state(hass, "sensor", "colorimetry") == STATE_UNAVAILABLE
    assert state(hass, "select", "picture_mode") == "natural"


@pytest.mark.parametrize(("fixture_name", "power"), [("standby", "0")])
async def test_settings_unavailable_in_standby(hass: HomeAssistant, loaded: MockConfigEntry) -> None:
    assert state(hass, "select", "picture_mode") == STATE_UNAVAILABLE
    assert state(hass, "number", "contrast") == STATE_UNAVAILABLE
    assert state(hass, "sensor", "resolution") == STATE_UNAVAILABLE
    assert state(hass, "button", "installation_memory_1") == STATE_UNAVAILABLE
    assert state(hass, "button", "hide_picture") == STATE_UNAVAILABLE


async def test_unknown_value_does_not_break_polling(
    hass: HomeAssistant, loaded: MockConfigEntry, fake: FakeProjector
) -> None:
    fake.state["PMPM"] = "7F"  # not in the table
    await poll(hass, loaded)
    assert state(hass, "sensor", "status") == "on"
    assert state(hass, "select", "picture_mode") == "unknown"
